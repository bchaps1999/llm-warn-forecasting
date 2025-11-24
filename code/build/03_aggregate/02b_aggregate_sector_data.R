# ==============================================================================
# WARN Data Aggregation: CES-Weighted Sector Aggregates
# ==============================================================================
#
# This script creates CES employment-weighted national sector and super-sector
# aggregates from state-level WARN data.
#
# Methodology:
# 1. Map NAICS 2-digit sectors to CES 11-sector classification
# 2. Calculate layoff rates: observed_layoffs / observed_ces_employment
# 3. Scale to national: layoff_rate * national_ces_employment
# 4. Aggregate to super-sectors: Goods, Services, Knowledge Work
#
# Inputs:
# - data/clean/aggregated/warn_state_sector_month.csv (from 02a)
# - data/clean/aggregated/state_active_windows.csv (from 02a)
# - data/clean/ces_data.csv (CES employment data)
#
# Outputs:
# - data/clean/aggregated/warn_sector_month.csv
# - data/clean/aggregated/warn_supersector_month.csv
#
# ==============================================================================

library(tidyverse)
library(lubridate)

# Configuration ----------------------------------------------------------------
OUTPUT_DIR <- "results/build/aggregate"

message("=" %>% rep(80) %>% paste(collapse = ""))
message("WARN CES-Weighted Sector Aggregation")
message("=" %>% rep(80) %>% paste(collapse = ""))

# 1. Define Sector Mapping Functions -------------------------------------------
message("\n1. Defining sector mappings...")

# Map NAICS 2-digit codes to CES sectors
get_ces_sector_from_naics <- function(naics_code) {
  code_2 <- substr(as.character(naics_code), 1, 2)

  case_when(
    code_2 %in% c("11", "21") ~ "Mining and Logging",
    code_2 == "23" ~ "Construction",
    code_2 %in% c("31", "32", "33") ~ "Manufacturing",
    code_2 %in% c("22", "42", "44", "45", "48", "49") ~ "Trade, Transportation, and Utilities",
    code_2 == "51" ~ "Information",
    code_2 %in% c("52", "53") ~ "Financial Activities",
    code_2 %in% c("54", "55", "56") ~ "Professional and Business Services",
    code_2 %in% c("61", "62") ~ "Private Education and Health Services",
    code_2 %in% c("71", "72") ~ "Leisure and Hospitality",
    code_2 == "81" ~ "Other Services",
    code_2 == "92" ~ "Government",
    TRUE ~ "Unclassified"
  )
}

# Map NAICS labels to CES sectors (for the predicted_naics_label field)
get_ces_sector_from_label <- function(naics_label) {
  case_when(
    str_detect(naics_label, "Agriculture|Mining") ~ "Mining and Logging",
    str_detect(naics_label, "Construction") ~ "Construction",
    str_detect(naics_label, "Manufacturing") ~ "Manufacturing",
    str_detect(naics_label, "Retail|Wholesale|Transportation|Warehousing|Utilities") ~
      "Trade, Transportation, and Utilities",
    str_detect(naics_label, "Information") ~ "Information",
    str_detect(naics_label, "Finance|Insurance|Real Estate|Rental") ~ "Financial Activities",
    str_detect(naics_label, "Professional|Scientific|Technical|Management|Administrative|Support|Waste") ~
      "Professional and Business Services",
    str_detect(naics_label, "Educational|Health|Social") ~ "Private Education and Health Services",
    str_detect(naics_label, "Arts|Entertainment|Recreation|Accommodation|Food") ~
      "Leisure and Hospitality",
    str_detect(naics_label, "Other Services") ~ "Other Services",
    str_detect(naics_label, "Public Administration") ~ "Government",
    TRUE ~ "Unclassified"
  )
}

# Map CES sectors to super-sectors (Binary: Goods vs Services)
get_super_sector <- function(ces_sector) {
  case_when(
    ces_sector %in% c("Mining and Logging", "Construction", "Manufacturing") ~
      "Goods-Producing",
    ces_sector %in% c(
      "Trade, Transportation, and Utilities",
      "Information", # Merged into Services
      "Financial Activities", # Merged into Services
      "Professional and Business Services", # Merged into Services
      "Private Education and Health Services",
      "Leisure and Hospitality",
      "Other Services",
      "Government"
    ) ~ "Service-Providing",
    TRUE ~ "Unclassified"
  )
}

message("  ✓ Sector mappings defined")
message("    - 11 CES sectors")
message("    - 2 super-sectors: Goods-Producing, Service-Providing")

# 2. Load Data -----------------------------------------------------------------
message("\n2. Loading data...")

# Load state-sector-month aggregates
warn_state_sector <- read_csv(
  file.path(OUTPUT_DIR, "warn_state_sector_month.csv"),
  show_col_types = FALSE
)

# Load state active windows
state_windows <- read_csv(
  file.path(OUTPUT_DIR, "state_active_windows.csv"),
  show_col_types = FALSE
)

# Load CES employment data
ces_df <- read_csv("data/clean/ces_data.csv", show_col_types = FALSE) %>%
  mutate(
    month = as.Date(date),
    # Convert thousands to raw count
    employment = employment_thousands * 1000
  ) %>%
  select(month, state_abbr = state, sector, employment)

message(sprintf(
  "  Loaded %s state-sector-month observations",
  format(nrow(warn_state_sector), big.mark = ",")
))
message(sprintf(
  "  Loaded CES data: %s observations",
  format(nrow(ces_df), big.mark = ",")
))

# 3. Prepare State-Sector Data with CES Mapping -------------------------------
message("\n3. Mapping NAICS sectors to CES sectors...")

# Create state crosswalk
state_crosswalk <- tibble(
  state_full = state.name,
  state_abbr = state.abb
) %>%
  add_row(state_full = "District of Columbia", state_abbr = "DC")

# Map WARN sectors to CES sectors
warn_with_ces_sector <- warn_state_sector %>%
  mutate(ces_sector = get_ces_sector_from_label(sector)) %>%
  # Add state abbreviations
  left_join(state_crosswalk, by = c("state" = "state_full")) %>%
  filter(!is.na(state_abbr)) %>%
  # Add active window info
  left_join(state_windows, by = "state") %>%
  # Filter to active windows
  filter(month >= first_active, month <= last_active)

message(sprintf(
  "  Mapped to %s state-CES sector-month observations",
  format(nrow(warn_with_ces_sector), big.mark = ",")
))

# 4. Handle CES Data Extension -------------------------------------------------
message("\n4. Checking CES data coverage...")

ces_last_month <- max(ces_df$month)
warn_last_month <- max(warn_with_ces_sector$month)

if (warn_last_month > ces_last_month) {
  message(sprintf(
    "  CES data ends %s, WARN data ends %s",
    ces_last_month, warn_last_month
  ))
  message("  Extending CES employment forward (carry last observation)")

  months_to_fill <- seq(ces_last_month + months(1), warn_last_month, by = "month")
  ces_last <- ces_df %>% filter(month == ces_last_month)

  ces_extended <- map_dfr(months_to_fill, function(m) {
    ces_last %>% mutate(month = m)
  })

  ces_df <- bind_rows(ces_df, ces_extended) %>%
    arrange(month, state_abbr, sector)

  message(sprintf("  ✓ Extended CES data through %s", warn_last_month))
} else {
  message("  ✓ CES data covers full WARN period")
}

# 5. Calculate CES-Weighted Sector Aggregates ----------------------------------
message("\n5. Calculating CES-weighted sector aggregates...")

# Join WARN data with CES employment
warn_ces_joined <- warn_with_ces_sector %>%
  left_join(ces_df, by = c("month", "state_abbr", "ces_sector" = "sector"))

# Calculate national CES employment by sector-month
national_ces_employment <- ces_df %>%
  group_by(month, sector) %>%
  summarize(national_employment = sum(employment, na.rm = TRUE), .groups = "drop")

# Aggregate to sector-month with CES weighting
warn_sector_month <- warn_ces_joined %>%
  group_by(month, ces_sector) %>%
  summarize(
    observed_layoffs = sum(layoffs_announced, na.rm = TRUE),
    observed_employment = sum(employment, na.rm = TRUE),
    notice_count = sum(notice_count, na.rm = TRUE),
    n_states_reporting = n_distinct(state_abbr),
    .groups = "drop"
  ) %>%
  # Join national employment
  left_join(national_ces_employment,
    by = c("month", "ces_sector" = "sector")
  ) %>%
  mutate(
    # Calculate layoff rate per 1,000 employees
    layoff_rate_per_1k = if_else(
      observed_employment > 0,
      (observed_layoffs / observed_employment) * 1000,
      0
    ),
    # Calculate implied national layoffs
    implied_national_layoffs = if_else(
      observed_employment > 0,
      (observed_layoffs / observed_employment) * national_employment,
      observed_layoffs
    )
  ) %>%
  rename(sector = ces_sector) %>%
  arrange(month, sector)

message(sprintf(
  "  Created %s sector-month observations",
  format(nrow(warn_sector_month), big.mark = ",")
))

# Show summary
message("\n  Sector summary:")
warn_sector_month %>%
  group_by(sector) %>%
  summarize(
    avg_implied_layoffs = mean(implied_national_layoffs),
    total_observed = sum(observed_layoffs),
    avg_rate_per_1k = mean(layoff_rate_per_1k),
    n_months = n(),
    .groups = "drop"
  ) %>%
  arrange(desc(avg_implied_layoffs)) %>%
  print()

# 6. Calculate Super-Sector Aggregates -----------------------------------------
message("\n6. Calculating super-sector aggregates...")

warn_supersector_month <- warn_sector_month %>%
  mutate(super_sector = get_super_sector(sector)) %>%
  group_by(month, super_sector) %>%
  summarize(
    observed_layoffs = sum(observed_layoffs, na.rm = TRUE),
    observed_employment = sum(observed_employment, na.rm = TRUE),
    national_employment = sum(national_employment, na.rm = TRUE),
    notice_count = sum(notice_count, na.rm = TRUE),
    n_states_reporting = max(n_states_reporting), # Max across sectors
    .groups = "drop"
  ) %>%
  mutate(
    layoff_rate_per_1k = if_else(
      observed_employment > 0,
      (observed_layoffs / observed_employment) * 1000,
      0
    ),
    implied_national_layoffs = if_else(
      observed_employment > 0,
      (observed_layoffs / observed_employment) * national_employment,
      observed_layoffs
    )
  ) %>%
  arrange(month, super_sector)

message(sprintf(
  "  Created %s super-sector-month observations",
  format(nrow(warn_supersector_month), big.mark = ",")
))

# Show summary
message("\n  Super-sector summary:")
warn_supersector_month %>%
  group_by(super_sector) %>%
  summarize(
    avg_implied_layoffs = mean(implied_national_layoffs),
    total_observed = sum(observed_layoffs),
    avg_rate_per_1k = mean(layoff_rate_per_1k),
    n_months = n(),
    .groups = "drop"
  ) %>%
  arrange(desc(avg_implied_layoffs)) %>%
  print()

# 7. Export Data ---------------------------------------------------------------
message("\n7. Exporting data...")

if (!dir.exists(OUTPUT_DIR)) {
  dir.create(OUTPUT_DIR, recursive = TRUE)
}

# Export sector-month aggregates
sector_month_path <- file.path(OUTPUT_DIR, "warn_sector_month.csv")
write_csv(warn_sector_month, sector_month_path)
message(sprintf("  ✓ %s", sector_month_path))

# Export super-sector-month aggregates
supersector_month_path <- file.path(OUTPUT_DIR, "warn_supersector_month.csv")
write_csv(warn_supersector_month, supersector_month_path)
message(sprintf("  ✓ %s", supersector_month_path))

# 8. Summary -------------------------------------------------------------------
message("\n" %>% paste(rep("=", 80), collapse = ""))
message("SUMMARY")
message("=" %>% rep(80) %>% paste(collapse = ""))
message(sprintf(
  "Sector-month observations: %s",
  format(nrow(warn_sector_month), big.mark = ",")
))
message(sprintf(
  "Super-sector-month observations: %s",
  format(nrow(warn_supersector_month), big.mark = ",")
))
message(sprintf(
  "Date range: %s to %s",
  min(warn_sector_month$month),
  max(warn_sector_month$month)
))
message("\n✓ CES-weighted sector aggregation complete!")
