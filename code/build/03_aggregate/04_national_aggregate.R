# ==============================================================================
# WARN National Aggregate: Create National Time Series
# ==============================================================================
#
# This script creates national aggregates from seasonally adjusted series:
# 1. National Total (sum of super-sectors)
# 2. By Super-Sector (Goods-Producing, Service-Providing, Knowledge Work)
# 3. By Sector (11 CES sectors)
# 4. Adds smoothed trends (EMA)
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
library(TTR)  # For exponential moving average

# Configuration ----------------------------------------------------------------
INPUT_DIR <- "data/clean/aggregated"
OUTPUT_DIR <- "data/clean/aggregated"

SA_INPUT_FILE <- file.path(INPUT_DIR, "warn_sa_series.csv")
OUTPUT_FILE <- file.path(OUTPUT_DIR, "warn_national_aggregate.csv")

EMA_WINDOW <- 6  # Months for exponential moving average

message("=" %>% rep(80) %>% paste(collapse = ""))
message("WARN National Aggregate")
message("=" %>% rep(80) %>% paste(collapse = ""))

# 1. Load SA Series ------------------------------------------------------------
message("\n1. Loading seasonally adjusted series...")

sa_data <- read_csv(SA_INPUT_FILE, show_col_types = FALSE)

message(sprintf("  Loaded %s observations", format(nrow(sa_data), big.mark = ",")))
message(sprintf("  Series types: %s", paste(unique(sa_data$series_type), collapse = ", ")))

# 2. Create National Total from Super-Sectors ---------------------------------
message("\n2. Creating national total from super-sectors...")

national_total <- sa_data %>%
  filter(series_type == "SuperSector") %>%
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

message(sprintf("  Created national total: %d months", nrow(national_total)))
message(sprintf("  Average SA layoffs: %s",
                format(round(mean(national_total$value_sa)), big.mark = ",")))

# 3. Add EMA to Super-Sector Series -------------------------------------------
message("\n3. Adding exponential moving averages to super-sectors...")

supersector_with_ema <- sa_data %>%
  filter(series_type == "SuperSector") %>%
  group_by(series_id) %>%
  arrange(date) %>%
  mutate(value_sa_ema = as.numeric(EMA(value_sa, n = EMA_WINDOW))) %>%
  ungroup()

message(sprintf("  Added EMA to %d super-sectors", n_distinct(supersector_with_ema$series_id)))

# 4. Add EMA to Sector Series -------------------------------------------------
message("\n4. Adding exponential moving averages to sectors...")

sector_with_ema <- sa_data %>%
  filter(series_type == "Sector") %>%
  group_by(series_id) %>%
  arrange(date) %>%
  mutate(value_sa_ema = as.numeric(EMA(value_sa, n = EMA_WINDOW))) %>%
  ungroup()

message(sprintf("  Added EMA to %d sectors", n_distinct(sector_with_ema$series_id)))

# 5. Combine All Series --------------------------------------------------------
message("\n5. Combining all series...")

national_aggregate <- bind_rows(
  national_total,
  supersector_with_ema,
  sector_with_ema
) %>%
  arrange(series_type, series_id, date) %>%
  select(series_type, series_id, date, value_raw, value_sa, value_sa_ema)

message(sprintf("  Combined aggregate: %s observations",
                format(nrow(national_aggregate), big.mark = ",")))

# 6. Export Data ---------------------------------------------------------------
message("\n6. Exporting data...")

if (!dir.exists(OUTPUT_DIR)) {
  dir.create(OUTPUT_DIR, recursive = TRUE)
}

write_csv(national_aggregate, OUTPUT_FILE)
message(sprintf("  ✓ Saved to: %s", OUTPUT_FILE))

# 7. Summary and Visualization ------------------------------------------------
message("\n" %>% paste(rep("=", 80), collapse = ""))
message("SUMMARY")
message("=" %>% rep(80) %>% paste(collapse = ""))

# Summary by series type
summary_table <- national_aggregate %>%
  group_by(series_type) %>%
  summarize(
    n_series = n_distinct(series_id),
    start_date = min(date),
    end_date = max(date),
    n_obs = n(),
    .groups = "drop"
  )

print(summary_table)

# National total recent values
message("\nNational Total - Last 12 Months:")
national_total %>%
  arrange(desc(date)) %>%
  head(12) %>%
  mutate(
    date = as.character(date),
    value_sa = format(round(value_sa), big.mark = ","),
    value_sa_ema = format(round(value_sa_ema), big.mark = ",")
  ) %>%
  select(date, value_sa, value_sa_ema) %>%
  print()

# Super-sector averages
message("\nSuper-Sector Averages (SA):")
national_aggregate %>%
  filter(series_type == "SuperSector") %>%
  group_by(series_id) %>%
  summarize(
    n_months = n(),
    avg_sa = mean(value_sa, na.rm = TRUE),
    recent_sa = last(value_sa),
    .groups = "drop"
  ) %>%
  arrange(desc(avg_sa)) %>%
  print()

# Top sectors
message("\nTop 5 Sectors by Average SA Layoffs:")
national_aggregate %>%
  filter(series_type == "Sector") %>%
  group_by(series_id) %>%
  summarize(
    n_months = n(),
    avg_sa = mean(value_sa, na.rm = TRUE),
    .groups = "drop"
  ) %>%
  arrange(desc(avg_sa)) %>%
  head(5) %>%
  print()

# 8. Create Visualization ------------------------------------------------------
message("\n8. Creating visualization...")

# Plot national total with super-sectors
plot_data <- national_aggregate %>%
  filter(series_type %in% c("National", "SuperSector")) %>%
  select(series_type, series_id, date, value = value_sa_ema) %>%
  filter(!is.na(value))

p <- ggplot(plot_data, aes(x = date, y = value, color = series_id)) +
  geom_line(linewidth = 0.8) +
  facet_wrap(~ series_type, scales = "free_y", ncol = 1) +
  labs(
    title = "WARN National Layoffs (Seasonally Adjusted, 6-Month EMA)",
    subtitle = "CES-weighted implied national estimates",
    x = NULL,
    y = "Implied Layoffs",
    color = "Series"
  ) +
  scale_y_continuous(labels = scales::comma) +
  theme_minimal() +
  theme(
    legend.position = "bottom",
    plot.title = element_text(face = "bold", size = 14),
    plot.subtitle = element_text(size = 11),
    strip.text = element_text(face = "bold")
  )

print(p)

plot_path <- file.path(OUTPUT_DIR, "national_aggregate_plot.pdf")
ggsave(filename = plot_path, plot = p, width = 12, height = 8)
message(sprintf("  ✓ Plot saved to: %s", plot_path))

message("\n✓ National aggregation complete!")
