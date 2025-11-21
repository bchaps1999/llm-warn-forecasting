# ==============================================================================
# WARN VAR Forecasting: Pseudo Out-of-Sample Evaluation
# ==============================================================================
#
# This script evaluates whether adding industry-specific WARN factors improves
# forecasting accuracy for Unemployment Rate (UR) and Private Employment (PE).
#
# UPDATED: Now uses Multi-Factor Sector Factors directly (No State Factor).
#
# ==============================================================================

library(tidyverse)
library(lubridate)
library(vars)
library(zoo)
library(quantmod)
library(fredr)
library(dotenv)
library(broom)

# Configuration ----------------------------------------------------------------
FACTORS_FILE <- "output/dfm/warn_factors.csv"
OUTPUT_DIR <- "results/forecasts"

load_dot_env()
fred_key <- Sys.getenv("FRED_API_KEY")
if (fred_key == "") stop("FRED_API_KEY not found in .env file.")
fredr_set_key(fred_key)

# Forecasting Parameters
START_EVAL <- "2008-01-01"
END_EVAL <- "2019-12-01" # Pre-COVID
VAR_LAGS <- 2
HORIZON <- 12

# ------------------------------------------------------------------------------
# Data Preparation
# ------------------------------------------------------------------------------

message("Loading Factors...")
factors_long <- read_csv("output/dfm/warn_factors.csv", show_col_types = FALSE)

# Pivot and Process Factors
factors <- factors_long %>%
  dplyr::mutate(date = as.Date(date)) %>%
  tidyr::pivot_wider(names_from = factor_name, values_from = value) %>%
  dplyr::arrange(date) %>%
  # Calculate First Differences
  dplyr::mutate(dplyr::across(dplyr::starts_with("Sector_Factor"), ~ . - dplyr::lag(.), .names = "d_{.col}")) %>%
  dplyr::select(date, dplyr::starts_with("d_Sector_Factor")) %>%
  tidyr::drop_na() %>%
  dplyr::rename(Date = date) %>% # Rename to Date to match macro data
  dplyr::filter(Date >= as.Date("2006-01-01"))

# Identify Sector Factors
sector_factor_cols <- names(factors)[grepl("d_Sector_Factor", names(factors))]
message("Found ", length(sector_factor_cols), " Sector Factors: ", paste(sector_factor_cols, collapse = ", "))

# Load Macro Data (Unemployment Rate, Claims, Employment)
message("Downloading Macro Data...")
getSymbols("UNRATE", src = "FRED", auto.assign = TRUE) # Unemployment Rate
getSymbols("ICSA", src = "FRED", auto.assign = TRUE) # Initial Claims
getSymbols("PAYEMS", src = "FRED", auto.assign = TRUE) # Total Nonfarm Payrolls

# Process Macro Data
# Unemployment Rate (First Difference)
ur <- UNRATE
ur_d <- diff(ur)
names(ur_d) <- "d_UR"

# Initial Claims (Log Level)
claims <- ICSA
claims_ln <- log(claims)
names(claims_ln) <- "ln_Claims"
# Aggregate weekly claims to monthly average
claims_m <- apply.monthly(claims_ln, mean)
index(claims_m) <- as.Date(as.yearmon(index(claims_m)))

# Employment (First Difference of Log? Or just First Difference of Level?)
# Usually log-diff for growth rates. Let's check scale.
# PAYEMS is in thousands.
emp <- PAYEMS
emp_d <- diff(emp) # Change in thousands
names(emp_d) <- "d_Emp"

# Merge Data
macro_data <- merge(ur_d, claims_m, emp_d)
macro_df <- data.frame(Date = index(macro_data), coredata(macro_data)) %>%
  dplyr::as_tibble() %>%
  dplyr::filter(Date >= as.Date("2006-01-01")) %>%
  tidyr::drop_na()

# Combine with Factors
df_model <- inner_join(macro_df, factors, by = "Date")
message("Data prepared. Range: ", min(df_model$Date), " to ", max(df_model$Date))
message("Number of observations: ", nrow(df_model))

# ------------------------------------------------------------------------------
# Forecasting Loop
# ------------------------------------------------------------------------------

run_forecast_eval <- function(data, target_var, horizons = 12) {
  dates_eval <- seq(as.Date(START_EVAL), as.Date(END_EVAL), by = "month")
  errors_base <- matrix(NA, nrow = length(dates_eval), ncol = horizons)
  errors_enh <- matrix(NA, nrow = length(dates_eval), ncol = horizons)

  pb <- txtProgressBar(min = 0, max = length(dates_eval), style = 3)

  error_count <- 0
  success_count <- 0
  skip_count <- 0

  for (i in seq_along(dates_eval)) {
    curr_date <- dates_eval[i]

    # Training / Test Split
    train <- data %>% filter(Date < curr_date)
    test <- data %>%
      filter(Date >= curr_date) %>%
      head(horizons)

    if (nrow(test) < horizons) {
      skip_count <- skip_count + 1
      next
    }

    # Variable selection
    # Base: macro vars only (No State Factor anymore)
    vars_base <- train %>%
      dplyr::select(d_UR, ln_Claims, d_Emp) %>%
      drop_na()

    # Enhanced: macro vars + Sector Factors 1 & 2 (Factor 3 is collinear)
    vars_enh <- train %>%
      dplyr::select(d_UR, ln_Claims, d_Emp, d_Sector_Factor_1, d_Sector_Factor_2) %>%
      drop_na()

    # Estimation
    tryCatch(
      {
        if (nrow(vars_base) < VAR_LAGS + 10) stop("Insufficient data")

        # Convert to data.frame to ensure compatibility with 'vars' package
        vars_base <- as.data.frame(vars_base)
        vars_enh <- as.data.frame(vars_enh)

        # Estimate VAR models
        m_base <- VAR(vars_base, p = VAR_LAGS, type = "const")
        m_enh <- VAR(vars_enh, p = VAR_LAGS, type = "const")

        # Forecast
        # Note: predict.varest can be fragile with collinear variables.
        # We use tryCatch to handle potential failures gracefully.
        p_base_obj <- tryCatch(
          {
            predict(m_base, n.ahead = horizons)
          },
          error = function(e) {
            message("Error predicting base model: ", e$message)
            return(NULL)
          }
        )

        p_enh_obj <- tryCatch(
          {
            predict(m_enh, n.ahead = horizons)
          },
          error = function(e) {
            message("Error predicting enhanced model: ", e$message)
            return(NULL)
          }
        )

        if (is.null(p_base_obj) || is.null(p_enh_obj)) {
          next
        }

        p_base <- p_base_obj$fcst[[target_var]][, "fcst"]
        p_enh <- p_enh_obj$fcst[[target_var]][, "fcst"]

        # Check for NA in predictions
        if (any(is.na(p_enh))) {
          warning(paste("p_enh contains NA in iteration", i))
          next
        }

        actual_vals <- as.numeric(test[[target_var]])

        errors_base[i, ] <- actual_vals - p_base
        errors_enh[i, ] <- actual_vals - p_enh

        success_count <- success_count + 1
      },
      error = function(e) {
        error_count <<- error_count + 1
        if (error_count <= 5) message(sprintf("Error in iteration %d: %s", i, e$message))
      }
    )

    setTxtProgressBar(pb, i)
  }
  close(pb)

  message(sprintf("\nTotal iterations: %d", length(dates_eval)))
  message(sprintf("  Successes: %d", success_count))

  # RMSPE Calculation
  rmspe_base <- sqrt(colMeans(errors_base^2, na.rm = TRUE))
  rmspe_enh <- sqrt(colMeans(errors_enh^2, na.rm = TRUE))

  return(list(base = rmspe_base, enh = rmspe_enh, ratio = rmspe_enh / rmspe_base))
}

# Run
message("\nForecasting Unemployment Rate...")
res_ur <- run_forecast_eval(df_model, "d_UR")

message("\nForecasting Employment...")
res_emp <- run_forecast_eval(df_model, "d_Emp")

# Output
print_res <- function(r, n) {
  cat(sprintf("\n--- %s ---\n", n))
  print(tibble(
    h = 1:length(r$ratio),
    Base = r$base,
    Enh = r$enh,
    Ratio = r$ratio
  ) %>% mutate(across(where(is.numeric), \(x) round(x, 4))))
  cat(sprintf("Avg Ratio: %.4f\n", mean(r$ratio, na.rm = TRUE)))
}

print_res(res_ur, "Unemployment Rate")
print_res(res_emp, "Private Employment")

# ------------------------------------------------------------------------------
# Visualizations
# ------------------------------------------------------------------------------

if (!dir.exists("output/var")) dir.create("output/var", recursive = TRUE)

# Plot 1: Factors
p_factors <- factors %>%
  dplyr::select(Date, starts_with("d_Sector_Factor")) %>%
  pivot_longer(-Date, names_to = "Factor", values_to = "Value") %>%
  ggplot(aes(x = Date, y = Value)) +
  geom_line(color = "steelblue", linewidth = 0.6) +
  geom_hline(yintercept = 0, linetype = "dashed", color = "gray50") +
  facet_wrap(~Factor, ncol = 1, scales = "free_y") +
  labs(
    x = NULL, y = "First Difference",
    title = "WARN Sector Factors"
  ) +
  theme_minimal()

ggsave("output/var/factors_timeseries.png", p_factors, width = 10, height = 8, dpi = 300)

message("\nPlots saved to output/var/")
