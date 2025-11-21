# ==============================================================================
# Industry Time Series Visualization
# ==============================================================================
#
# Creates plots showing:
# 1. Raw series (NSA) - faintest
# 2. Seasonally adjusted series - medium
# 3. 6-month EMA of SA series - darkest (on top)
#
# For both announced and expected layoffs, focusing on top industries
# Y-axis trimmed to exclude 2020 outliers
#
# ==============================================================================

library(tidyverse)
library(lubridate)
library(zoo)  # For rollmean
library(TTR)  # For EMA
library(plotly)

if (!require("htmlwidgets")) install.packages("htmlwidgets")

message("Creating industry time series plots...")

# Configuration
EMA_LAG <- 6
ema_label <- sprintf("SA (%d-month EMA)", EMA_LAG)

# ==============================================================================
# Load Data
# ==============================================================================

## Use chainlink indices as the primary series for industry-level plots
## (chainlink indices created by `chainlink_industry.R`)
chainlink_file <- "data/clean/aggregated/warn_month_ind_chainlink.csv"
if (!file.exists(chainlink_file)) stop(sprintf("Missing chainlink indices: %s", chainlink_file))

chainlink_nsa <- read_csv(chainlink_file, show_col_types = FALSE) %>%
  clean_names() %>%
  # pivot so we have columns for expected and announced chainlink indices
  pivot_wider(id_cols = c(month, industry_group), names_from = variable, values_from = chainlink_index) %>%
  arrange(industry_group, month)

# Keep the same name `industry_nsa` for downstream compatibility
industry_nsa <- chainlink_nsa

# Load SA data
sa_data <- read_csv("data/clean/aggregated/warn_month_sa.csv",
                    show_col_types = FALSE) %>%
  filter(series_type == "industry")

# ==============================================================================
# Identify Top Industries
# ==============================================================================

# Top 6 industries by total volume
top_industries <- industry_nsa %>%
  group_by(industry_group) %>%
  summarize(total = sum(layoffs_announced, na.rm = TRUE), .groups = "drop") %>%
  arrange(desc(total)) %>%
  slice_head(n = 6) %>%
  pull(industry_group)

message(sprintf("Top 6 industries: %s", paste(top_industries, collapse = ", ")))

# ==============================================================================
# Prepare Data for Plotting
# ==============================================================================

# Helper: safe EMA using TTR (returns numeric vector, NA when insufficient data)
# Protect against very short or all-NA series which cause TTR::EMA to error.
calc_ema <- function(x, n = EMA_LAG) {
  # Ensure numeric vector
  x_num <- as.numeric(x)
  len <- length(x_num)
  non_na <- sum(!is.na(x_num))
  
  # TTR::EMA needs at least `n` non-NA observations; if insufficient, return NA vector
  if (len == 0 || non_na < n) {
    return(rep(NA_real_, len))
  }
  
  # Otherwise compute EMA; wrap in try to be defensive
  out <- try(as.numeric(TTR::EMA(x_num, n = n)), silent = TRUE)
  if (inherits(out, "try-error")) {
    return(rep(NA_real_, len))
  }
  return(out)
}

# Prepare announced layoffs data
announced_data <- industry_nsa %>%
  filter(industry_group %in% top_industries) %>%
  group_by(industry_group) %>%
  arrange(month) %>%
  mutate(ema_6m_raw = calc_ema(layoffs_announced, EMA_LAG)) %>%
  ungroup()

# Add SA data for announced
announced_data <- announced_data %>%
  left_join(
    sa_data %>%
      filter(variable == "layoffs_announced") %>%
      select(month, industry_group = series_id, sa_value),
    by = c("month", "industry_group")
  ) %>%
  group_by(industry_group) %>%
  arrange(month) %>%
  mutate(ema_sa_6m = calc_ema(sa_value, EMA_LAG)) %>%
  ungroup()

# ==============================================================================
# Create Interactive Plot
# ==============================================================================

# Combine data for easier plotting
announced_data_plot <- announced_data %>% mutate(variable = "announced", nsa_value = layoffs_announced)
combined_data <- announced_data_plot

# Add traces for each industry
p <- plot_ly()
trace_idx <- 1
visibility_matrix <- matrix(FALSE, nrow = length(top_industries) * 3, ncol = 1)

# Keep track of which legend names we've already shown so the legend only lists NSA/SA/EMA once
shown_names <- character(0)

for (ind in top_industries) {
  data_subset <- combined_data %>% filter(industry_group == ind)

  # Determine visibility: show only for the first industry (first three traces)
  vis <- trace_idx <= 3

  # NSA trace
  name_nsa <- 'NSA'
  showleg <- !(name_nsa %in% shown_names)
  p <- p %>% add_trace(data = data_subset, x = ~month, y = ~nsa_value, type = 'scatter', mode = 'lines',
                       name = name_nsa, legendgroup = name_nsa, line = list(color = 'gray60'), visible = vis,
                       showlegend = showleg)
  if (showleg) shown_names <- c(shown_names, name_nsa)
  visibility_matrix[trace_idx, 1] <- vis
  trace_idx <- trace_idx + 1

  # SA trace
  name_sa <- 'SA'
  showleg <- !(name_sa %in% shown_names)
  p <- p %>% add_trace(data = data_subset, x = ~month, y = ~sa_value, type = 'scatter', mode = 'lines',
                       name = name_sa, legendgroup = name_sa, line = list(color = 'steelblue'), visible = vis,
                       showlegend = showleg)
  if (showleg) shown_names <- c(shown_names, name_sa)
  visibility_matrix[trace_idx, 1] <- vis
  trace_idx <- trace_idx + 1

  # EMA trace
  name_ema <- 'EMA'
  showleg <- !(name_ema %in% shown_names)
  p <- p %>% add_trace(data = data_subset, x = ~month, y = ~ema_sa_6m, type = 'scatter', mode = 'lines',
                       name = name_ema, legendgroup = name_ema, line = list(color = 'darkblue'), visible = vis,
                       showlegend = showleg)
  if (showleg) shown_names <- c(shown_names, name_ema)
  visibility_matrix[trace_idx, 1] <- vis
  trace_idx <- trace_idx + 1
}

# Create updatemenus with buttons for each industry
buttons <- list()
button_idx <- 1
for (ind in top_industries) {
  visible <- rep(FALSE, nrow(visibility_matrix))
  start_idx <- (which(top_industries == ind) - 1) * 3 + 1
  end_idx <- start_idx + 2
  visible[start_idx:end_idx] <- TRUE
  buttons[[button_idx]] <- list(method = "restyle", args = list("visible", visible), label = ind)
  button_idx <- button_idx + 1
}

p <- p %>% layout(
  title = "Industry Announced Layoffs Time Series",
  xaxis = list(title = "Month", rangemode = "tozero"),
  yaxis = list(title = "Layoffs Announced", rangemode = "tozero"),
  updatemenus = list(
    list(
      active = 0,
      buttons = buttons,
      x = 0.1,
      y = 1.1,
      xanchor = "left",
      yanchor = "top",
      direction = "down"
    )
  ),
  showlegend = TRUE
)

# ==============================================================================
# Save Interactive Plot
# ==============================================================================

output_dir <- "output/figures/explore"
if (!dir.exists(output_dir)) dir.create(output_dir, recursive = TRUE)

htmlwidgets::saveWidget(p, file.path(output_dir, "industry_interactive.html"), selfcontained = TRUE)

message(sprintf("Saved interactive plot to: %s", file.path(output_dir, "industry_interactive.html")))

# Display plot
print(p)

message("Done!")
