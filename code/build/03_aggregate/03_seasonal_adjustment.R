# ==============================================================================
# WARN Data Seasonal Adjustment (X-13ARIMA-SEATS)
# ==============================================================================
#
# This script seasonally adjusts WARN time series:
# 1. State Series: State-level layoffs (raw counts)
# 2. Sector Series: CES-weighted sector-level layoffs
# 3. Super-Sector Series: CES-weighted super-sector-level layoffs
#
# Methodology:
# - Uses the `seasonal` package (X-13ARIMA-SEATS)
# - Handles zeros by adding a small offset before log transformation
# - Filters out short series (< 3 years) to ensure convergence
#
# Inputs:
# - data/clean/aggregated/warn_state_month.csv
# - data/clean/aggregated/warn_sector_month.csv
# - data/clean/aggregated/warn_supersector_month.csv
#
# Output:
# - data/clean/aggregated/warn_sa_series.csv (combined long format)
#
# ==============================================================================

library(tidyverse)
library(seasonal)
library(lubridate)

# Configuration ----------------------------------------------------------------
INPUT_DIR <- "data/clean/aggregated"
OUTPUT_DIR <- "data/clean/aggregated"

STATE_INPUT_FILE <- file.path(INPUT_DIR, "warn_state_month.csv")
SECTOR_INPUT_FILE <- file.path(INPUT_DIR, "warn_sector_month.csv")
SUPERSECTOR_INPUT_FILE <- file.path(INPUT_DIR, "warn_supersector_month.csv")
OUTPUT_FILE <- file.path(OUTPUT_DIR, "warn_sa_series.csv")

message("=" %>% rep(80) %>% paste(collapse = ""))
message("WARN Seasonal Adjustment (X-13ARIMA-SEATS)")
message("=" %>% rep(80) %>% paste(collapse = ""))

# Helper Function: Seasonal Adjustment -----------------------------------------
# Generic function to adjust a single time series vector
run_sa <- function(dates, values, id_name, series_type) {
  # 1. Create a clean tibble
  df <- tibble(date = dates, value = values) %>%
    arrange(date) %>%
    filter(!is.na(value))

  # 2. Check data sufficiency (X-13 needs ~3 years)
  if (nrow(df) < 36) {
    message(sprintf(
      "  [SKIP] %s (%s): Too few observations (%d)",
      id_name, series_type, nrow(df)
    ))
    return(NULL)
  }

  # 3. Prepare Time Series Object (ts)
  start_yr <- year(min(df$date))
  start_mo <- month(min(df$date))
  ts_data <- ts(df$value, start = c(start_yr, start_mo), frequency = 12)

  # 4. Handle Zeros (X-13 log transform fails on 0)
  #    Use 10% of median non-zero value as offset (more robust than min)
  has_zeros <- any(ts_data <= 0)
  if (has_zeros) {
    median_pos <- median(ts_data[ts_data > 0], na.rm = TRUE)
    offset <- if (is.na(median_pos) || is.infinite(median_pos)) {
      10 # Fallback offset
    } else {
      max(1, median_pos * 0.1) # At least 1
    }
    ts_data <- ts_data + offset
  } else {
    offset <- 0
  }

  # 5. Run X-13ARIMA-SEATS
  tryCatch(
    {
      # transform.function = "log" is standard for economic series
      m <- seas(ts_data, x11 = "", transform.function = "log", outlier.critical = 4.0)

      # Extract final seasonally adjusted series
      sa_values <- as.numeric(final(m))

      # Remove offset if applied
      if (has_zeros) {
        sa_values <- sa_values - offset
        # Clean up any tiny negatives from floating point errors
        sa_values[sa_values < 0] <- 0
      }

      return(tibble(
        series_type = series_type,
        series_id   = id_name,
        date        = df$date,
        value_raw   = df$value,
        value_sa    = sa_values
      ))
    },
    error = function(e) {
      message(sprintf("  [FAIL] %s (%s): %s", id_name, series_type, e$message))
      return(NULL)
    }
  )
}

# Part 1: Process State Series ------------------------------------------------
message("\n1. Processing State Series...")

state_sa_list <- NULL

if (file.exists(STATE_INPUT_FILE)) {
  state_raw <- read_csv(STATE_INPUT_FILE, show_col_types = FALSE)

  message(sprintf(
    "  Loaded %s state-month observations",
    format(nrow(state_raw), big.mark = ",")
  ))

  # Run SA for each state using raw layoff counts
  state_sa_list <- state_raw %>%
    group_split(state) %>%
    map_dfr(function(df) {
      state_name <- unique(df$state)
      run_sa(df$month, df$layoffs_announced, state_name, "State")
    })

  if (!is.null(state_sa_list)) {
    message(sprintf(
      "  ✓ Successfully adjusted %d state series",
      n_distinct(state_sa_list$series_id)
    ))
  }
} else {
  message("  ✗ State series file not found. Skipping state series SA.")
}

# Part 2: Process Sector Series -----------------------------------------------
message("\n2. Processing Sector Series...")

sector_sa_list <- NULL

if (file.exists(SECTOR_INPUT_FILE)) {
  sector_raw <- read_csv(SECTOR_INPUT_FILE, show_col_types = FALSE)

  message(sprintf(
    "  Loaded %s sector-month observations",
    format(nrow(sector_raw), big.mark = ",")
  ))

  # Run SA for each sector using CES-weighted implied layoffs
  sector_sa_list <- sector_raw %>%
    group_split(sector) %>%
    map_dfr(function(df) {
      sector_name <- unique(df$sector)
      run_sa(df$month, df$implied_national_layoffs, sector_name, "Sector")
    })

  if (!is.null(sector_sa_list)) {
    message(sprintf(
      "  ✓ Successfully adjusted %d sector series",
      n_distinct(sector_sa_list$series_id)
    ))
  }
} else {
  message("  ✗ Sector series file not found. Skipping sector series SA.")
}

# Part 3: Process Super-Sector Series -----------------------------------------
message("\n3. Processing Super-Sector Series...")

supersector_sa_list <- NULL

if (file.exists(SUPERSECTOR_INPUT_FILE)) {
  supersector_raw <- read_csv(SUPERSECTOR_INPUT_FILE, show_col_types = FALSE)

  message(sprintf(
    "  Loaded %s super-sector-month observations",
    format(nrow(supersector_raw), big.mark = ",")
  ))

  # Run SA for each super-sector using CES-weighted implied layoffs
  supersector_sa_list <- supersector_raw %>%
    group_split(super_sector) %>%
    map_dfr(function(df) {
      supersector_name <- unique(df$super_sector)
      run_sa(df$month, df$implied_national_layoffs, supersector_name, "SuperSector")
    })

  if (!is.null(supersector_sa_list)) {
    message(sprintf(
      "  ✓ Successfully adjusted %d super-sector series",
      n_distinct(supersector_sa_list$series_id)
    ))
  }
} else {
  message("  ✗ Super-sector series file not found. Skipping super-sector series SA.")
}

# Part 4: Process State-Super-Sector Series -----------------------------------
message("\n4. Processing State-Super-Sector Series...")

state_supersector_sa_list <- NULL
STATE_SUPERSECTOR_INPUT_FILE <- file.path(INPUT_DIR, "warn_state_supersector_month.csv")

if (file.exists(STATE_SUPERSECTOR_INPUT_FILE)) {
  state_supersector_raw <- read_csv(STATE_SUPERSECTOR_INPUT_FILE, show_col_types = FALSE)

  message(sprintf(
    "  Loaded %s state-super-sector-month observations",
    format(nrow(state_supersector_raw), big.mark = ",")
  ))

  # Run SA for each state-super-sector using raw layoff counts
  # ID format: "{State}_{SuperSector}"
  state_supersector_sa_list <- state_supersector_raw %>%
    group_split(state, super_sector) %>%
    map_dfr(function(df) {
      state_name <- unique(df$state)
      super_sector_name <- unique(df$super_sector)
      id_name <- paste(state_name, super_sector_name, sep = "_")

      run_sa(df$month, df$layoffs_announced, id_name, "StateSuperSector")
    })

  if (!is.null(state_supersector_sa_list)) {
    message(sprintf(
      "  ✓ Successfully adjusted %d state-super-sector series",
      n_distinct(state_supersector_sa_list$series_id)
    ))
  }
} else {
  message("  ✗ State-super-sector series file not found. Skipping.")
}

# Part 5: Combine & Save -------------------------------------------------------
message("\n5. Combining and Saving...")

# Combine all series
sa_results <- list(state_sa_list, sector_sa_list, supersector_sa_list, state_supersector_sa_list)
sa_results <- sa_results[!sapply(sa_results, is.null)]

if (length(sa_results) > 0) {
  final_sa_df <- bind_rows(sa_results) %>%
    arrange(series_type, series_id, date)

  if (!dir.exists(OUTPUT_DIR)) {
    dir.create(OUTPUT_DIR, recursive = TRUE)
  }

  write_csv(final_sa_df, OUTPUT_FILE)
  message(sprintf("  ✓ Saved SA series to: %s", OUTPUT_FILE))

  # Summary
  message("\n" %>% paste(rep("=", 80), collapse = ""))
  message("SUMMARY")
  message("=" %>% rep(80) %>% paste(collapse = ""))

  summary_table <- final_sa_df %>%
    group_by(series_type) %>%
    summarize(
      n_series = n_distinct(series_id),
      start_date = min(date),
      end_date = max(date),
      n_obs = n(),
      .groups = "drop"
    )

  print(summary_table)

  # State summary
  if (nrow(filter(final_sa_df, series_type == "State")) > 0) {
    message("\nTop 10 States by Avg SA Layoffs:")
    final_sa_df %>%
      filter(series_type == "State") %>%
      group_by(series_id) %>%
      summarize(
        n_months = n(),
        avg_raw = mean(value_raw, na.rm = TRUE),
        avg_sa = mean(value_sa, na.rm = TRUE),
        .groups = "drop"
      ) %>%
      arrange(desc(avg_sa)) %>%
      head(10) %>%
      print()
  }

  # Sector summary
  if (nrow(filter(final_sa_df, series_type == "Sector")) > 0) {
    message("\nSector Summary:")
    final_sa_df %>%
      filter(series_type == "Sector") %>%
      group_by(series_id) %>%
      summarize(
        n_months = n(),
        avg_raw = mean(value_raw, na.rm = TRUE),
        avg_sa = mean(value_sa, na.rm = TRUE),
        .groups = "drop"
      ) %>%
      arrange(desc(avg_sa)) %>%
      print()
  }

  # Super-sector summary
  if (nrow(filter(final_sa_df, series_type == "SuperSector")) > 0) {
    message("\nSuper-Sector Summary:")
    final_sa_df %>%
      filter(series_type == "SuperSector") %>%
      group_by(series_id) %>%
      summarize(
        n_months = n(),
        avg_raw = mean(value_raw, na.rm = TRUE),
        avg_sa = mean(value_sa, na.rm = TRUE),
        .groups = "drop"
      ) %>%
      arrange(desc(avg_sa)) %>%
      print()
  }

  # Part 5: Create Visualization -----------------------------------------------
  message("\n5. Creating visualizations...")

  # Plot Manufacturing Sector if available
  if ("Manufacturing" %in% unique(final_sa_df$series_id)) {
    manufacturing_data <- final_sa_df %>%
      filter(series_id == "Manufacturing") %>%
      pivot_longer(
        cols = c(value_raw, value_sa),
        names_to = "series",
        values_to = "layoffs"
      )

    p <- ggplot(manufacturing_data, aes(x = date, y = layoffs, color = series)) +
      geom_line(linewidth = 0.8) +
      scale_color_manual(
        values = c("value_raw" = "grey60", "value_sa" = "darkblue"),
        labels = c("value_raw" = "Not Seasonally Adjusted", "value_sa" = "Seasonally Adjusted")
      ) +
      labs(
        title = "WARN Implied Layoffs: Manufacturing Sector",
        subtitle = "CES-weighted national estimates",
        x = NULL,
        y = "Implied Layoffs",
        color = NULL
      ) +
      scale_y_continuous(labels = scales::comma) +
      theme_minimal() +
      theme(
        legend.position = "bottom",
        plot.title = element_text(face = "bold", size = 14),
        plot.subtitle = element_text(size = 11)
      )

    print(p)

    plot_path <- file.path(OUTPUT_DIR, "manufacturing_sa_comparison.pdf")
    ggsave(filename = plot_path, plot = p, width = 10, height = 6)
    message(sprintf("  ✓ Plot saved to: %s", plot_path))
  }

  message("\n✓ Seasonal Adjustment Complete!")
} else {
  message("\n✗ ERROR: No series were successfully adjusted.")
  message("  Check input files and data quality.")
}
