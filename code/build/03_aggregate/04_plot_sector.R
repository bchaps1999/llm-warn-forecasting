# ==============================================================================
# Plot Sector SA vs NSA
# ==============================================================================
# Simple script to visualize seasonally adjusted vs non-seasonally adjusted
# series for any sector
# ==============================================================================

library(tidyverse)
library(scales)

# Configuration ----------------------------------------------------------------
SECTOR_NAME <- "Manufacturing"  # <-- CHANGE THIS to plot different sectors

SA_FILE <- "data/clean/aggregated_ces/warn_sa_series.csv"
OUTPUT_DIR <- "output/figures/sectors"

# Load and filter data ---------------------------------------------------------
message(sprintf("Loading data for: %s", SECTOR_NAME))

df <- read_csv(SA_FILE, show_col_types = FALSE)

sa_data <- df %>%
  filter(series_type == "Sector", series_id == SECTOR_NAME)

if (nrow(sa_data) == 0) {
  stop(sprintf("Sector '%s' not found. Available sectors:\n%s",
               SECTOR_NAME,
               paste(unique(filter(read_csv(SA_FILE, show_col_types = FALSE),
                                   series_type == "Sector")$series_id),
                     collapse = "\n  ")))
}

# Prepare data for plotting ----------------------------------------------------
plot_data <- sa_data %>%
  select(date, NSA = value_raw, SA = value_sa) %>%
  pivot_longer(cols = c(NSA, SA), names_to = "series", values_to = "implied_layoffs")

# Create plot ------------------------------------------------------------------
p <- ggplot(plot_data, aes(x = date, y = implied_layoffs, color = series)) +
  geom_line(linewidth = 0.9, alpha = 0.8) +
  scale_color_manual(
    values = c("NSA" = "grey60", "SA" = "darkblue"),
    labels = c("NSA" = "Not Seasonally Adjusted", "SA" = "Seasonally Adjusted")
  ) +
  labs(
    title = sprintf("WARN Implied Layoffs: %s", SECTOR_NAME),
    subtitle = "Estimated total layoffs (upscaled to national employment)",
    x = NULL,
    y = "Implied Layoffs",
    color = NULL
  ) +
  scale_y_continuous(labels = comma) +
  scale_x_date(date_breaks = "2 years", date_labels = "%Y") +
  theme_minimal(base_size = 12) +
  theme(
    legend.position = "top",
    plot.title = element_text(face = "bold", size = 14),
    plot.subtitle = element_text(size = 11, color = "gray40"),
    panel.grid.minor = element_blank()
  )

print(p)