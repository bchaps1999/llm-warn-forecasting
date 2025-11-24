# ==============================================================================
# Pseudo Real-Time Forecasting: Unemployment & Payrolls (K&L Replication)
# ==============================================================================
#
# Methodology:
# 1. Recursive Window Loop.
# 2. At each step t:
#    - Re-estimate K&L State DFM to get the latent WARN factor/aggregate.
#    - Calculate Job Finding/Separation rates from CPS data (Shimer/Barnichon method).
#    - Estimate two VAR models (p=2 lags):
#         A. Baseline: [g_t, s_t, d_ur, uic, d_payrolls]
#         B. WARN-Augmented: Baseline + [d_warn]
# 3. Forecast VARs forward h-steps.
# 4. Recover Unemployment Rate forecasts using the "Steady State" (SSUR) flow logic.
#
# ==============================================================================

library(tidyverse)
library(lubridate)
library(vars) # For VAR estimation
library(fredr) # For Macro Data

# Define directories
BUILD_DIR <- "code/build"
DFM_DIR <- "code/dfm"
PCA_DIR <- "code/pca"

# Source Helper Scripts (Assuming these exist from your previous setup)
source(file.path(BUILD_DIR, "03_aggregate", "03_seasonal_adjustment.R"))
source(file.path(BUILD_DIR, "03_aggregate", "04_national_aggregate.R"))
source(file.path(BUILD_DIR, "03_aggregate", "05_orthogonalize_sectors.R"))
source(file.path(DFM_DIR, "01a_estimate_state_dfm.R"))

# Configuration ----------------------------------------------------------------
# Set random seed for reproducibility (StructTS uses stochastic optimization)
set.seed(123)

# SET YOUR FRED API KEY HERE
fredr_set_key("372573ac627124075fd928fe5bdd5897")

INPUT_DIR <- "results/build/aggregate"
OUTPUT_DIR <- "results/analysis/forecasts"

STATE_INPUT_FILE <- file.path(INPUT_DIR, "warn_state_month.csv")
SECTOR_INPUT_FILE <- file.path(INPUT_DIR, "warn_sector_month.csv")

# K&L use 2 lags for the VAR
VAR_LAGS <- 2
HORIZONS <- c(1, 2, 3, 6, 12)

if (!dir.exists(OUTPUT_DIR)) dir.create(OUTPUT_DIR, recursive = TRUE)

# 1. Load & Prepare Data -------------------------------------------------------

# --- A. Load WARN Data ---
message("Loading WARN data...")
state_raw_full <- read_csv(STATE_INPUT_FILE, show_col_types = FALSE)
sector_raw_full <- read_csv(SECTOR_INPUT_FILE, show_col_types = FALSE)

# Determine valid start date (>= 5 states reporting, but no earlier than 2000)
state_counts <- state_raw_full %>%
    group_by(month) %>%
    summarize(n_states = n_distinct(state)) %>%
    filter(n_states >= 5)
VALID_START_DATE <- max(min(state_counts$month), as.Date("2000-01-01"))

# Filter WARN history
state_raw <- state_raw_full %>% filter(month >= VALID_START_DATE)
sector_raw <- sector_raw_full %>% filter(month >= VALID_START_DATE)

# --- B. Load Macro Data (FRED) ---
message("Downloading Macro Data from FRED...")

# 1. UNRATE: Unemployment Rate
# 2. UEMPLT5: Civilians Unemployed < 5 Weeks
# 3. CLF16OV: Civilian Labor Force
# 4. ICSA: Initial Claims (Weekly -> need Monthly Avg)
# 5. PAYEMS: All Employees, Total Nonfarm

macro_raw <- map_dfr(c("UNRATE", "UEMPLT5", "CLF16OV", "PAYEMS"), ~ fredr(.x)) %>%
    dplyr::select(date, series_id, value) %>%
    pivot_wider(names_from = series_id, values_from = value)

# Fetch Weekly Claims and aggregate to monthly average
claims_weekly <- fredr("ICSA")
claims_monthly <- claims_weekly %>%
    mutate(date = floor_date(date, "month")) %>%
    group_by(date) %>%
    summarize(ICSA = mean(value, na.rm = TRUE)) %>%
    ungroup()

# Merge all Macro Data
macro_df <- macro_raw %>%
    left_join(claims_monthly, by = "date") %>%
    filter(date >= VALID_START_DATE) %>%
    arrange(date)

# --- C. Calculate Labor Flows (Shimer/Barnichon Method) ---
# g_t: Job Finding Rate
# s_t: Job Separation Rate

calc_labor_flows <- function(df) {
    df %>%
        mutate(
            # Adjust UEMPLT5 for 1994 redesign (Barnichon 2012 multiplier)
            u_short = UEMPLT5 * 1.1549,

            # Job Finding Probability (F_t)
            # F_t = 1 - (U_{t} - U^{s}_{t}) / U_{t-1}
            # Note: FRED UNRATE is percent, convert to level or just use rates carefully.
            # Calculating Levels from Rate and Labor Force:
            Unemployed = (UNRATE / 100) * CLF16OV,
            Employed = CLF16OV - Unemployed,

            # Lag of Unemployed
            U_lag = lag(Unemployed),

            # Finding Prob
            F_prob = 1 - (Unemployed - u_short) / U_lag,
            F_prob = pmax(0, pmin(1, F_prob)), # clamp 0-1

            # Job Finding Rate (continuous time approximation)
            find_rate = -log(1 - F_prob),

            # Job Separation Rate (s_t)
            # Implicit solution usually required, but standard approximation:
            # s_t = u_short / (Employed * (1 - 0.5 * F_prob))
            sep_rate = u_short / (Employed * (1 - 0.5 * F_prob))
        ) %>%
        # Create VAR inputs (Log transform and scaling as per K&L)
        mutate(
            ln_find = 100 * log(find_rate),
            ln_sep = 100 * log(sep_rate),
            d_ln_ur = 100 * (log(UNRATE) - log(lag(UNRATE))),
            ln_uic = 100 * log(ICSA),
            d_payems = PAYEMS - lag(PAYEMS) # Change in levels (thousands)
        ) %>%
        dplyr::select(date, UNRATE, PAYEMS, ln_find, ln_sep, d_ln_ur, ln_uic, d_payems) %>%
        drop_na()
}

# 2. Forecasting Loop (Pseudo Real-Time) ---------------------------------------
message("Starting Pseudo Real-Time Forecasting...")

# Evaluation Period: 2006-2023 (all periods)
eval_dates <- seq(as.Date("2006-01-01"), as.Date("2023-12-01"), by = "month")

message(sprintf("Forecasting over %d periods...", length(eval_dates)))

results_list <- list()

for (i in seq_along(eval_dates)) {
    curr_date <- eval_dates[i]
    message(sprintf("[%d/%d] Processing: %s", i, length(eval_dates), curr_date))

    tryCatch(
        {
            # --- A. Pseudo Real-Time Data Subset ---

            # 1. WARN Data (simulating availability at time t)
            curr_state_raw <- state_raw %>% filter(month <= curr_date)

            # 2. Re-run Seasonal Adjustment & DFM to get "Real-Time" WARN Factor
            # (Assuming these functions return the full history up to curr_date)
            curr_sa_data <- seasonal_adjust_warn(curr_state_raw, sector_raw %>% filter(month <= curr_date))

            if (is.null(curr_sa_data)) {
                message(sprintf("  [SKIP] SA data is NULL for %s", curr_date))
                next
            }

            # Estimate DFM
            dfm_out <- estimate_state_dfm(curr_sa_data, verbose = FALSE)

            if (inherits(dfm_out, "try-error") || is.null(dfm_out)) {
                message(sprintf("  [SKIP] DFM failed for %s", curr_date))
                next
            }

            # Extract the WARN aggregate (implied by factor)
            # K&L use "WARN_hat" implied by the factor
            warn_factor_ts <- dfm_out$results$warn_hat

            if (is.null(warn_factor_ts) || length(warn_factor_ts) == 0) {
                message(sprintf("  [SKIP] warn_hat is NULL or empty for %s", curr_date))
                next
            }

            # Create a dataframe for WARN history
            warn_hist <- tibble(
                date = dfm_out$results$date,
                warn_level = as.numeric(warn_factor_ts)
            ) %>%
                mutate(
                    # K&L use Change in WARN (scaled by 1000) in the VAR
                    d_warn = (warn_level - lag(warn_level)) / 1000
                )

            # 3. Macro Data (simulating availability at time t)
            curr_macro_raw <- macro_df %>% filter(date <= curr_date)

            if (nrow(curr_macro_raw) < 30) {
                message(sprintf("  [SKIP] Not enough macro data for %s", curr_date))
                next
            }

            curr_macro_vars <- calc_labor_flows(curr_macro_raw)

            # --- B. Construct VAR Datasets ---

            # For pseudo-real-time forecasting, we need to compute national aggregates
            # and supersectors using ONLY data available up to curr_date

            # 1. Compute national aggregate from seasonally adjusted sectors
            # Sum sectors to get national total
            curr_national_warn <- curr_sa_data %>%
                filter(series_type == "Sector") %>%
                group_by(date) %>%
                summarize(
                    value_raw = sum(value_raw, na.rm = TRUE),
                    value_sa = sum(value_sa, na.rm = TRUE),
                    .groups = "drop"
                ) %>%
                mutate(
                    series_type = "National",
                    series_id = "Total"
                )

            # 2. Compute sector factors from curr_sa_data
            # Extract sector data and prepare for orthogonalize_sectors
            curr_sector_sa <- curr_sa_data %>%
                filter(series_type == "Sector") %>%
                ungroup() %>%
                dplyr::select(date, series_id, value_sa)

            # Run orthogonalization
            curr_ortho <- orthogonalize_sectors(
                sector_raw = curr_sector_sa,
                national_agg = curr_national_warn,
                n_factors = 3
            )
            curr_supersectors <- curr_ortho$factors

            # 3. Prepare WARN series for VAR
            # WARN_agg: National aggregate
            curr_warn_agg_ts <- curr_national_warn %>%
                filter(series_type == "National") %>%
                dplyr::select(date, warn_agg = value_sa) %>%
                mutate(d_warn_agg = (warn_agg - lag(warn_agg)) / 1000)

            # Merge all WARN data sources
            var_data_full <- curr_macro_vars %>%
                left_join(warn_hist, by = "date") %>%
                left_join(curr_warn_agg_ts, by = "date") %>%
                left_join(curr_supersectors, by = "date") %>%
                arrange(date) %>%
                drop_na()

            # Define Endogenous Variables for each VAR model:
            # Model 1: Baseline (no WARN)
            # Model 2: WARN_hat (K&L DFM-implied layoffs)
            # Model 3: WARN_hat_sectors (DFM-implied + orthogonalized sector factors)
            # Model 4: WARN_agg (National aggregate)
            # Model 5: WARN_agg_sectors (National aggregate + orthogonalized sector factors)

            data_baseline <- var_data_full %>%
                dplyr::select(ln_find, ln_sep, d_ln_ur, ln_uic, d_payems)

            data_warn_hat <- var_data_full %>%
                dplyr::select(ln_find, ln_sep, d_ln_ur, ln_uic, d_payems, d_warn)

            data_warn_hat_sectors <- var_data_full %>%
                dplyr::select(ln_find, ln_sep, d_ln_ur, ln_uic, d_payems, d_warn, PC1, PC2, PC3)

            data_warn_agg <- var_data_full %>%
                dplyr::select(ln_find, ln_sep, d_ln_ur, ln_uic, d_payems, d_warn_agg)

            data_warn_agg_sectors <- var_data_full %>%
                dplyr::select(ln_find, ln_sep, d_ln_ur, ln_uic, d_payems, d_warn_agg, PC1, PC2, PC3)

            # --- C. Estimate VARs ---

            # Helper function to estimate VAR robustly
            estimate_robust_var <- function(data, p, type) {
                # Identify constant columns (sd approx 0)
                # Exclude date column if present (though we selected specific cols)
                numeric_cols <- sapply(data, is.numeric)
                sds <- sapply(data[, numeric_cols], sd, na.rm = TRUE)
                constant_cols <- names(sds)[sds < 1e-6]

                if (length(constant_cols) > 0) {
                    # message(sprintf("  Dropping constant columns: %s", paste(constant_cols, collapse = ", ")))
                    data <- data[, !names(data) %in% constant_cols]
                }

                # Check if we have enough columns left for a VAR (need at least 2 for system, or 1 for AR)
                if (ncol(data) < 2) {
                    return(NULL)
                }

                tryCatch(
                    {
                        VAR(data, p = p, type = type)
                    },
                    error = function(e) {
                        warning(sprintf("  VAR estimation failed: %s", e$message))
                        return(NULL)
                    }
                )
            }

            # Model 1: Baseline VAR
            model_base <- estimate_robust_var(data_baseline, p = VAR_LAGS, type = "const")

            # Model 2: WARN_hat VAR (K&L approach)
            model_warn_hat <- estimate_robust_var(data_warn_hat, p = VAR_LAGS, type = "const")

            # Model 3: WARN_hat_sectors VAR
            model_warn_hat_sectors <- estimate_robust_var(data_warn_hat_sectors, p = VAR_LAGS, type = "const")

            # Model 4: WARN_agg VAR
            model_warn_agg <- estimate_robust_var(data_warn_agg, p = VAR_LAGS, type = "const")

            # Model 5: WARN_agg_sectors VAR
            model_warn_agg_sectors <- estimate_robust_var(data_warn_agg_sectors, p = VAR_LAGS, type = "const")

            # --- D. Forecast Forward ---

            fc_base <- predict(model_base, n.ahead = max(HORIZONS))
            fc_warn_hat <- predict(model_warn_hat, n.ahead = max(HORIZONS))
            fc_warn_hat_sectors <- predict(model_warn_hat_sectors, n.ahead = max(HORIZONS))
            fc_warn_agg <- predict(model_warn_agg, n.ahead = max(HORIZONS))
            fc_warn_agg_sectors <- predict(model_warn_agg_sectors, n.ahead = max(HORIZONS))

            # --- E. Process Forecasts (Recover UR and Payroll Levels) ---

            # Last actuals for reconstruction
            last_ur <- tail(curr_macro_vars$UNRATE, 1)
            last_pe <- tail(curr_macro_vars$PAYEMS, 1)

            models <- list(
                Baseline = fc_base,
                WARN_hat = fc_warn_hat,
                WARN_hat_sectors = fc_warn_hat_sectors,
                WARN_agg = fc_warn_agg,
                WARN_agg_sectors = fc_warn_agg_sectors
            )

            for (m_name in names(models)) {
                preds <- models[[m_name]]$fcst

                # Extract predicted vectors
                pred_g <- preds$ln_find[, "fcst"]
                pred_s <- preds$ln_sep[, "fcst"]
                pred_d_ur <- preds$d_ln_ur[, "fcst"]
                pred_d_pe <- preds$d_payems[, "fcst"]

                # 1. Payroll Forecast (Level)
                # VAR predicts change, so we cumsum
                fc_pe_level <- last_pe + cumsum(pred_d_pe)

                # 2. Unemployment Rate (SSUR Method)
                # The paper uses the flow forecasts to iterate the UR
                # formula: ur_{t+1} = (1 - exp(-(g+s))) * ur* + exp(-(g+s)) * ur_t
                # where ur* = s / (s + g)

                fc_ur_ssur <- numeric(max(HORIZONS))
                curr_ur_rec <- last_ur / 100 # Convert percent to decimal

                for (h in 1:max(HORIZONS)) {
                    # Convert log rates back to levels
                    g_h <- exp(pred_g[h] / 100)
                    s_h <- exp(pred_s[h] / 100)

                    # Steady State UR
                    ur_star <- s_h / (s_h + g_h)

                    # Convergence speed
                    lambda <- exp(-(s_h + g_h))

                    # Update UR
                    next_ur <- (1 - lambda) * ur_star + lambda * curr_ur_rec
                    fc_ur_ssur[h] <- next_ur * 100 # Convert back to percent

                    # Update state for next step
                    curr_ur_rec <- next_ur
                }

                # Store Results
                for (h in HORIZONS) {
                    target_date <- curr_date %m+% months(h)

                    results_list[[length(results_list) + 1]] <- tibble(
                        origin_date = curr_date,
                        target_date = target_date,
                        horizon = h,
                        model = m_name,

                        # Payroll Forecast
                        pred_payems = fc_pe_level[h],

                        # UR Forecast (SSUR Method - Preferred by paper)
                        pred_ur = fc_ur_ssur[h]
                    )
                }
            }
        },
        error = function(e) {
            message(sprintf("  [ERROR] %s: %s", curr_date, e$message))
        }
    )
}

# 3. Evaluation ----------------------------------------------------------------

all_forecasts <- bind_rows(results_list)

# Check if we have any forecasts
if (nrow(all_forecasts) == 0) {
    stop("No forecasts were generated. All periods may have encountered errors during DFM estimation.")
}

message(sprintf("\nGenerated %d forecasts across %d periods", nrow(all_forecasts), length(eval_dates)))

# Prepare actuals for evaluation
actuals_eval <- macro_raw %>%
    filter(date >= min(all_forecasts$target_date), date <= max(all_forecasts$target_date)) %>%
    dplyr::select(date, act_ur = UNRATE, act_payems = PAYEMS)

# Join and Calculate Error
eval_df <- all_forecasts %>%
    left_join(actuals_eval, by = c("target_date" = "date")) %>%
    mutate(
        error_UR = pred_ur - act_ur,
        error_PAYEMS = pred_payems - act_payems
    )

# Calculate RMSPE
metrics <- eval_df %>%
    group_by(model, horizon) %>%
    summarize(
        RMSPE_UR = sqrt(mean(error_UR^2, na.rm = TRUE)),
        RMSPE_PAYEMS = sqrt(mean(error_PAYEMS^2, na.rm = TRUE)),
        n = n(),
        .groups = "drop"
    ) %>%
    mutate(model = factor(model, levels = c(
        "Baseline",
        "WARN_hat",
        "WARN_hat_sectors",
        "WARN_agg",
        "WARN_agg_sectors"
    ))) %>%
    arrange(model, horizon)

print(metrics)

write_csv(eval_df, file.path(OUTPUT_DIR, "five_model_forecast_errors.csv"))
write_csv(metrics, file.path(OUTPUT_DIR, "five_model_metrics.csv"))

message("✓ Forecast comparison complete!")
message(sprintf("  Results saved to: %s", OUTPUT_DIR))
