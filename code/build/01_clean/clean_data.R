# ==============================================================================
# WARN Data Analysis: Layoff Trends with Population Scaling
# ==============================================================================

# Load libraries ---------------------------------------------------------------
library(lubridate)
library(janitor)
library(zoo)
library(vars)
library(tidyverse)

# Helper Functions -------------------------------------------------------------

#' Clean company names for standardization (vectorized, two-pass)
#' @param name Character vector of company names
#' @return Character vector of cleaned company names
clean_company_name <- function(name) {
  # First pass: structural cleaning patterns
  first_patterns <- c(
    ",.*",                    # Everything after comma
    "- .*",                   # Everything after dash
    "\\s*\\([^\\)]+\\)",      # Parenthetical content
    " #.*",                   # Number suffixes
    " at .*", " of .*",       # Location/relationship phrases
    " and", " &",             # Conjunctions
    "/.*",                    # Slashes and after
    ";.*",
    "\\.", ",", "'", "-", ":", "&", "\\+",     # Punctuation
    "@.*", "\"",              # Special characters
    " ^[0-9]+$",              # Standalone numbers
    "\\*",                    # Asterisks
    "\\s+\\d+$",              # Trailing numbers with space
    " dba .*",                # Doing business as
    "the ",                   # Articles
    " store",                 # Retail identifier
    "  .*",                   # Multiple spaces
    " north america",         # Geographic
    "update", "\\*update\\*"  # Update markers
  )
  
  # Second pass: legal suffixes (must be at end after first cleaning)
  suffix_patterns <- c(
    " inc+$", " llc+$", " corp+$", " co+$", " company+$"
  )
  
  # Two-pass cleaning with vectorized operations
  name %>%
    tolower() %>%
    str_remove_all(paste(first_patterns, collapse = "|")) %>%
    str_squish() %>%                                           # Remove extra whitespace
    str_remove_all(paste(suffix_patterns, collapse = "|")) %>% # Remove suffixes now at end
    str_remove_all(" ")                                        # Remove all spaces
}

#' Parse date ranges from effective_date field (vectorized, optimized)
#' @param x Character vector of date strings (may contain ranges)
#' @return Tibble with start_effective_date and end_effective_date columns
parse_effective_range <- function(x) {
  # Normalize range separators to single dash
  xx <- str_replace_all(x, "(?:\\bto\\b|–|—|--)", "-")
  
  # Extract first and second dates in one pass using capture groups
  date_pattern <- "(\\d{1,2}[/-]\\d{1,2}[/-]\\d{2,4}|\\d{4}-\\d{1,2}-\\d{1,2})(?:.*?(\\d{1,2}[/-]\\d{1,2}[/-]\\d{2,4}|\\d{4}-\\d{1,2}-\\d{1,2}))?"
  matches <- str_match(xx, date_pattern)
  
  # Vectorized date parsing - try mdy first, fallback to ymd for failures
  parse_date_vec <- function(date_strings) {
    parsed <- suppressWarnings(mdy(date_strings))
    na_idx <- is.na(parsed) & !is.na(date_strings)
    if (any(na_idx)) {
      parsed[na_idx] <- suppressWarnings(ymd(date_strings[na_idx]))
    }
    parsed
  }
  
  tibble(
    start_effective_date = parse_date_vec(matches[, 2]),
    end_effective_date = parse_date_vec(matches[, 3])
  )
}

# Data Import and Initial Cleaning ---------------------------------------------

message("Loading raw WARN data...")

df_raw <- bind_rows(
  read_csv("data/raw/warn_raw.csv", show_col_types = FALSE),
  read_csv("data/raw/warn_raw_2025.csv", show_col_types = FALSE)
) %>%
  clean_names() %>%
  # Vectorized operation instead of map_chr for ~10x speedup
  mutate(company_name_clean = clean_company_name(company))

# Parse Dates ------------------------------------------------------------------

message("Parsing dates...")

# Parse effective date ranges
effective_dates <- parse_effective_range(df_raw$effective_date)

df <- df_raw %>%
  bind_cols(effective_dates) %>%
  mutate(
    # Parse WARN received date (vectorized)
    warn_received_date = suppressWarnings(mdy(warn_received_date)),
    
    # If end date is missing, set equal to start date
    end_effective_date = if_else(is.na(end_effective_date), start_effective_date, end_effective_date),
    
    # Parse number of workers as numeric
    number_of_workers = suppressWarnings(as.numeric(number_of_workers))
  )

# Data Quality Filters ---------------------------------------------------------

message("Applying data quality filters...")

df <- df %>%
  
  # Fix inverted date ranges (ensure start <= end)
  mutate(
    start_effective_date = pmin(start_effective_date, end_effective_date, na.rm = TRUE),
    end_effective_date = pmax(start_effective_date, end_effective_date, na.rm = TRUE)
  ) %>%
  
  # Apply reasonable date bounds (1990-2030)
  filter(
    year(start_effective_date) >= 1990,
    year(end_effective_date) <= 2030
  )

# Identify Duplicates and Updates ----------------------------------------------

message("Identifying temporary layoffs and updates...")

df_clean <- df %>%
  arrange(start_effective_date, company, state, city) %>%
  mutate(
    id = row_number(),
    
    layoff_minus_notice = as.numeric(start_effective_date - warn_received_date),
    is_future = layoff_minus_notice > 0,
    
    # Flag temporary layoffs (vectorized, avoid repeated tolower calls)
    closure_lower = tolower(coalesce(closure_layoff, "")),
    temp_perm_lower = tolower(coalesce(temporary_permanent, "")),
    is_temporary = str_detect(closure_lower, "temp") | str_detect(temp_perm_lower, "temp"),
    
    # Flag updated/amended/rescinded records (pre-compute lead values)
    lead_company = lead(company),
    lead_state = lead(state),
    lead_city = lead(city),
    lead_closure_lower = tolower(coalesce(lead(closure_layoff), "")),
    lead_notes_lower = tolower(coalesce(lead(notes), "")),
    lead_company_lower = tolower(coalesce(lead(company), "")),
    notes_lower = tolower(coalesce(notes, "")),
    company_lower = tolower(coalesce(company, "")),
    
    is_updated = 
      # Amendments in next row
      (company == lead_company & state == lead_state & city == lead_city & 
         str_detect(lead_closure_lower, "amendment")) |
      
      # Duplicate entries (same date and location)
      (effective_date == lead(effective_date) & company == lead_company & 
         state == lead_state & city == lead_city) |
      
      # Update markers in lead row
      str_detect(lead_notes_lower, "^\\*?update") |
      str_detect(lead_company_lower, "^\\*?update") |
      
      # Updated/rescinded markers in current row
      str_detect(notes_lower, "updated|rescind") |
      str_detect(company_lower, "updated|rescind"),
    
    # Capture the date of the update (from the next record if it's an update)
    # For records that get updated, this stores when the update was received
    updated_at = if_else(
      is_updated,
      lead(warn_received_date),
      NA_Date_
    )
  ) %>% 
  
  # Limit to announced future layoffs
  # filter(is_future) %>% 
  
  # Select final columns (drop temporary helper columns)
  select(
    id,
    company,
    company_name_clean,
    state,
    county,
    city,
    number_of_workers,
    warn_received_date,
    start_effective_date,
    end_effective_date,
    layoff_minus_notice,
    industry,
    is_temporary,
    is_updated,
    updated_at,
    is_future,
    union
  ) %>% 
  distinct(state, county, city, number_of_workers, warn_received_date, start_effective_date, .keep_all = TRUE) 

# Number of distinct companies
length(unique(df$company_name_clean))

# Clean companies data
df_companies <- df_clean %>% 
  group_by(company_name_clean) %>% 
  summarize(company = paste(unique(company), collapse = " | "),
            industry = paste(unique(industry), collapse = " | "),
            state = paste(unique(state), collapse = " | ")) %>% 
  mutate(industry = str_remove_all(industry, "NA \\|"),
         industry = str_remove_all(industry, "\\| NA"))


# Export Cleaned Data ----------------------------------------------------------
write_csv(df_clean, "data/clean/warn_clean.csv")
write_csv(df_companies, "data/clean/warn_companies.csv")
