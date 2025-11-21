# ==============================================================================
# WARN Data Aggregation: State-Level Raw Aggregates
# ==============================================================================
#
# This script creates raw state-level aggregates from WARN notices, applying
# proper filtering for active reporting windows and updated notices.
#
# Methodology:
# 1. State Active Windows: Exclude first month and last month of reporting
#    - first_active = first notice month + 1
#    - last_active = last notice month - 1
# 2. Updated Notices: Exclude notices updated within the same month
#    - Keep notices if is_updated == TRUE but updated in a later month
# 3. Aggregate by state-sector-month and state-month
#
# Inputs:
# - data/clean/warn_clean.csv (for is_updated, updated_at fields)
# - data/clean/warn_clean_ind_enhanced.csv (for predicted_naics_label)
#
# Outputs:
# - data/clean/aggregated/state_active_windows.csv
# - data/clean/aggregated/warn_state_month.csv
# - data/clean/aggregated/warn_state_sector_month.csv
# - data/clean/aggregated/warn_state_supersector_month.csv
#
# ==============================================================================

library(tidyverse)
library(lubridate)

# Configuration ----------------------------------------------------------------
OUTPUT_DIR <- "data/clean/aggregated"

message("=" %>% rep(80) %>% paste(collapse = ""))
message("WARN State-Level Aggregation")
message("=" %>% rep(80) %>% paste(collapse = ""))

# 1. Load Data -----------------------------------------------------------------
message("\n1. Loading data...")

# Load base WARN data with update flags
warn_base <- read_csv("data/clean/warn_clean.csv", show_col_types = FALSE) %>%
  select(id, state, number_of_workers, warn_received_date,
         is_updated, updated_at)

# Load enhanced data with industry predictions
warn_enhanced <- read_csv("data/clean/warn_clean_ind_enhanced.csv",
                          show_col_types = FALSE) %>%
  select(id, predicted_naics_label)

# Join together
warn_df <- warn_base %>%
  left_join(warn_enhanced, by = "id") %>%
  filter(!is.na(warn_received_date)) %>%
  mutate(
    month = floor_date(warn_received_date, "month"),
    sector = coalesce(predicted_naics_label, "Unknown")
  )

message(sprintf("  Loaded %s WARN notices", format(nrow(warn_df), big.mark = ",")))
message(sprintf("  Date range: %s to %s",
                min(warn_df$warn_received_date),
                max(warn_df$warn_received_date)))

# 2. Calculate State Active Windows --------------------------------------------
message("\n2. Calculating state active windows...")

# Find first and last notice month per state
state_bounds <- warn_df %>%
  group_by(state) %>%
  summarize(
    first_notice_month = min(month),
    last_notice_month = max(month),
    n_total_notices = n(),
    .groups = "drop"
  ) %>%
  mutate(
    # Active window excludes first and last month
    first_active = first_notice_month %m+% months(1),
    last_active = last_notice_month %m-% months(1)
  ) %>%
  # Only keep states with at least 3 months (first, middle, last)
  filter(first_active <= last_active)

message(sprintf("  %d states with valid active windows", nrow(state_bounds)))
message(sprintf("  Average active window: %.1f months",
                mean(interval(state_bounds$first_active,
                             state_bounds$last_active) / months(1))))

# Show states with longest and shortest windows
message("\n  States with longest windows:")
state_bounds %>%
  mutate(n_months = interval(first_active, last_active) / months(1)) %>%
  arrange(desc(n_months)) %>%
  head(5) %>%
  select(state, first_active, last_active, n_months) %>%
  print()

# 3. Filter to Active Windows and Exclude Same-Month Updates ------------------
message("\n3. Filtering to active windows and excluding same-month updates...")

# Join active windows
warn_filtered <- warn_df %>%
  inner_join(state_bounds %>% select(state, first_active, last_active),
             by = "state") %>%
  # Filter to active window
  filter(month >= first_active, month <= last_active) %>%
  # Exclude notices updated within the same month
  filter(
    !(is_updated == TRUE &
      !is.na(updated_at) &
      floor_date(updated_at, "month") == month)
  )

message(sprintf("  Kept %s notices (%.1f%% of total)",
                format(nrow(warn_filtered), big.mark = ","),
                100 * nrow(warn_filtered) / nrow(warn_df)))

# 4. Aggregate by State-Sector-Month -------------------------------------------
message("\n4. Aggregating by state-sector-month...")

# First aggregate the data we have
warn_state_sector_month_raw <- warn_filtered %>%
  group_by(state, sector, month) %>%
  summarize(
    layoffs_announced = sum(number_of_workers, na.rm = TRUE),
    notice_count = n(),
    .groups = "drop"
  )

# Get all unique sectors
all_sectors <- unique(warn_filtered$sector)

# Create complete panel (fill in missing state-sector-months with zeros)
message("  Creating complete panel (filling missing months with zeros)...")

complete_panel_grid_sector <- state_bounds %>%
  select(state, first_active, last_active) %>%
  crossing(sector = all_sectors) %>%
  rowwise() %>%
  mutate(month = list(seq.Date(first_active, last_active, by = "month"))) %>%
  unnest(month) %>%
  select(state, sector, month)

# Join with actual data and fill NAs with zeros
warn_state_sector_month <- complete_panel_grid_sector %>%
  left_join(warn_state_sector_month_raw, by = c("state", "sector", "month")) %>%
  mutate(
    layoffs_announced = replace_na(layoffs_announced, 0),
    notice_count = replace_na(notice_count, 0)
  ) %>%
  arrange(state, sector, month)

message(sprintf("  Created %s state-sector-month observations",
                format(nrow(warn_state_sector_month), big.mark = ",")))

# Show summary by sector
message("\n  Layoffs by sector:")
warn_state_sector_month %>%
  group_by(sector) %>%
  summarize(
    total_layoffs = sum(layoffs_announced),
    total_notices = sum(notice_count),
    n_state_months = n(),
    .groups = "drop"
  ) %>%
  arrange(desc(total_layoffs)) %>%
  head(10) %>%
  print()

# 5. Aggregate by State-Super-Sector-Month ------------------------------------
message("\n5. Aggregating by state-super-sector-month...")

# Define super-sector mapping function
get_super_sector <- function(naics_label) {
  # Map to CES sector first
  ces_sector <- case_when(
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

  # Map CES sector to super-sector
  case_when(
    ces_sector %in% c("Mining and Logging", "Construction", "Manufacturing") ~
      "Goods-Producing",
    ces_sector %in% c("Trade, Transportation, and Utilities",
                     "Leisure and Hospitality", "Other Services", "Government") ~
      "Service-Providing",
    ces_sector %in% c("Information", "Financial Activities",
                     "Professional and Business Services",
                     "Private Education and Health Services") ~
      "Knowledge Work",
    TRUE ~ "Unclassified"
  )
}

# Add super-sector to filtered data
warn_filtered <- warn_filtered %>%
  mutate(super_sector = get_super_sector(sector))

# Aggregate by state-super-sector-month
warn_state_supersector_month_raw <- warn_filtered %>%
  group_by(state, super_sector, month) %>%
  summarize(
    layoffs_announced = sum(number_of_workers, na.rm = TRUE),
    notice_count = n(),
    .groups = "drop"
  )

# Get all unique super-sectors
all_supersectors <- unique(warn_filtered$super_sector)

# Create complete panel
message("  Creating complete panel (filling missing months with zeros)...")

complete_panel_grid_supersector <- state_bounds %>%
  select(state, first_active, last_active) %>%
  crossing(super_sector = all_supersectors) %>%
  rowwise() %>%
  mutate(month = list(seq.Date(first_active, last_active, by = "month"))) %>%
  unnest(month) %>%
  select(state, super_sector, month)

# Join with actual data and fill NAs with zeros
warn_state_supersector_month <- complete_panel_grid_supersector %>%
  left_join(warn_state_supersector_month_raw, by = c("state", "super_sector", "month")) %>%
  mutate(
    layoffs_announced = replace_na(layoffs_announced, 0),
    notice_count = replace_na(notice_count, 0)
  ) %>%
  arrange(state, super_sector, month)

message(sprintf("  Created %s state-super-sector-month observations",
                format(nrow(warn_state_supersector_month), big.mark = ",")))

# Show summary by super-sector
message("\n  Layoffs by super-sector:")
warn_state_supersector_month %>%
  group_by(super_sector) %>%
  summarize(
    total_layoffs = sum(layoffs_announced),
    total_notices = sum(notice_count),
    n_state_months = n(),
    .groups = "drop"
  ) %>%
  arrange(desc(total_layoffs)) %>%
  print()

# 6. Aggregate by State-Month --------------------------------------------------
message("\n6. Aggregating by state-month...")

# First aggregate the data we have
warn_state_month_raw <- warn_filtered %>%
  group_by(state, month) %>%
  summarize(
    layoffs_announced = sum(number_of_workers, na.rm = TRUE),
    notice_count = n(),
    .groups = "drop"
  )

# Create complete panel (fill in missing months with zeros)
message("  Creating complete panel (filling missing months with zeros)...")

# Create grid of all state-month combinations within active windows
complete_panel_grid <- state_bounds %>%
  select(state, first_active, last_active) %>%
  rowwise() %>%
  mutate(month = list(seq.Date(first_active, last_active, by = "month"))) %>%
  unnest(month) %>%
  select(state, month)

# Join with actual data and fill NAs with zeros
warn_state_month <- complete_panel_grid %>%
  left_join(warn_state_month_raw, by = c("state", "month")) %>%
  mutate(
    layoffs_announced = replace_na(layoffs_announced, 0),
    notice_count = replace_na(notice_count, 0)
  ) %>%
  arrange(state, month)

message(sprintf("  Created %s state-month observations",
                format(nrow(warn_state_month), big.mark = ",")))

# Show summary by state
message("\n  Top states by total layoffs:")
warn_state_month %>%
  group_by(state) %>%
  summarize(
    total_layoffs = sum(layoffs_announced),
    total_notices = sum(notice_count),
    n_months = n(),
    avg_monthly_layoffs = mean(layoffs_announced),
    .groups = "drop"
  ) %>%
  arrange(desc(total_layoffs)) %>%
  head(10) %>%
  print()

# 6. Export Data ---------------------------------------------------------------
message("\n6. Exporting data...")

if (!dir.exists(OUTPUT_DIR)) {
  dir.create(OUTPUT_DIR, recursive = TRUE)
}

# Export state active windows
state_windows_path <- file.path(OUTPUT_DIR, "state_active_windows.csv")
state_bounds %>%
  select(state, first_active, last_active) %>%
  write_csv(state_windows_path)
message(sprintf("  ✓ %s", state_windows_path))

# Export state-month aggregates
state_month_path <- file.path(OUTPUT_DIR, "warn_state_month.csv")
write_csv(warn_state_month, state_month_path)
message(sprintf("  ✓ %s", state_month_path))

# Export state-sector-month aggregates
state_sector_month_path <- file.path(OUTPUT_DIR, "warn_state_sector_month.csv")
write_csv(warn_state_sector_month, state_sector_month_path)
message(sprintf("  ✓ %s", state_sector_month_path))

# Export state-super-sector-month aggregates
state_supersector_month_path <- file.path(OUTPUT_DIR, "warn_state_supersector_month.csv")
write_csv(warn_state_supersector_month, state_supersector_month_path)
message(sprintf("  ✓ %s", state_supersector_month_path))

# 7. Summary -------------------------------------------------------------------
message("\n" %>% paste(rep("=", 80), collapse = ""))
message("SUMMARY")
message("=" %>% rep(80) %>% paste(collapse = ""))
message(sprintf("States with active windows: %d", nrow(state_bounds)))
message(sprintf("State-month observations: %s",
                format(nrow(warn_state_month), big.mark = ",")))
message(sprintf("State-sector-month observations: %s",
                format(nrow(warn_state_sector_month), big.mark = ",")))
message(sprintf("State-super-sector-month observations: %s",
                format(nrow(warn_state_supersector_month), big.mark = ",")))
message(sprintf("Total layoffs announced: %s",
                format(sum(warn_state_month$layoffs_announced), big.mark = ",")))
message(sprintf("Total notices: %s",
                format(sum(warn_state_month$notice_count), big.mark = ",")))
message("\n✓ State-level aggregation complete!")
