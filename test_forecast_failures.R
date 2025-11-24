#!/usr/bin/env Rscript
# Quick diagnostic: test a sample of forecast periods to find failures

set.seed(123)
library(tidyverse)
library(vars)
library(fredr)

# Source dependencies (reload to get latest fixes)
rm(list=c("seasonal_adjust_warn", "estimate_state_dfm", "orthogonalize_sectors"))
BUILD_DIR <- "code/build"
DFM_DIR <- "code/dfm"
source(file.path(BUILD_DIR, "03_aggregate", "03_seasonal_adjustment.R"))
source(file.path(BUILD_DIR, "03_aggregate", "04_national_aggregate.R"))
source(file.path(BUILD_DIR, "03_aggregate", "05_orthogonalize_sectors.R"))
source(file.path(BUILD_DIR, "03_aggregate", "05b_orthogonalize_sectors.R"))
source(file.path(DFM_DIR, "01a_estimate_state_dfm.R"))

fredr_set_key("372573ac627124075fd928fe5bdd5897")

# Load data
state_raw <- read_csv("results/build/aggregate/warn_state_month.csv", show_col_types = FALSE)
sector_raw <- read_csv("results/build/aggregate/warn_sector_month.csv", show_col_types = FALSE)

# Test sample of periods across the range
test_dates <- c(
  as.Date("2008-12-01"),  # Early
  as.Date("2010-06-01"),  # Mid 2010
  as.Date("2012-06-01"),  # 2012 (lots of failures)
  as.Date("2014-06-01"),  # 2014
  as.Date("2016-06-01"),  # 2016
  as.Date("2021-06-01"),  # Post-COVID
  as.Date("2023-06-01")   # Recent
)

cat("Testing sample forecast periods for failures:\n\n")

for (curr_date in test_dates) {
  cat(sprintf("\n=== Testing %s ===\n", curr_date))

  tryCatch({
    # Get data up to this date
    curr_state_raw <- state_raw %>% filter(month <= curr_date)
    curr_sector_raw <- sector_raw %>% filter(month <= curr_date)

    cat(sprintf("  States: %d, Sectors: %d\n",
                n_distinct(curr_state_raw$state),
                n_distinct(curr_sector_raw$sector)))

    # Seasonal adjustment
    curr_sa_data <- seasonal_adjust_warn(curr_state_raw, curr_sector_raw)

    if (is.null(curr_sa_data)) {
      cat("  [FAIL] Seasonal adjustment returned NULL\n")
      next
    }

    cat(sprintf("  SA series: %d states, %d sectors\n",
                sum(curr_sa_data$series_type == "State"),
                sum(curr_sa_data$series_type == "Sector")))

    # DFM
    dfm_out <- estimate_state_dfm(curr_sa_data, verbose = FALSE)

    if (is.null(dfm_out)) {
      cat("  [FAIL] DFM returned NULL\n")
      next
    }

    cat("  DFM: OK\n")

    # National aggregate
    curr_national_warn <- curr_sa_data %>%
      filter(series_type == "Sector") %>%
      group_by(date) %>%
      summarize(value_sa = sum(value_sa, na.rm = TRUE), .groups = "drop") %>%
      mutate(series_type = "National", series_id = "Total")

    # Orthogonalize sectors
    curr_sector_sa <- curr_sa_data %>%
      filter(series_type == "Sector") %>%
      select(date, series_id, value_sa)

    curr_ortho <- orthogonalize_sectors(
      sector_raw = curr_sector_sa,
      national_agg = curr_national_warn,
      n_factors = 3
    )

    cat("  Orthogonalization: OK\n")
    cat("  [SUCCESS]\n")

  }, error = function(e) {
    cat(sprintf("  [ERROR] %s\n", e$message))
  })
}

cat("\n\nDiagnostic complete!\n")
