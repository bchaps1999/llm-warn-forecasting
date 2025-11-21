# ==============================================================================
# WARN Data Analysis: Layoff Trends with Population Scaling
# ==============================================================================

# Load libraries ---------------------------------------------------------------
library(vars)
library(janitor)
library(zoo)
library(fredr)
library(dotenv)
library(tidyverse)
library(lubridate)
library(stringr)


# Data Loading & Cleaning ------------------------------------------------------
message("Loading cleaned WARN data...")

df <- read_csv("data/clean/warn_clean.csv", show_col_types = FALSE) %>%
  clean_names()

message(paste("Unique companies:", length(unique(df$company_name_clean))))

# Company-level Analysis -------------------------------------------------------
company_totals <- df %>%
  group_by(company_name_clean) %>%
  summarize(
    total_fired = sum(number_of_workers),
    industry = str_remove_all(paste(unique(industry), collapse = ", "), "NA, "),
    .groups = "drop"
  ) %>%
  mutate(industry = if_else(industry == "NA", NA_character_, industry)) %>%
  arrange(desc(total_fired))

industry_coverage <- company_totals %>%
  summarize(pct_missing_industry = mean(is.na(industry))) %>%
  pull(pct_missing_industry)

message(sprintf("Industry missing for %.1f%% of companies", industry_coverage * 100))

# Identify Balanced Panel: States Reporting Since 2010 ------------------------
message("Identifying states with data since 2010...")

cutoff_date <- as.Date("2010-01-01")

state_entry_dates <- df %>%
  group_by(state) %>%
  summarize(first_warn_date = min(warn_received_date), .groups = "drop")

balanced_states <- state_entry_dates %>%
  filter(first_warn_date <= cutoff_date) %>%
  pull(state)

message(sprintf("Balanced panel includes %d states reporting since 2010:", length(balanced_states)))
message(paste(sort(balanced_states), collapse = ", "))

# Filter data to balanced panel only
df_balanced <- df %>%
  filter(state %in% balanced_states)

# Full date sequence: include +1 day for line-sweep termination
date_seq <- seq.Date(
  max(cutoff_date, min(df_balanced$warn_received_date, na.rm = TRUE)),
  max(df_balanced$end_effective_date, na.rm = TRUE) + days(1),
  by = "day"
)


# Pending Layoffs Analysis -----------------------------------------------------
message("Calculating pending layoffs metrics for balanced panel...")

# Calculate t+1, t+2 pending layoffs and t-12 backwards-looking for each date
pending_layoffs <- tibble(date = date_seq) %>%
  rowwise() %>%
  mutate(
    # t+1: layoffs with end date within next 30 days
    pending_t1 = df_valid %>%
      filter(start <= date, end >= date, end <= date + days(30)) %>%
      pull(n_workers) %>%
      sum(),
    # t+2: layoffs with end date within next 60 days
    pending_t2 = df_valid %>%
      filter(start <= date, end >= date, end <= date + days(60)) %>%
      pull(n_workers) %>%
      sum(),
    # Total pending (for reference)
    pending_total = df_valid %>%
      filter(start <= date, end >= date) %>%
      pull(n_workers) %>%
      sum(),
    # t-12: layoffs with end date in the last 365 days (backwards looking)
    layoffs_t_12 = df_valid %>%
      filter(end >= date - days(365), end < date) %>%
      pull(n_workers) %>%
      sum()
  ) %>%
  ungroup() %>%
  # Join with the daily distributed layoffs
  left_join(daily_distributed, by = "date") %>%
  # Fill missing values with 0
  mutate(expected_layoffs_daily = replace_na(expected_layoffs_daily, 0))

message("Pending layoffs calculation complete (t+1, t+2, t-12, and daily expected series created)")

# Weekly Aggregation -----------------------------------------------------------
message("Creating weekly aggregated metrics...")

# Create weekly dataframe with layoffs from previous week and pending layoffs
weekly_data <- df_balanced %>%
  filter(year(start_effective_date) >= year(cutoff_date), 
         start_effective_date < Sys.Date()) %>%
  mutate(week = floor_date(start_effective_date, "week")) %>%
  group_by(week) %>%
  summarize(
    weekly_layoffs = sum(number_of_workers, na.rm = TRUE),
    .groups = "drop"
  ) %>%
  complete(
    week = seq.Date(
      floor_date(cutoff_date, "week"),
      floor_date(Sys.Date(), "week"),
      by = "week"
    ),
    fill = list(weekly_layoffs = 0)
  ) %>%
  # Add pending layoffs by taking the value on the last day of each week
  left_join(
    pending_layoffs %>%
      mutate(week = floor_date(date, "week")) %>%
      group_by(week) %>%
      slice_max(date, n = 1, with_ties = FALSE) %>%
      select(week, pending_t1, pending_t2, pending_total, layoffs_t_12, expected_layoffs_daily),
    by = "week"
  ) %>%
  # Also sum expected daily layoffs across the week
  left_join(
    pending_layoffs %>%
      mutate(week = floor_date(date, "week")) %>%
      group_by(week) %>%
      summarize(expected_layoffs_weekly = sum(expected_layoffs_daily, na.rm = TRUE), .groups = "drop"),
    by = "week"
  ) %>%
  mutate(
    # 4-week moving averages
    weekly_layoffs_ma4 = rollmean(weekly_layoffs, 4, fill = NA, align = "right"),
    pending_t1_ma4 = rollmean(pending_t1, 4, fill = NA, align = "right"),
    pending_t2_ma4 = rollmean(pending_t2, 4, fill = NA, align = "right"),
    pending_total_ma4 = rollmean(pending_total, 4, fill = NA, align = "right"),
    layoffs_t_12_ma4 = rollmean(layoffs_t_12, 4, fill = NA, align = "right"),
    expected_layoffs_weekly_ma4 = rollmean(expected_layoffs_weekly, 4, fill = NA, align = "right")
  ) %>%
  filter(!is.na(pending_t1))  # Remove weeks without pending data

message(sprintf("Weekly data created: %d weeks from %s to %s",
                nrow(weekly_data),
                min(weekly_data$week),
                max(weekly_data$week)))

# Display first few rows
message("\nFirst few rows of weekly data:")
print(head(weekly_data, 10))
# Monthly Aggregation ----------------------------------------------------------
message("Creating monthly aggregated metrics...")

# Create monthly dataframe
monthly_data <- df_balanced %>%
  filter(year(start_effective_date) >= year(cutoff_date), 
         start_effective_date < Sys.Date()) %>%
  mutate(month = floor_date(start_effective_date, "month")) %>%
  group_by(month) %>%
  summarize(
    monthly_layoffs = sum(number_of_workers, na.rm = TRUE),
    .groups = "drop"
  ) %>%
  complete(
    month = seq.Date(
      floor_date(cutoff_date, "month"),
      floor_date(Sys.Date(), "month"),
      by = "month"
    ),
    fill = list(monthly_layoffs = 0)
  ) %>%
  # Add pending layoffs by taking the value on the last day of each month
  left_join(
    pending_layoffs %>%
      mutate(month = floor_date(date, "month")) %>%
      group_by(month) %>%
      slice_max(date, n = 1, with_ties = FALSE) %>%
      select(month, pending_t1, pending_t2, pending_total, layoffs_t_12, expected_layoffs_daily),
    by = "month"
  ) %>%
  # Also sum expected daily layoffs across the month
  left_join(
    pending_layoffs %>%
      mutate(month = floor_date(date, "month")) %>%
      group_by(month) %>%
      summarize(expected_layoffs_monthly = sum(expected_layoffs_daily, na.rm = TRUE), .groups = "drop"),
    by = "month"
  ) %>%
  mutate(
    # 4-month moving averages
    monthly_layoffs_ma4 = rollmean(monthly_layoffs, 4, fill = NA, align = "right"),
    pending_t1_ma4 = rollmean(pending_t1, 4, fill = NA, align = "right"),
    pending_t2_ma4 = rollmean(pending_t2, 4, fill = NA, align = "right"),
    pending_total_ma4 = rollmean(pending_total, 4, fill = NA, align = "right"),
    layoffs_t_12_ma4 = rollmean(layoffs_t_12, 4, fill = NA, align = "right"),
    expected_layoffs_monthly_ma4 = rollmean(expected_layoffs_monthly, 4, fill = NA, align = "right")
  ) %>%
  filter(!is.na(pending_t1))  # Remove months without pending data

message(sprintf("Monthly data created: %d months from %s to %s",
                nrow(monthly_data),
                min(monthly_data$month),
                max(monthly_data$month)))

# Display first few rows
message("\nFirst few rows of monthly data:")
print(head(monthly_data, 10))
# Visualizations ---------------------------------------------------------------
message("Creating visualizations...")

# 1. Weekly layoffs (raw and 4-week MA)
p1 <- weekly_data %>%
  ggplot(aes(x = week)) +
  geom_line(aes(y = weekly_layoffs, color = "Weekly Layoffs"), alpha = 0.5) +
  geom_line(aes(y = weekly_layoffs_ma4, color = "4-Week MA"), linewidth = 1) +
  labs(
    title = "Weekly Layoffs (Balanced Panel)",
    subtitle = sprintf("States reporting since 2010 (n=%d)", length(balanced_states)),
    x = "Week",
    y = "Layoffs",
    color = NULL
  ) +
  scale_color_manual(values = c("Weekly Layoffs" = "gray60", "4-Week MA" = "blue")) +
  theme_minimal() +
  theme(legend.position = "top")

# 2. Weekly pending layoffs t+1 (next 30 days)
p2 <- weekly_data %>%
  ggplot(aes(x = week)) +
  geom_line(aes(y = pending_t1, color = "t+1 Pending"), alpha = 0.5) +
  geom_line(aes(y = pending_t1_ma4, color = "4-Week MA"), linewidth = 1) +
  labs(
    title = "Pending Layoffs t+1 (Next 30 Days)",
    subtitle = sprintf("States reporting since 2010 (n=%d)", length(balanced_states)),
    x = "Week",
    y = "Pending Layoffs (t+1)",
    color = NULL
  ) +
  scale_color_manual(values = c("t+1 Pending" = "gray60", "4-Week MA" = "red")) +
  theme_minimal() +
  theme(legend.position = "top")

# 3. Weekly pending layoffs t+2 (next 60 days)
p3 <- weekly_data %>%
  ggplot(aes(x = week)) +
  geom_line(aes(y = pending_t2, color = "t+2 Pending"), alpha = 0.5) +
  geom_line(aes(y = pending_t2_ma4, color = "4-Week MA"), linewidth = 1) +
  labs(
    title = "Pending Layoffs t+2 (Next 60 Days)",
    subtitle = sprintf("States reporting since 2010 (n=%d)", length(balanced_states)),
    x = "Week",
    y = "Pending Layoffs (t+2)",
    color = NULL
  ) +
  scale_color_manual(values = c("t+2 Pending" = "gray60", "4-Week MA" = "darkgreen")) +
  theme_minimal() +
  theme(legend.position = "top")

# 4. Weekly layoffs t-12 (last 365 days - backwards looking)
p4 <- weekly_data %>%
  ggplot(aes(x = week)) +
  geom_line(aes(y = layoffs_t_12, color = "t-12 Layoffs"), alpha = 0.5) +
  geom_line(aes(y = layoffs_t_12_ma4, color = "4-Week MA"), linewidth = 1) +
  labs(
    title = "Layoffs t-12 (Last 365 Days - Backwards Looking)",
    subtitle = sprintf("States reporting since 2010 (n=%d)", length(balanced_states)),
    x = "Week",
    y = "Layoffs (t-12)",
    color = NULL
  ) +
  scale_color_manual(values = c("t-12 Layoffs" = "gray60", "4-Week MA" = "purple")) +
  theme_minimal() +
  theme(legend.position = "top")

# 5. Expected layoffs (distributed daily, aggregated weekly)
p5 <- weekly_data %>%
  ggplot(aes(x = week)) +
  geom_line(aes(y = expected_layoffs_weekly, color = "Weekly Expected"), alpha = 0.5) +
  geom_line(aes(y = expected_layoffs_weekly_ma4, color = "4-Week MA"), linewidth = 1) +
  labs(
    title = "Expected Layoffs (Distributed Across Date Ranges)",
    subtitle = sprintf("States reporting since 2010 (n=%d) - Forward & Backward Looking", length(balanced_states)),
    x = "Week",
    y = "Expected Layoffs",
    color = NULL
  ) +
  scale_color_manual(values = c("Weekly Expected" = "gray60", "4-Week MA" = "orange")) +
  theme_minimal() +
  theme(legend.position = "top")

print(p1)
print(p2)
print(p3)
print(p4)
print(p5)

# VAR Model Analysis -----------------------------------------------------------
message("Fitting VAR model with balanced panel data...")

# US unemployment rate (monthly)
us_unemployment <- fredr(series_id = "UNRATE") %>%
  select(date, unemployment_rate = value)

us_unemployment %>% 
  filter(year(date) > 2005) %>% 
  ggplot(aes(x = date, y = unemployment_rate)) + 
  geom_line()

us_payemp <- fredr(series_id = "payems") %>%
  select(date, payemp = value)

# Join monthly data with unemployment data
var_data <- monthly_data %>%
  rename(date = month) %>%
  inner_join(us_unemployment, by = "date") %>%
  inner_join(us_payemp, by = "date") %>%
  arrange(date) %>%
  filter(!is.na(unemployment_rate), !is.na(pending_t1)) %>% 
  mutate(d_payemp = payemp - lag(payemp)) %>% 
  filter(year(date) != 2020) 

# Model with traditional pending measures
summary(lm(data = var_data, unemployment_rate ~ lag(unemployment_rate) + lag(pending_t1,1) + lag(pending_t2,2) + lag(layoffs_t_12)))

# Model with expected layoffs (distributed series)
summary(lm(data = var_data, unemployment_rate ~ lag(unemployment_rate) + lag(expected_layoffs_monthly, 1) + lag(expected_layoffs_monthly, 2)))

# Comparison plot of different measures
monthly_data %>%
  select(month, pending_t1, pending_t2, expected_layoffs_monthly) %>%
  pivot_longer(cols = c(pending_t1, pending_t2, expected_layoffs_monthly), 
               names_to = "measure", values_to = "value") %>%
  ggplot(aes(x = month, y = value, color = measure)) +
  geom_line(alpha = 0.7) +
  labs(
    title = "Comparison of Layoff Measures",
    subtitle = "Traditional Pending vs. Distributed Expected Layoffs",
    x = "Month",
    y = "Number of Workers",
    color = "Measure"
  ) +
  scale_color_manual(
    values = c("pending_t1" = "red", "pending_t2" = "darkgreen", "expected_layoffs_monthly" = "orange"),
    labels = c("Pending t+1 (30 days)", "Pending t+2 (60 days)", "Expected (Distributed)")
  ) +
  theme_minimal() +
  theme(legend.position = "top")
