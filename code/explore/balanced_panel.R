# ==============================================================================
# WARN Balanced Panel: Create Longest Consistent Multi-State Series
# ==============================================================================
#
# This script finds the longest balanced panel of N states and creates
# an aggregate national series.
#
# ==============================================================================

library(lubridate)
library(tidyverse)

# Configuration ----------------------------------------------------------------
TARGET_STATE_COUNT <- 30
GRACE_PERIOD_MONTHS <- 2  # Allow states within 2 months of current to be extended

# Load Data --------------------------------------------------------------------
state_windows <- read_csv("data/clean/aggregated/state_active_windows.csv",
                          show_col_types = FALSE)

warn_state <- read_csv("data/clean/aggregated/warn_state_indices.csv",
                       show_col_types = FALSE) %>%
  rename(layoffs_sa = implied_level) %>%
  inner_join(state_windows, by = "state")

last_complete_month <- floor_date(Sys.Date(), "month") - months(1)

# Extend states within grace period (carry forward last observation) ----------
states_to_extend <- state_windows %>%
  mutate(months_behind = as.numeric(interval(last_active, last_complete_month) / months(1))) %>%
  filter(months_behind > 0, months_behind <= GRACE_PERIOD_MONTHS)

for (i in seq_len(nrow(states_to_extend))) {
  state_name <- states_to_extend$state[i]
  orig_last <- states_to_extend$last_active[i]

  last_obs <- warn_state %>%
    filter(state == state_name, month == orig_last) %>%
    pull(layoffs_sa)

  if (length(last_obs) > 0) {
    extended_months <- seq.Date(orig_last + months(1), last_complete_month, by = "month")

    warn_state <- bind_rows(
      warn_state,
      tibble(
        month = extended_months,
        layoffs_sa = last_obs[1],
        state = state_name,
        first_active = state_windows$first_active[state_windows$state == state_name],
        last_active = orig_last
      )
    )
  }
}

# Filter to valid windows
warn_state <- warn_state %>%
  mutate(last_active_extended = if_else(
    as.numeric(interval(last_active, last_complete_month) / months(1)) <= GRACE_PERIOD_MONTHS,
    last_complete_month,
    last_active
  )) %>%
  filter(month >= first_active, month <= last_active_extended) %>%
  select(month, layoffs_sa, state)

# Find optimal balanced panel --------------------------------------------------
state_month_coverage <- warn_state %>%
  select(state, month) %>%
  distinct()

balanced_panel_options <- list()

all_start_dates <- sort(unique(warn_state$month))

for (i in seq_along(all_start_dates)) {
  start_date <- all_start_dates[i]
  months_of_history <- as.numeric(interval(start_date, last_complete_month) / months(1))

  if (months_of_history < 12) next

  n_expected <- length(seq.Date(as.Date(start_date), as.Date(last_complete_month), by = "month"))

  continuous_states <- state_month_coverage %>%
    filter(month >= start_date, month <= last_complete_month) %>%
    group_by(state) %>%
    summarize(n_months = n(), .groups = "drop") %>%
    filter(n_months == n_expected) %>%
    pull(state)

  if (length(continuous_states) >= TARGET_STATE_COUNT) {
    balanced_panel_options[[length(balanced_panel_options) + 1]] <- list(
      start_date = start_date,
      n_states = length(continuous_states),
      months_of_history = months_of_history,
      states = continuous_states
    )
  }
}

if (length(balanced_panel_options) == 0) {
  stop(sprintf("No balanced panel found with %d states", TARGET_STATE_COUNT))
}

# Select panel with most history
optimal_panel <- balanced_panel_options[[which.max(map_dbl(balanced_panel_options, "months_of_history"))]]

# Create balanced panel aggregate
warn_balanced <- warn_state %>%
  filter(
    state %in% optimal_panel$states,
    month >= optimal_panel$start_date,
    month <= last_complete_month
  ) %>%
  group_by(month) %>%
  summarize(
    layoffs_sa = sum(layoffs_sa, na.rm = TRUE),
    n_states_reporting = n(),
    .groups = "drop"
  )

# Export
write_csv(warn_balanced, "data/clean/aggregated/warn_balanced_panel.csv")
write_csv(tibble(state = sort(optimal_panel$states)),
          "data/clean/aggregated/warn_balanced_panel_states.csv")

# Visualization
p <- warn_balanced %>%
  ggplot(aes(x = month, y = layoffs_sa)) +
  geom_line(color = "steelblue", linewidth = 0.8) +
  labs(
    title = sprintf("WARN Balanced Panel: %d States", optimal_panel$n_states),
    subtitle = sprintf("%s to %s (%d months) | States: %s",
                       optimal_panel$start_date,
                       last_complete_month,
                       nrow(warn_balanced),
                       paste(sort(optimal_panel$states), collapse = ", ")),
    x = NULL,
    y = "Seasonally Adjusted Layoffs"
  ) +
  scale_y_continuous(labels = scales::comma) +
  theme_minimal() +
  theme(
    plot.title = element_text(face = "bold", size = 14),
    plot.subtitle = element_text(size = 9)
  )

print(p)

ggsave("results/warn_balanced_panel.pdf", p, width = 12, height = 6)

message(sprintf("\n✓ Balanced panel: %d states, %d months (%s to %s)",
                optimal_panel$n_states,
                nrow(warn_balanced),
                optimal_panel$start_date,
                last_complete_month))
