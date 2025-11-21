# ==============================================================================
# Visualize WARN State Factor (K&L Figure 4 Replication)
# ==============================================================================
#
# This script creates visualizations of the state-level WARN factor,
# replicating Figure 4 from Krolikowski & Lunsford (2023).
#
# ==============================================================================

library(tidyverse)
library(lubridate)
library(scales)

# Load Data --------------------------------------------------------------------
message("Loading WARN state factor...")

factor_data <- read_csv("data/clean/dfm/warn_state_factor.csv",
  show_col_types = FALSE
)

message(sprintf(
  "  Loaded %d observations from %s to %s",
  nrow(factor_data),
  min(factor_data$date),
  max(factor_data$date)
))

# Load recession shading (optional)
# You can create this from FRED's USREC series if desired
# For now, we'll manually add major recessions
recessions <- tribble(
  ~start, ~end, ~name,
  "2001-03-01", "2001-11-01", "2001 Recession",
  "2007-12-01", "2009-06-01", "Great Recession",
  "2020-02-01", "2020-04-01", "COVID-19"
) %>%
  mutate(
    start = as.Date(start),
    end = as.Date(end)
  )

# Compute confidence intervals from MSE ----------------------------------------
factor_data <- factor_data %>%
  mutate(
    se = sqrt(mse),
    ci68_lower = warn_factor - 0.99446 * se,
    ci68_upper = warn_factor + 0.99446 * se,
    ci95_lower = warn_factor - 1.96 * se,
    ci95_upper = warn_factor + 1.96 * se
  )

# Create output directory
OUTPUT_DIR <- "output/figures/dfm"
if (!dir.exists(OUTPUT_DIR)) {
  dir.create(OUTPUT_DIR, recursive = TRUE)
}

# Plot 1: WARN Factor with Confidence Intervals -------------------------------
message("\nCreating WARN Factor plot...")

p1 <- ggplot() +
  # Recession shading
  geom_rect(
    data = recessions,
    aes(xmin = start, xmax = end, ymin = -Inf, ymax = Inf),
    fill = "gray80", alpha = 0.3
  ) +
  # 95% confidence interval
  geom_ribbon(
    data = factor_data,
    aes(x = date, ymin = ci95_lower, ymax = ci95_upper),
    fill = "gray60", alpha = 0.4
  ) +
  # Zero line
  geom_hline(yintercept = 0, color = "black", linewidth = 0.5) +
  # WARN factor
  geom_line(
    data = factor_data,
    aes(x = date, y = warn_factor),
    color = "black", linewidth = 1
  ) +
  scale_x_date(
    date_breaks = "2 years",
    date_labels = "%Y",
    expand = c(0.01, 0)
  ) +
  scale_y_continuous(
    breaks = seq(-4, 6, by = 2),
    limits = c(-3.5, 6.5)
  ) +
  labs(
    title = "WARN Factor and 95 Percent Confidence Interval",
    x = NULL,
    y = "Standard Deviations",
    caption = "Note: Shaded regions indicate NBER recessions. The WARN factor is estimated from 31 states using a dynamic factor model."
  ) +
  theme_minimal(base_size = 12) +
  theme(
    plot.title = element_text(face = "bold", size = 14),
    plot.caption = element_text(hjust = 0, size = 9, color = "gray30"),
    panel.grid.minor = element_blank(),
    axis.title.y = element_text(margin = margin(r = 10))
  )

print(p1)

# Plot 2: WARN_hat (Implied Layoffs) ------------------------------------------
message("\nCreating WARN_hat plot...")

p2 <- ggplot() +
  # Recession shading
  geom_rect(
    data = recessions,
    aes(xmin = start, xmax = end, ymin = -Inf, ymax = Inf),
    fill = "gray80", alpha = 0.3
  ) +
  # Zero line
  geom_hline(yintercept = 0, color = "black", linewidth = 0.5) +
  # WARN_hat
  geom_line(
    data = factor_data,
    aes(x = date, y = warn_hat / 1000),
    color = "black", linewidth = 1
  ) +
  scale_x_date(
    date_breaks = "2 years",
    date_labels = "%Y",
    expand = c(0.01, 0)
  ) +
  scale_y_continuous(
    labels = comma,
    breaks = seq(0, 140, by = 20),
    limits = c(0, 140)
  ) +
  labs(
    title = "Number of WARN Layoffs Implied by the WARN Factor",
    subtitle = expression(paste("(", hat(WARN)[t], ")")),
    x = NULL,
    y = "Number of Workers (Thousands, SA)",
    caption = "Note: WARN_hat is the factor converted back to layoff levels using the DFM parameters."
  ) +
  theme_minimal(base_size = 12) +
  theme(
    plot.title = element_text(face = "bold", size = 14),
    plot.subtitle = element_text(size = 12),
    plot.caption = element_text(hjust = 0, size = 9, color = "gray30"),
    panel.grid.minor = element_blank(),
    axis.title.y = element_text(margin = margin(r = 10))
  )

# Plot 3: Combined Figure (K&L Figure 4 Style) --------------------------------
message("\nCreating combined figure...")

library(patchwork)

p_combined <- p1 / p2

print(p_combined)

ggsave(file.path(OUTPUT_DIR, "warn_state_factor_combined.png"), p_combined, width = 10, height = 8, dpi = 300)
message(sprintf("  ✓ Saved to: %s/warn_state_factor_combined.png", OUTPUT_DIR))

# Plot 4: Factor vs WARN_hat Scatter ------------------------------------------
message("\nCreating factor vs WARN_hat scatter...")

p4 <- ggplot(factor_data, aes(x = warn_factor, y = warn_hat / 1000)) +
  geom_point(alpha = 0.5, size = 2) +
  geom_smooth(method = "lm", color = "darkblue", se = FALSE) +
  labs(
    title = "WARN Factor vs Implied Layoffs",
    x = "WARN Factor (Standard Deviations)",
    y = "WARN_hat (Thousands)"
  ) +
  theme_minimal() +
  theme(plot.title = element_text(face = "bold"))

print(p4)

ggsave(file.path(OUTPUT_DIR, "warn_factor_scatter.pdf"), p4, width = 8, height = 6)
message(sprintf("  ✓ Saved to: %s/warn_factor_scatter.pdf", OUTPUT_DIR))

# Summary Statistics -----------------------------------------------------------
message("\n" %>% paste(rep("=", 80), collapse = ""))
message("SUMMARY STATISTICS")
message("=" %>% rep(80) %>% paste(collapse = ""))

message("\nWARN Factor:")
message(sprintf("  Mean: %.3f", mean(factor_data$warn_factor)))
message(sprintf("  SD: %.3f", sd(factor_data$warn_factor)))
message(sprintf(
  "  Min: %.3f (%s)",
  min(factor_data$warn_factor),
  factor_data$date[which.min(factor_data$warn_factor)]
))
message(sprintf(
  "  Max: %.3f (%s)",
  max(factor_data$warn_factor),
  factor_data$date[which.max(factor_data$warn_factor)]
))

message("\nWARN_hat (Thousands):")
message(sprintf("  Mean: %.1f", mean(factor_data$warn_hat) / 1000))
message(sprintf("  SD: %.1f", sd(factor_data$warn_hat) / 1000))
message(sprintf(
  "  Min: %.1f (%s)",
  min(factor_data$warn_hat) / 1000,
  factor_data$date[which.min(factor_data$warn_hat)]
))
message(sprintf(
  "  Max: %.1f (%s)",
  max(factor_data$warn_hat) / 1000,
  factor_data$date[which.max(factor_data$warn_hat)]
))

message(
  "\nCorrelation between factor and WARN_hat: %.3f",
  cor(factor_data$warn_factor, factor_data$warn_hat)
)

message("\n✓ Visualization complete!")
