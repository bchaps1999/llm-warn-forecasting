# ==============================================================================
# CES Data Fetcher (State x Sector x Month)
# ==============================================================================
# Fetches monthly employment data by state and sector from BLS
# ==============================================================================

library(tidyverse)
library(blsAPI)
library(jsonlite)

# Configuration ----------------------------------------------------------------
BLS_KEY <- "988f9387bfda4afabf2b4f4790546af3"
START_YEAR <- 2000
END_YEAR   <- 2025

# State FIPS codes (standard postal abbreviations to FIPS)
state_fips <- tibble(
  abbr = c("AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
           "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
           "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
           "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
           "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY"),
  fips = c("01", "02", "04", "05", "06", "08", "09", "10", "12", "13",
           "15", "16", "17", "18", "19", "20", "21", "22", "23", "24",
           "25", "26", "27", "28", "29", "30", "31", "32", "33", "34",
           "35", "36", "37", "38", "39", "40", "41", "42", "44", "45",
           "46", "47", "48", "49", "50", "51", "53", "54", "55", "56")
)

# All NAICS supersectors (CES industry codes)
sectors <- tibble(
  industry_code = c(
    "10000000",
    "20000000",
    "30000000",
    "40000000",
    "50000000",
    "55000000",
    "60000000",
    "65000000",
    "70000000",
    "80000000",
    "90000000"
  ),
  sector_name = c(
    "Mining and Logging",
    "Construction",
    "Manufacturing",
    "Trade, Transportation, and Utilities",
    "Information",
    "Financial Activities",
    "Professional and Business Services",
    "Private Education and Health Services",
    "Leisure and Hospitality",
    "Other Services",
    "Government"
  ),
  naics_codes = c(
    "21, 1133",
    "23",
    "31-33",
    "22, 42, 44-45, 48-49",
    "51",
    "52, 53",
    "54, 55, 56",
    "61, 62",
    "71, 72",
    "81",
    "92"
  )
)

# Generate Series IDs ----------------------------------------------------------
message("Generating series IDs...")
all_series <- tibble()

for (i in seq_len(nrow(state_fips))) {
  for (j in seq_len(nrow(sectors))) {
    # BLS Series ID format:
    # SMU + State(2) + Area(00000) + Industry(8) + DataType(01)
    series_id <- paste0(
      "SMU", state_fips$fips[i], "00000", sectors$industry_code[j], "01"
    )

    all_series <- bind_rows(all_series, tibble(
      series_id = series_id,
      state = state_fips$abbr[i],
      sector = sectors$sector_name[j],
      industry_code = sectors$industry_code[j],
      naics_codes = sectors$naics_codes[j]
    ))
  }
}

message(sprintf("Generated %d series IDs", nrow(all_series)))

# Fetch Data from BLS API ------------------------------------------------------
# BLS API limits: max 50 series per request, max 20 years per request
# Split into year chunks and series batches

# Create year chunks (10 years each to be safe)
year_chunks <- list()
start <- START_YEAR
while (start <= END_YEAR) {
  end <- min(start + 9, END_YEAR)
  year_chunks[[length(year_chunks) + 1]] <- c(start, end)
  start <- end + 1
}

message(sprintf("Fetching data in %d year chunks...", length(year_chunks)))

all_data <- tibble()

for (year_idx in seq_along(year_chunks)) {
  chunk_start <- year_chunks[[year_idx]][1]
  chunk_end <- year_chunks[[year_idx]][2]

  message(sprintf("\nYear chunk %d/%d: %d-%d",
                  year_idx, length(year_chunks), chunk_start, chunk_end))

  # Batch series (max 50 per request)
  series_ids <- all_series$series_id
  batches <- split(series_ids, ceiling(seq_along(series_ids) / 50))

  for (i in seq_along(batches)) {
    batch_ids <- batches[[i]]

    # Prepare API payload
    payload <- list(
      "seriesid" = batch_ids,
      "startyear" = as.character(chunk_start),
      "endyear" = as.character(chunk_end),
      "registrationkey" = BLS_KEY
    )

    # Call BLS API
    response <- blsAPI(payload, 2)  # 2 = return JSON string
    json_data <- fromJSON(response)

    # Extract data from response
    has_results <- "Results" %in% names(json_data)
    has_series <- has_results && "series" %in% names(json_data$Results)

    if (has_series) {
      series_list <- json_data$Results$series

      # Process each series in the batch
      for (idx in seq_len(nrow(series_list))) {
        series_row <- series_list[idx, ]
        series_data <- series_row$data[[1]]

        if (!is.null(series_data) && nrow(series_data) > 0) {
          batch_data <- tibble(
            series_id = series_row$seriesID,
            year = as.numeric(series_data$year),
            period = series_data$period,
            value = as.numeric(series_data$value)
          )

          all_data <- bind_rows(all_data, batch_data)
        }
      }

      msg <- sprintf(
        "  Batch %d/%d complete: %d records total",
        i, length(batches), nrow(all_data)
      )
      message(msg)
    } else {
      message(sprintf("  Batch %d/%d failed or empty", i, length(batches)))
    }

    # Polite pause between requests
    Sys.sleep(0.1)
  }
}

# Process and Clean Data -------------------------------------------------------
if (nrow(all_data) > 0) {
  message("Processing data...")

  # Join with metadata
  final_data <- all_data %>%
    left_join(all_series, by = "series_id")

  # Convert BLS period format (M01-M12) to date
  final_data <- final_data %>%
    mutate(
      month_num = as.numeric(str_sub(period, 2, 3)),
      date = as.Date(paste(year, month_num, "01", sep = "-"))
    )

  # Select and arrange columns
  final_data <- final_data %>%
    select(date, state, sector, industry_code, naics_codes, value) %>%
    rename(employment_thousands = value) %>%
    arrange(state, sector, date)

  # Create output directory if needed
  dir.create("data/clean", recursive = TRUE, showWarnings = FALSE)

  # Save CES data
  output_file <- "data/clean/ces_data.csv"
  write_csv(final_data, output_file)

  message(sprintf(
    "\nSuccess! Saved %d records to %s",
    nrow(final_data), output_file
  ))
  message("\nPreview:")
  print(head(final_data, 20))

  message("\nSummary:")
  message(sprintf("  States: %d", n_distinct(final_data$state)))
  message(sprintf("  Sectors: %d", n_distinct(final_data$sector)))
  message(sprintf(
    "  Date range: %s to %s",
    min(final_data$date), max(final_data$date)
  ))

} else {
  message("ERROR: No data retrieved. Check your API key and series IDs.")
}
