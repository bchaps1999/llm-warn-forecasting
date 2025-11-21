# ==============================================================================
# Test Stationarity and Cointegration of Industry Factors
# ==============================================================================
#
# This script performs formal statistical tests on the estimated industry factors
# to determine if they are non-stationary and cointegrated.
#
# Tests:
# 1. Unit Root Tests (Stationarity):
#    - Augmented Dickey-Fuller (ADF): H0 = Unit Root (Non-Stationary)
#    - KPSS Test: H0 = Stationary
# 2. Cointegration Tests:
#    - Johansen Test: Tests for number of cointegrating relationships (r)
#
# Data:
# - data/clean/dfm/warn_industry_factors.csv
#
# ==============================================================================

library(tidyverse)
library(urca)
library(vars)

# Configuration ----------------------------------------------------------------
INPUT_FILE <- "data/clean/dfm/warn_industry_factors.csv"
OUTPUT_DIR <- "output/analysis/stationarity"

message("=" %>% rep(80) %>% paste(collapse = ""))
message("Testing Stationarity and Cointegration")
message("=" %>% rep(80) %>% paste(collapse = ""))

# Create output directory
if (!dir.exists(OUTPUT_DIR)) {
    dir.create(OUTPUT_DIR, recursive = TRUE)
}

# Load Data --------------------------------------------------------------------
message("\n1. Loading factor estimates...")

df <- read_csv(INPUT_FILE, show_col_types = FALSE) %>%
    dplyr::select(date, super_sector, factor) %>%
    pivot_wider(names_from = super_sector, values_from = factor) %>%
    arrange(date)

# Convert to time series object
# Assuming monthly data starting from the first date
start_date <- min(df$date)
ts_data <- ts(df %>% dplyr::select(-date),
    start = c(year(start_date), month(start_date)),
    frequency = 12
)

message(sprintf("  Loaded %d observations", nrow(df)))
message(sprintf("  Series: %s", paste(colnames(ts_data), collapse = ", ")))

# 1. Unit Root Tests -----------------------------------------------------------
message("\n2. Performing Unit Root Tests...")

results_ur <- list()
series_names <- colnames(ts_data)

for (series in series_names) {
    message(sprintf("\n  Testing: %s", series))
    x <- ts_data[, series]

    # ADF Test (Null: Unit Root / Non-Stationary)
    # We include a drift and trend as economic series often have trends
    adf <- ur.df(x, type = "trend", selectlags = "AIC")
    adf_stat <- adf@teststat[1]
    adf_crit_5 <- adf@cval[1, "5pct"]

    # KPSS Test (Null: Stationary)
    kpss <- ur.kpss(x, type = "tau", lags = "short")
    kpss_stat <- kpss@teststat
    kpss_crit_5 <- kpss@cval[1, "5pct"]

    message(sprintf("    ADF Statistic: %.3f (Crit 5%%: %.3f)", adf_stat, adf_crit_5))
    message(sprintf("    KPSS Statistic: %.3f (Crit 5%%: %.3f)", kpss_stat, kpss_crit_5))

    # Interpretation
    is_stationary_adf <- adf_stat < adf_crit_5
    is_stationary_kpss <- kpss_stat < kpss_crit_5

    conclusion <- case_when(
        is_stationary_adf & is_stationary_kpss ~ "Stationary (Robust)",
        !is_stationary_adf & !is_stationary_kpss ~ "Non-Stationary (Robust)",
        is_stationary_adf & !is_stationary_kpss ~ "Ambiguous (ADF says Stationary, KPSS says Non-Stationary)",
        !is_stationary_adf & is_stationary_kpss ~ "Ambiguous (ADF says Non-Stationary, KPSS says Stationary)"
    )

    message(sprintf("    Conclusion: %s", conclusion))

    results_ur[[series]] <- tibble(
        Series = series,
        ADF_Stat = adf_stat,
        ADF_Crit_5pct = adf_crit_5,
        KPSS_Stat = kpss_stat,
        KPSS_Crit_5pct = kpss_crit_5,
        Conclusion = conclusion
    )
}

# Save Unit Root Results
df_ur <- bind_rows(results_ur)
write_csv(df_ur, file.path(OUTPUT_DIR, "unit_root_results.csv"))

# 2. Cointegration Test (Johansen) ---------------------------------------------
message("\n3. Performing Johansen Cointegration Test...")

# Check if all are non-stationary (or at least mixed)
# If all are stationary, cointegration is moot (they are just correlated)
n_non_stationary <- sum(str_detect(df_ur$Conclusion, "Non-Stationary"))

if (n_non_stationary < 2) {
    message("  Warning: Fewer than 2 robustly non-stationary series found.")
    message("  Cointegration test may not be strictly applicable, but running for completeness.")
}

# Select lag length for VAR
lag_select <- VARselect(ts_data, lag.max = 12, type = "const")
best_lag <- lag_select$selection["AIC(n)"]
message(sprintf("  Optimal lag length (AIC): %d", best_lag))

# Run Johansen Test (Trace Statistic)
# type = "trace", ecdet = "const" (intercept in cointegrating eq)
# K = lag order of VAR (Johansen function takes lag order of VAR levels)
johansen_trace <- ca.jo(ts_data, type = "trace", ecdet = "const", K = best_lag, spec = "longrun")

message("\n  Johansen Test Results (Trace Statistic):")
summary(johansen_trace)

# Extract results manually for cleaner output
trace_stats <- johansen_trace@teststat
crit_vals <- johansen_trace@cval

# Determine rank (r)
# Test r=0 (Null: no cointegration) vs r>0
# Test r<=1 vs r>1, etc.
# We reject Null if Test Stat > Critical Value

r <- 0
for (i in length(trace_stats):1) {
    # trace_stats are ordered r=0, r<=1... but vector is named "r<=2", "r<=1", "r=0" in reverse?
    # ca.jo output is tricky. Let's rely on summary() print or careful indexing.
    # Actually, teststat[i] corresponds to H0: r <= i-1 (Wait, check documentation)
    # urca documentation: teststat is ordered from r=0 to r=p-1.
    # But let's print the table clearly.
}

# Create a summary table
johansen_table <- tibble(
    Hypothesis = names(trace_stats),
    Trace_Statistic = trace_stats,
    Crit_10pct = crit_vals[, "10pct"],
    Crit_5pct = crit_vals[, "5pct"],
    Crit_1pct = crit_vals[, "1pct"],
    Reject_H0_5pct = trace_stats > crit_vals[, "5pct"]
)

print(johansen_table)
write_csv(johansen_table, file.path(OUTPUT_DIR, "johansen_results.csv"))

# Interpretation
n_cointegrating <- sum(johansen_table$Reject_H0_5pct)
message(sprintf("\n  Conclusion: Found %d cointegrating relationship(s) at 5%% significance.", n_cointegrating))

if (n_cointegrating > 0) {
    message("  -> Evidence supports a VECM / CDFM approach.")
} else {
    message("  -> No evidence of cointegration. A standard VAR (on differences) or separate DFMs may be sufficient.")
}

message("\n✓ Stationarity and Cointegration testing complete!")
