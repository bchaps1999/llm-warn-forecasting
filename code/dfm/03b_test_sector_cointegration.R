# ==============================================================================
# Test Cointegration Within Super-Sectors (State Series)
# ==============================================================================
#
# This script tests for cointegration among the constituent state-level series
# within each super-sector. This validates the single-factor DFM assumption.
#
# Methodology:
# 1. For each Super-Sector (Goods, Services, Knowledge Work):
# 2. Select the top 5 states by total layoff volume (to keep VAR tractable).
# 3. Perform Unit Root Tests (ADF, KPSS) on these state series.
# 4. Perform Johansen Cointegration Test on the panel of top states.
#
# Data:
# - data/clean/aggregated/warn_sa_series.csv (StateSuperSector series)
#
# ==============================================================================

library(tidyverse)
library(urca)
library(vars)
library(lubridate)

# Configuration ----------------------------------------------------------------
INPUT_FILE <- "data/clean/aggregated/warn_sa_series.csv"
OUTPUT_DIR <- "output/analysis/cointegration_sector"
TOP_N_STATES <- 5

# States to exclude (consistent with DFM)
EXCLUDED_STATES <- c(
    "Alaska", "Idaho", "Kentucky", "North Dakota", "New Mexico",
    "Oklahoma", "Rhode Island", "Utah", "West Virginia"
)

message("=" %>% rep(80) %>% paste(collapse = ""))
message("Testing Cointegration Within Super-Sectors")
message("=" %>% rep(80) %>% paste(collapse = ""))

# Create output directory
if (!dir.exists(OUTPUT_DIR)) {
    dir.create(OUTPUT_DIR, recursive = TRUE)
}

# Load Data --------------------------------------------------------------------
message("\n1. Loading data...")

sa_data <- read_csv(INPUT_FILE, show_col_types = FALSE) %>%
    filter(series_type == "StateSuperSector") %>%
    separate(series_id, into = c("state", "super_sector"), sep = "_", extra = "merge") %>%
    filter(!state %in% EXCLUDED_STATES)

message(sprintf("  Loaded %d observations", nrow(sa_data)))

# Process Each Super-Sector ----------------------------------------------------
super_sectors <- unique(sa_data$super_sector)

for (ss in super_sectors) {
    message(sprintf("\n" %>% paste(rep("-", 60), collapse = "")))
    message(sprintf("Analyzing Super-Sector: %s", ss))
    message("-" %>% rep(60) %>% paste(collapse = ""))

    # 1. Select Top States
    ss_data <- sa_data %>% filter(super_sector == ss)

    top_states <- ss_data %>%
        group_by(state) %>%
        summarize(total_layoffs = sum(value_sa, na.rm = TRUE), .groups = "drop") %>%
        arrange(desc(total_layoffs)) %>%
        head(TOP_N_STATES) %>%
        pull(state)

    message(sprintf("  Top %d States: %s", TOP_N_STATES, paste(top_states, collapse = ", ")))

    # 2. Prepare Time Series Matrix
    ts_df <- ss_data %>%
        filter(state %in% top_states) %>%
        dplyr::select(date, state, value_sa) %>%
        pivot_wider(names_from = state, values_from = value_sa) %>%
        arrange(date) %>%
        drop_na() # VAR requires balanced panel

    if (nrow(ts_df) < 50) {
        message("  Warning: Too few observations after dropping NAs. Skipping.")
        next
    }

    start_date <- min(ts_df$date)
    ts_mat <- ts(ts_df %>% dplyr::select(-date),
        start = c(year(start_date), month(start_date)),
        frequency = 12
    )

    # 3. Unit Root Tests (Brief Check)
    message("\n  Unit Root Tests (ADF):")
    n_non_stationary <- 0

    for (st in top_states) {
        x <- ts_mat[, st]
        # Log transform for stability if needed, but SA data is already processed
        # Let's stick to levels as provided

        adf <- ur.df(x, type = "trend", selectlags = "AIC")
        stat <- adf@teststat[1]
        crit <- adf@cval[1, "5pct"]

        is_stationary <- stat < crit
        if (!is_stationary) n_non_stationary <- n_non_stationary + 1

        message(sprintf(
            "    %s: ADF=%.2f (Crit=%.2f) -> %s",
            st, stat, crit,
            ifelse(is_stationary, "Stationary", "Non-Stationary")
        ))
    }

    # 4. Johansen Cointegration Test
    message("\n  Johansen Cointegration Test:")

    # Select Lag Length
    lag_select <- VARselect(ts_mat, lag.max = 8, type = "const")
    best_lag <- lag_select$selection["AIC(n)"]
    message(sprintf("    Optimal Lag (AIC): %d", best_lag))

    # Run Test
    # K must be at least 2 for Johansen in urca? No, K is lag order of VAR.
    # If best_lag is 1, we might need to set K=2 minimum for VECM formulation?
    # ca.jo: K is the lag order of the level VAR.

    K_val <- max(2, best_lag)

    tryCatch(
        {
            johansen <- ca.jo(ts_mat, type = "trace", ecdet = "const", K = K_val, spec = "longrun")

            # Extract Results
            trace_stats <- johansen@teststat
            crit_vals <- johansen@cval

            # Summary Table
            res_table <- tibble(
                Hypothesis = names(trace_stats),
                Trace_Stat = trace_stats,
                Crit_5pct = crit_vals[, "5pct"],
                Reject_H0 = trace_stats > crit_vals[, "5pct"]
            )

            print(res_table)

            n_cointegrating <- sum(res_table$Reject_H0)
            message(sprintf(
                "\n  Conclusion: Found %d cointegrating relationship(s) among top %d states.",
                n_cointegrating, TOP_N_STATES
            ))

            if (n_cointegrating > 0) {
                message("  -> Validates single-factor DFM (common trend exists).")
            } else {
                message("  -> Weak evidence of common trend among top states.")
            }

            # Save results
            write_csv(res_table, file.path(OUTPUT_DIR, sprintf("johansen_%s.csv", tolower(str_replace_all(ss, " ", "_")))))
        },
        error = function(e) {
            message(sprintf("    Error in Johansen test: %s", e$message))
        }
    )
}

message("\n✓ Sector-level cointegration testing complete!")
