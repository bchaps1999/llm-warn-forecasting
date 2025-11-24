# ==============================================================================
# WARN Data Seasonal Adjustment (K&L State Space Model)
# ==============================================================================
#
# This script seasonally adjusts WARN time series using the methodology
# described by Krolikowski & Lunsford (K&L):
#
# Methodology (Basic Structural Model):
# - Log transformation: x_t = ln(WARN_t)
# - Zeros treated as Missing (NA)
# - Components: Local Linear Trend + Stochastic Seasonal
# - Estimation: MLE (via StructTS, proxy for EM)
# - Adjustment: x_sa_t = x_t - seasonal_component
# - Back-transformation: WARN_sa_t = exp(x_sa_t)
#
# Inputs:
# - data/clean/aggregated/warn_state_month.csv
# - data/clean/aggregated/warn_sector_month.csv
#
# Output:
# - data/clean/aggregated/warn_sa_series.csv (combined long format)
#
# ==============================================================================

library(tidyverse)
library(lubridate)
library(stats) # For StructTS

# Configuration ----------------------------------------------------------------
INPUT_DIR <- "results/build/aggregate"
OUTPUT_DIR <- "results/build/aggregate"

STATE_INPUT_FILE <- file.path(INPUT_DIR, "warn_state_month.csv")
SECTOR_INPUT_FILE <- file.path(INPUT_DIR, "warn_sector_month.csv")
OUTPUT_FILE <- file.path(OUTPUT_DIR, "warn_sa_series.csv")

# Helper Function: K&L State Space SA ------------------------------------------
run_kl_sa <- function(dates, values, id_name, series_type) {
  # 1. Create a clean tibble
  df <- tibble(date = dates, value = values) %>%
    arrange(date)

  # 2. Prepare Time Series Object
  #    Ensure regular time series with NAs for missing dates
  full_dates <- seq(min(df$date), max(df$date), by = "month")
  df_full <- tibble(date = full_dates) %>%
    left_join(df, by = "date")

  # 3. Log Transformation & Handle Zeros
  #    K&L: Treat zeros as missing (NA)
  df_full <- df_full %>%
    mutate(
      value_log = if_else(value <= 0 | is.na(value), NA_real_, log(value))
    )

  # Check data sufficiency (need enough non-NA points)
  if (sum(!is.na(df_full$value_log)) < 24) { # Arbitrary threshold, StructTS needs some data
    # message(sprintf("  [SKIP] %s (%s): Too few non-zero observations", id_name, series_type))
    return(NULL)
  }

  # 4. Handle Leading NAs for StructTS
  #    StructTS requires the first observation to be non-NA (or handles internal NAs but not leading?)
  #    Actually, standard practice is to trim leading NAs.
  first_idx <- min(which(!is.na(df_full$value_log)))

  # We must include trailing NAs to allow imputation/forecasting for them.
  # Otherwise, they remain NA in the output, causing EMA to fail (non-leading NAs).
  last_idx <- nrow(df_full)

  if (is.infinite(first_idx)) {
    return(NULL)
  } # Should be caught by check above but safe guard

  # Subset for estimation
  est_data <- df_full$value_log[first_idx:last_idx]
  est_dates <- df_full$date[first_idx:last_idx]

  start_yr <- year(min(est_dates))
  start_mo <- month(min(est_dates))
  ts_log <- ts(est_data, start = c(start_yr, start_mo), frequency = 12)

  # 5. Fit Basic Structural Model (BSM)
  tryCatch(
    {
      # Try StructTS with more robust settings
      # Suppress convergence warnings - they're often not fatal
      fit <- suppressWarnings(StructTS(ts_log, type = "BSM"))

      # Verify the fit is usable (has valid variance components)
      if (any(is.na(fit$coef)) || any(fit$coef < 0)) {
        stop("StructTS produced invalid variance estimates")
      }

      # 6. Extract Components (Kalman Smoother)
      components <- tsSmooth(fit)

      # Check if components has "seasonal" or "sea" column
      col_names <- colnames(components)
      sea_col <- if ("seasonal" %in% col_names) "seasonal" else if ("sea" %in% col_names) "sea" else NULL

      if (is.null(sea_col)) {
        stop(sprintf("Seasonal component not found in smoothed output. Columns: %s", paste(col_names, collapse = ", ")))
      }

      seasonal_comp <- components[, sea_col]

      # Extract level component for imputation
      # BSM components: level, slope, seasonal
      level_col <- if ("level" %in% col_names) "level" else NULL

      # Initial SA calculation (will have NAs where input is NA)
      log_sa <- ts_log - seasonal_comp

      if (!is.null(level_col)) {
        level_vec <- as.numeric(components[, level_col])

        # Find NAs in the SA series (caused by missing input)
        na_indices <- which(is.na(log_sa))

        if (length(na_indices) > 0) {
          # Impute using the smoothed level component
          # y_sa = y - seasonal. If y is missing, estimate y_sa = level.
          log_sa[na_indices] <- level_vec[na_indices]

          # Debug message for significant imputation
          if (length(na_indices) > 5) {
            # message(sprintf("    [INFO] Imputed %d missing values for %s using smoothed level",
            #                 length(na_indices), id_name))
          }
        }
      }

      # Final check for NAs
      if (any(is.na(log_sa))) {
        warning(sprintf(
          "    [WARN] %s (%s) still has %d NAs after adjustment",
          id_name, series_type, sum(is.na(log_sa))
        ))
      }

      # 7. Back-transformation & Alignment
      seasonal_vec <- as.numeric(seasonal_comp)
      log_sa_vec <- as.numeric(log_sa)

      # Create result vector aligned with trimmed data
      df_est <- tibble(
        date = est_dates,
        seasonal_log = seasonal_vec,
        value_sa_log = log_sa_vec
      )

      # Join back to full dataframe
      df_result <- df_full %>%
        left_join(df_est, by = "date") %>%
        mutate(
          value_sa = exp(value_sa_log),
          series_type = !!series_type,
          series_id = !!id_name,
          value_raw = value
        ) %>%
        dplyr::select(series_type, series_id, date, value_raw, value_sa)

      return(df_result)
    },
    error = function(e) {
      message(sprintf(
        "  [SKIP] %s (%s): StructTS failed, dropping series - %s",
        id_name, series_type, e$message
      ))
      # Return NULL to drop this series from the analysis
      # Better to exclude than to mix SA and non-SA data
      return(NULL)
    }
  )
}

# Main Function: Seasonal Adjust WARN ------------------------------------------
seasonal_adjust_warn <- function(state_df = NULL, sector_df = NULL) {
  # Part 1: Process State Series ------------------------------------------------
  # message("\n1. Processing State Series...")

  state_sa_list <- NULL

  if (!is.null(state_df)) {
    state_sa_list <- state_df %>%
      group_split(state) %>%
      map_dfr(function(df) {
        state_name <- unique(df$state)
        run_kl_sa(df$month, df$layoffs_announced, state_name, "State")
      })

    if (!is.null(state_sa_list)) {
      # message(sprintf("  ✓ Successfully adjusted %d state series", n_distinct(state_sa_list$series_id)))
    }
  }

  # Part 2: Process Sector Series -----------------------------------------------
  # message("\n2. Processing Sector Series...")

  sector_sa_list <- NULL

  if (!is.null(sector_df)) {
    sector_sa_list <- sector_df %>%
      group_split(sector) %>%
      map_dfr(function(df) {
        sector_name <- unique(df$sector)
        run_kl_sa(df$month, df$implied_national_layoffs, sector_name, "Sector")
      })

    if (!is.null(sector_sa_list)) {
      # message(sprintf("  ✓ Successfully adjusted %d sector series", n_distinct(sector_sa_list$series_id)))
    }
  }

  # Part 3: Combine -------------------------------------------------------
  # message("\n3. Combining...")

  sa_results <- list(state_sa_list, sector_sa_list)
  sa_results <- sa_results[!sapply(sa_results, is.null)]

  if (length(sa_results) > 0) {
    final_sa_df <- bind_rows(sa_results) %>%
      arrange(series_type, series_id, date)
    return(final_sa_df)
  } else {
    return(NULL)
  }
}

# Execution Block (Run if sourced directly) ------------------------------------
if (sys.nframe() == 0) {
  message("=" %>% rep(80) %>% paste(collapse = ""))
  message("WARN Seasonal Adjustment (K&L State Space Model)")
  message("=" %>% rep(80) %>% paste(collapse = ""))

  # Load data
  state_raw <- if (file.exists(STATE_INPUT_FILE)) read_csv(STATE_INPUT_FILE, show_col_types = FALSE) else NULL
  sector_raw <- if (file.exists(SECTOR_INPUT_FILE)) read_csv(SECTOR_INPUT_FILE, show_col_types = FALSE) else NULL

  # Run SA
  final_sa_df <- seasonal_adjust_warn(state_raw, sector_raw)

  # Save
  if (!is.null(final_sa_df)) {
    if (!dir.exists(OUTPUT_DIR)) {
      dir.create(OUTPUT_DIR, recursive = TRUE)
    }
    write_csv(final_sa_df, OUTPUT_FILE)
    message(sprintf("  ✓ Saved SA series to: %s", OUTPUT_FILE))

    # Summary
    final_sa_df %>%
      group_by(series_type) %>%
      summarize(n_series = n_distinct(series_id), n_obs = n()) %>%
      print()
  } else {
    message("No series adjusted.")
  }
}
