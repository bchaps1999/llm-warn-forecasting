# ==============================================================================
# WARN National Aggregate: Create National Time Series
# ==============================================================================
#
# This script creates national aggregates from seasonally adjusted series:
# 1. National Total (sum of sectors)
# 2. By Sector (11 CES sectors)
# 3. Adds smoothed trends (EMA)
#
# Inputs:
# - data/clean/aggregated/warn_sa_series.csv
#
# Output:
# - data/clean/aggregated/warn_national_aggregate.csv
#
# ==============================================================================

library(tidyverse)
library(lubridate)
library(TTR) # For exponential moving average

# Configuration ----------------------------------------------------------------
INPUT_DIR <- "data/clean/aggregated"
OUTPUT_DIR <- "results/build/aggregate"

SA_INPUT_FILE <- file.path(INPUT_DIR, "warn_sa_series.csv")
OUTPUT_FILE <- file.path(OUTPUT_DIR, "warn_national_aggregate.csv")

EMA_WINDOW <- 6 # Months for exponential moving average

# Helper Function: Aggregate National WARN -------------------------------------
aggregate_national_warn <- function(sa_data, min_states_threshold = 5) {
  # 1. Create National Total from Sectors ---------------------------------------
  # message("\n1. Creating national total from sectors...")

  national_total <- sa_data %>%
    filter(series_type == "Sector") %>%
    group_by(date) %>%
    summarize(
      value_raw = sum(value_raw, na.rm = TRUE),
      value_sa = sum(value_sa, na.rm = TRUE),
      .groups = "drop"
    ) %>%
    mutate(
      series_type = "National",
      series_id = "Total",
      # Add exponential moving average
      value_sa_ema = as.numeric(EMA(value_sa, n = EMA_WINDOW))
    )

  # 2. Add EMA to Sector Series -------------------------------------------------
  # message("\n2. Adding exponential moving averages to sectors...")

  sector_with_ema <- sa_data %>%
    filter(series_type == "Sector") %>%
    group_by(series_id) %>%
    arrange(date) %>%
    mutate(value_sa_ema = as.numeric(EMA(value_sa, n = EMA_WINDOW))) %>%
    ungroup()

  # 3. Combine All Series --------------------------------------------------------
  # message("\n3. Combining all series...")

  national_aggregate <- bind_rows(
    national_total,
    sector_with_ema
  ) %>%
    arrange(series_type, series_id, date) %>%
    dplyr::select(series_type, series_id, date, value_raw, value_sa, value_sa_ema)

  # 4. Filter by Minimum State Count --------------------------------------------
  # message(sprintf("\n4. Filtering for minimum %d states...", min_states_threshold))

  # Count states per month
  state_counts <- sa_data %>%
    filter(series_type == "State") %>%
    group_by(date) %>%
    summarize(n_states = n_distinct(series_id), .groups = "drop")

  # Find start date
  valid_dates <- state_counts %>%
    filter(n_states >= min_states_threshold)

  if (nrow(valid_dates) > 0) {
    start_date <- min(valid_dates$date)
    # message(sprintf("  Start date determined: %s", start_date))

    # Filter aggregate
    national_aggregate <- national_aggregate %>%
      filter(date >= start_date)
  } else {
    warning(sprintf("  No months found with >= %d states! Series not filtered.", min_states_threshold))
  }

  return(national_aggregate)
}

# Execution Block (Run if sourced directly) ------------------------------------
if (sys.nframe() == 0) {
  message("=" %>% rep(80) %>% paste(collapse = ""))
  message("WARN National Aggregate")
  message("=" %>% rep(80) %>% paste(collapse = ""))

  # Load SA Series
  if (file.exists(SA_INPUT_FILE)) {
    sa_data <- read_csv(SA_INPUT_FILE, show_col_types = FALSE)

    # Run Aggregation
    national_aggregate <- aggregate_national_warn(sa_data, min_states_threshold = 5)

    # Export Data
    if (!dir.exists(OUTPUT_DIR)) {
      dir.create(OUTPUT_DIR, recursive = TRUE)
    }

    write_csv(national_aggregate, OUTPUT_FILE)
    message(sprintf("  ✓ Saved to: %s", OUTPUT_FILE))

    # Summary
    message("\nSummary:")
    national_aggregate %>%
      group_by(series_type) %>%
      summarize(
        n_series = n_distinct(series_id),
        start_date = min(date),
        end_date = max(date),
        n_obs = n(),
        .groups = "drop"
      ) %>%
      print()

    # Create Visualization
    message("\nCreating visualization...")

    plot_data <- national_aggregate %>%
      filter(series_type == "National") %>%
      select(date, value_sa, value_sa_ema) %>%
      pivot_longer(cols = c(value_sa, value_sa_ema), names_to = "series", values_to = "value") %>%
      filter(!is.na(value))

    p <- ggplot(plot_data, aes(x = date, y = value, color = series)) +
      geom_line(linewidth = 0.8) +
      scale_color_manual(
        values = c("value_sa" = "grey60", "value_sa_ema" = "darkblue"),
        labels = c("value_sa" = "Seasonally Adjusted", "value_sa_ema" = "6-Month EMA")
      ) +
      labs(
        title = "WARN National Layoffs (Seasonally Adjusted)",
        subtitle = "CES-weighted implied national estimates from sector aggregation",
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
      ) +
      coord_cartesian(ylim = c(0, 75000))

    plot_path <- file.path(OUTPUT_DIR, "figures", "national_aggregate_plot.pdf")
    # Ensure figures subdirectory exists
    if (!dir.exists(file.path(OUTPUT_DIR, "figures"))) {
      dir.create(file.path(OUTPUT_DIR, "figures"), recursive = TRUE)
    }
    ggsave(filename = plot_path, plot = p, width = 12, height = 8)
    message(sprintf("  ✓ Plot saved to: %s", plot_path))
  } else {
    message("SA input file not found.")
  }
}
