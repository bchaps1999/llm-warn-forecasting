# ==============================================================================
# Visualize WARN Industry-Level Dynamic Factors (Super-Sectors)
# ==============================================================================
#
# This script creates visualizations of the industry-level WARN factors
# extracted by 02b_estimate_industry_dfm.R.
#
# Outputs:
# - Single PNG per super-sector containing:
#   1. Factor time series
#   2. Implied layoffs (WARN_hat)
#
# ==============================================================================

library(tidyverse)
library(lubridate)
library(scales)
library(patchwork)

# Configuration ----------------------------------------------------------------
INPUT_FILE <- "data/clean/dfm/warn_industry_factors.csv"
OUTPUT_DIR <- "output/figures/dfm"

message("=" %>% rep(80) %>% paste(collapse = ""))
message("Visualizing Industry-Level WARN Factors (Super-Sectors)")
message("=" %>% rep(80) %>% paste(collapse = ""))

# Create output directory
if (!dir.exists(OUTPUT_DIR)) {
  dir.create(OUTPUT_DIR, recursive = TRUE)
}

# Load Data --------------------------------------------------------------------
message("\n1. Loading factor estimates...")

df <- read_csv(INPUT_FILE, show_col_types = FALSE)

# Rename Service-Providing to Services (combining knowledge work into services)
df <- df %>%
  mutate(super_sector = case_when(
    super_sector == "Service-Providing" ~ "Services",
    TRUE ~ super_sector
  ))

# Compute confidence intervals from MSE
df <- df %>%
  mutate(
    se = sqrt(mse),
    ci68_lower = factor - 0.99446 * se,
    ci68_upper = factor + 0.99446 * se,
    ci95_lower = factor - 1.96 * se,
    ci95_upper = factor + 1.96 * se
  )

message(sprintf("  Loaded %d observations", nrow(df)))
message(sprintf("  Date range: %s to %s", min(df$date), max(df$date)))

# Recession shading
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

# Generate Plots per Super-Sector ----------------------------------------------
message("\n2. Generating plots per super-sector...")

super_sectors <- unique(df$super_sector)

for (ss in super_sectors) {
  message(sprintf("  Processing: %s", ss))

  ss_data <- df %>% filter(super_sector == ss)

  # Plot 1: Factor with Confidence Intervals
  p1 <- ggplot() +
    geom_rect(
      data = recessions, aes(xmin = start, xmax = end, ymin = -Inf, ymax = Inf),
      fill = "gray80", alpha = 0.3
    ) +
    # 95% confidence interval
    geom_ribbon(
      data = ss_data,
      aes(x = date, ymin = ci95_lower, ymax = ci95_upper),
      fill = "steelblue", alpha = 0.3
    ) +
    geom_hline(yintercept = 0, linetype = "dashed", color = "gray40") +
    geom_line(data = ss_data, aes(x = date, y = factor), color = "steelblue", linewidth = 0.8) +
    scale_x_date(breaks = date_breaks("4 years"), labels = date_format("%Y")) +
    labs(
      title = sprintf("%s: Dynamic Factor with 95%% Confidence Interval", ss),
      subtitle = "Standardized latent factor",
      x = NULL,
      y = "Factor (SD)"
    ) +
    theme_minimal(base_size = 12) +
    theme(
      plot.title = element_text(face = "bold"),
      panel.grid.minor = element_blank()
    )

  # Plot 2: Implied Layoffs (WARN_hat)
  p2 <- ggplot() +
    geom_rect(
      data = recessions, aes(xmin = start, xmax = end, ymin = -Inf, ymax = Inf),
      fill = "gray80", alpha = 0.3
    ) +
    geom_hline(yintercept = 0, color = "black", linewidth = 0.5) +
    geom_line(data = ss_data, aes(x = date, y = warn_hat / 1000), color = "darkgreen", linewidth = 0.8) +
    scale_x_date(breaks = date_breaks("4 years"), labels = date_format("%Y")) +
    scale_y_continuous(labels = comma) +
    labs(
      title = sprintf("%s: Implied Layoffs", ss),
      subtitle = expression(paste("Reconstructed from factor (", hat(WARN)[t], ")")),
      x = NULL,
      y = "Thousands of Workers (SA)"
    ) +
    theme_minimal(base_size = 12) +
    theme(
      plot.title = element_text(face = "bold"),
      panel.grid.minor = element_blank()
    )

  # Combine
  p_combined <- p1 / p2

  # Save
  filename <- sprintf("industry_factor_%s.png", str_replace_all(tolower(ss), "[^a-z0-9]+", "_"))
  ggsave(file.path(OUTPUT_DIR, filename), p_combined, width = 10, height = 8, dpi = 300)
  message(sprintf("    ✓ Saved %s", filename))
}

# Create Combined Comparison Plot ----------------------------------------------
message("\n3. Creating combined comparison plot...")

# Combined factor plot with confidence intervals
p_combined_factors <- ggplot() +
  geom_rect(
    data = recessions, aes(xmin = start, xmax = end, ymin = -Inf, ymax = Inf),
    fill = "gray80", alpha = 0.3
  ) +
  # Confidence intervals
  geom_ribbon(
    data = df,
    aes(x = date, ymin = ci95_lower, ymax = ci95_upper, fill = super_sector),
    alpha = 0.2
  ) +
  geom_hline(yintercept = 0, linetype = "dashed", color = "gray40") +
  # Factor lines
  geom_line(
    data = df,
    aes(x = date, y = factor, color = super_sector, linetype = super_sector),
    linewidth = 0.8
  ) +
  scale_x_date(breaks = date_breaks("4 years"), labels = date_format("%Y")) +
  scale_color_manual(
    values = c("Goods-Producing" = "steelblue", "Services" = "darkgreen"),
    name = "Sector"
  ) +
  scale_fill_manual(
    values = c("Goods-Producing" = "steelblue", "Services" = "darkgreen"),
    name = "Sector"
  ) +
  scale_linetype_manual(
    values = c("Goods-Producing" = "solid", "Services" = "solid"),
    name = "Sector"
  ) +
  labs(
    title = "Industry-Level WARN Factors with 95% Confidence Intervals",
    subtitle = "Comparing Goods-Producing and Services sectors",
    x = NULL,
    y = "Factor (SD)"
  ) +
  theme_minimal(base_size = 12) +
  theme(
    plot.title = element_text(face = "bold", size = 14),
    plot.subtitle = element_text(size = 11),
    panel.grid.minor = element_blank(),
    legend.position = "bottom"
  )

# Combined WARN_hat plot
p_combined_warn <- ggplot() +
  geom_rect(
    data = recessions, aes(xmin = start, xmax = end, ymin = -Inf, ymax = Inf),
    fill = "gray80", alpha = 0.3
  ) +
  geom_hline(yintercept = 0, color = "black", linewidth = 0.3) +
  geom_line(
    data = df,
    aes(x = date, y = warn_hat / 1000, color = super_sector, linetype = super_sector),
    linewidth = 0.8
  ) +
  scale_x_date(breaks = date_breaks("4 years"), labels = date_format("%Y")) +
  scale_y_continuous(labels = comma) +
  scale_color_manual(
    values = c("Goods-Producing" = "steelblue", "Services" = "darkgreen"),
    name = "Sector"
  ) +
  scale_linetype_manual(
    values = c("Goods-Producing" = "solid", "Services" = "solid"),
    name = "Sector"
  ) +
  labs(
    title = "Implied Layoffs by Sector",
    subtitle = expression(paste("Reconstructed from factors (", hat(WARN)[t], ")")),
    x = NULL,
    y = "Thousands of Workers (SA)"
  ) +
  theme_minimal(base_size = 12) +
  theme(
    plot.title = element_text(face = "bold", size = 14),
    plot.subtitle = element_text(size = 11),
    panel.grid.minor = element_blank(),
    legend.position = "bottom"
  )

# Combine both comparison plots
p_full_comparison <- p_combined_factors / p_combined_warn

# Save comparison plot
ggsave(
  file.path(OUTPUT_DIR, "industry_factors_comparison.png"),
  p_full_comparison,
  width = 12,
  height = 10,
  dpi = 300
)
message("  ✓ Saved industry_factors_comparison.png")

message("\n✓ Industry factor visualization complete!")
