#!/usr/bin/env Rscript
# Quick test of improved seasonal adjustment

set.seed(123)
library(tidyverse)

source("code/build/03_aggregate/03_seasonal_adjustment.R")

state_raw <- read_csv("results/build/aggregate/warn_state_month.csv", show_col_types = FALSE)
sector_raw <- read_csv("results/build/aggregate/warn_sector_month.csv", show_col_types = FALSE)

# Test on the problematic periods
eval_dates <- seq(as.Date("2008-01-01"), as.Date("2008-12-01"), by = "month")

cat("Testing improved StructTS on 12 forecast periods:\n\n")
cat("Period | States | Sectors | Skipped\n")
cat("-------|--------|---------|--------\n")

for (i in seq_along(eval_dates)) {
  curr_date <- eval_dates[i]

  curr_state_raw <- state_raw %>% filter(month <= curr_date)
  curr_sector_raw <- sector_raw %>% filter(month <= curr_date)

  # Capture messages to count skips
  msgs <- capture.output({
    result <- seasonal_adjust_warn(curr_state_raw, curr_sector_raw)
  }, type = "message")

  n_skipped <- sum(grepl("\\[SKIP\\]", msgs))

  if (!is.null(result)) {
    n_states <- length(unique(result[result$series_type == "State", "series_id"]))
    n_sectors <- length(unique(result[result$series_type == "Sector", "series_id"]))
    cat(sprintf("%6s | %6d | %7d | %7d\n",
                format(curr_date, "%b %y"), n_states, n_sectors, n_skipped))
  } else {
    cat(sprintf("%6s | FAILED | FAILED  | FAILED\n", format(curr_date, "%b %y")))
  }
}

cat("\nTest complete!\n")
