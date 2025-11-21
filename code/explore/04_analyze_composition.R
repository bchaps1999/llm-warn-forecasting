# ==============================================================================
# Analyze Industry Composition of Layoffs (Shares)
# ==============================================================================
#
# This script analyzes the changing composition of WARN layoffs by calculating
# the share of each super-sector in total national implied layoffs.
#
# Data Source:
# - data/clean/aggregated/warn_sa_series.csv (Seasonally Adjusted)
# - Uses series_type = "SuperSector"
#
# Methodology:
# 1. Load SA national super-sector levels.
# 2. Calculate total national layoffs per month.
# 3. Calculate share = super_sector_layoffs / total_layoffs.
# 4. Visualize trends in composition.
#
# ==============================================================================

library(tidyverse)
library(lubridate)
library(scales)
library(patchwork)

# Configuration ----------------------------------------------------------------
INPUT_FILE <- "data/clean/aggregated/warn_sa_series.csv"
OUTPUT_DIR <- "output/figures/composition"

message("=" %>% rep(80) %>% paste(collapse = ""))
message("Analyzing Industry Composition (Layoff Shares)")
message("=" %>% rep(80) %>% paste(collapse = ""))

# Create output directory
if (!dir.exists(OUTPUT_DIR)) {
    dir.create(OUTPUT_DIR, recursive = TRUE)
}

# Load Data --------------------------------------------------------------------
message("\n1. Loading data...")

df <- read_csv(INPUT_FILE, show_col_types = FALSE) %>%
    filter(series_type == "SuperSector") %>%
    select(date, super_sector = series_id, layoffs = value_sa)

message(sprintf("  Loaded %d observations", nrow(df)))
message(sprintf("  Super-Sectors: %s", paste(unique(df$super_sector), collapse = ", ")))

# Calculate Shares -------------------------------------------------------------
message("\n2. Calculating composition shares (Goods vs Services)...")

# Aggregate to Goods vs Services
# "Knowledge Work" is merged into "Services"
df_broad <- df %>%
    mutate(
        broad_sector = if_else(super_sector == "Goods-Producing", "Goods", "Services")
    ) %>%
    group_by(date, broad_sector) %>%
    summarize(layoffs = sum(layoffs), .groups = "drop")

df_shares <- df_broad %>%
    group_by(date) %>%
    mutate(
        total_layoffs = sum(layoffs),
        share = layoffs / total_layoffs
    ) %>%
    ungroup() %>%
    arrange(date, broad_sector)

# Calculate rolling mean for smoother visualization (6-month)
df_shares <- df_shares %>%
    group_by(broad_sector) %>%
    mutate(
        share_smooth = zoo::rollmean(share, k = 6, fill = NA, align = "right")
    ) %>%
    ungroup()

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

# Visualization 1: Stacked Area Chart ------------------------------------------
message("\n3. Creating Stacked Area Chart...")

p1 <- ggplot(df_shares, aes(x = date, y = share, fill = broad_sector)) +
    geom_area(alpha = 0.8, color = "white", linewidth = 0.2) +
    scale_y_continuous(labels = percent, expand = c(0, 0)) +
    scale_x_date(breaks = date_breaks("4 years"), labels = date_format("%Y"), expand = c(0, 0)) +
    scale_fill_manual(values = c("Goods" = "steelblue", "Services" = "darkorange")) +
    labs(
        title = "Composition of WARN Layoffs: Goods vs. Services",
        subtitle = "Share of total national implied layoffs (Seasonally Adjusted)",
        x = NULL,
        y = "Share of Total Layoffs",
        fill = NULL
    ) +
    theme_minimal(base_size = 12) +
    theme(
        plot.title = element_text(face = "bold"),
        legend.position = "bottom",
        panel.grid.minor = element_blank(),
        panel.ontop = TRUE,
        panel.background = element_rect(fill = NA, color = NA)
    )

ggsave(file.path(OUTPUT_DIR, "composition_area_chart.png"), p1, width = 10, height = 6, dpi = 300)
message(sprintf("  ✓ Saved %s", "composition_area_chart.png"))

# Visualization 2: Line Chart (Smoothed Shares) --------------------------------
message("\n4. Creating Smoothed Trends Chart...")

p2 <- ggplot() +
    geom_rect(
        data = recessions, aes(xmin = start, xmax = end, ymin = -Inf, ymax = Inf),
        fill = "gray90", alpha = 0.5
    ) +
    geom_line(data = df_shares, aes(x = date, y = share_smooth, color = broad_sector), linewidth = 1) +
    scale_y_continuous(labels = percent) +
    scale_x_date(breaks = date_breaks("4 years"), labels = date_format("%Y")) +
    scale_color_manual(values = c("Goods" = "steelblue", "Services" = "darkorange")) +
    labs(
        title = "Trends in Layoff Composition (6-Month Moving Average)",
        subtitle = "Share of total national implied layoffs: Goods vs. Services",
        x = NULL,
        y = "Share of Total Layoffs",
        color = NULL
    ) +
    theme_minimal(base_size = 12) +
    theme(
        plot.title = element_text(face = "bold"),
        legend.position = "bottom",
        panel.grid.minor = element_blank()
    )

ggsave(file.path(OUTPUT_DIR, "composition_trends_line.png"), p2, width = 10, height = 6, dpi = 300)
message(sprintf("  ✓ Saved %s", "composition_trends_line.png"))

# Visualization 3: Goods vs Services Ratio -------------------------------------
message("\n5. Creating Goods/Services Ratio Chart...")

df_ratio <- df_broad %>%
    pivot_wider(names_from = broad_sector, values_from = layoffs) %>%
    mutate(
        goods_service_ratio = Goods / Services
    ) %>%
    filter(!is.na(goods_service_ratio))

p3 <- ggplot() +
    geom_rect(
        data = recessions, aes(xmin = start, xmax = end, ymin = -Inf, ymax = Inf),
        fill = "gray90", alpha = 0.5
    ) +
    geom_line(data = df_ratio, aes(x = date, y = goods_service_ratio), color = "darkred", linewidth = 0.8) +
    geom_smooth(data = df_ratio, aes(x = date, y = goods_service_ratio), method = "loess", se = FALSE, color = "black", linetype = "dashed", alpha = 0.5) +
    scale_x_date(breaks = date_breaks("4 years"), labels = date_format("%Y")) +
    labs(
        title = "Ratio of Goods to Services Layoffs",
        subtitle = "Higher values indicate more goods-driven stress",
        x = NULL,
        y = "Ratio (Goods / Services)"
    ) +
    theme_minimal(base_size = 12) +
    theme(
        plot.title = element_text(face = "bold"),
        panel.grid.minor = element_blank()
    )

ggsave(file.path(OUTPUT_DIR, "goods_services_ratio.png"), p3, width = 10, height = 6, dpi = 300)
message(sprintf("  ✓ Saved %s", "goods_services_ratio.png"))

message("\n✓ Composition analysis complete!")
