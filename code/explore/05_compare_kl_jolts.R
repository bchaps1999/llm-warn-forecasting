# ==============================================================================
# Compare National Aggregate vs K&L JOLTS Series
# ==============================================================================
#
# This script compares our National Aggregate series against the
# Krolikowski & Lunsford (K&L) WARN hat series and large employer JOLTS layoff series.
#
# Inputs:
# - data/clean/aggregated/warn_national_aggregate.csv
# - attic/KL_JAE_rep_files/Sections2_3/data/data_output/step1_final_dataset_by_timenotice_sa_JOLTS.csv
#
# Output:
# - results/figures/explore/national_vs_kl_jolts.pdf
#
# ==============================================================================

library(tidyverse)
library(lubridate)
library(scales)

# Configuration ----------------------------------------------------------------
WARN_AGG_FILE <- "data/clean/aggregated/warn_national_aggregate.csv"
KL_JOLTS_FILE <- "attic/KL_JAE_rep_files/Sections2_3/data/data_output/step1_final_dataset_by_timenotice_sa_JOLTS.csv"
OUTPUT_DIR <- "results/figures/explore"
OUTPUT_PLOT <- file.path(OUTPUT_DIR, "national_vs_kl_jolts.pdf")

# Ensure output directory exists
if (!dir.exists(OUTPUT_DIR)) {
    dir.create(OUTPUT_DIR, recursive = TRUE)
}

# 1. Load Data -----------------------------------------------------------------
message("Loading data...")

# Load WARN National Aggregate
warn_data <- read_csv(WARN_AGG_FILE, show_col_types = FALSE) %>%
    filter(series_type == "National", series_id == "Total") %>%
    select(date, warn_sa = value_sa) %>%
    mutate(warn_sa = warn_sa / 1000) # Convert to Thousands

# Load K&L JOLTS Data
kl_data <- read_csv(KL_JOLTS_FILE, show_col_types = FALSE) %>%
    mutate(date = make_date(year, month, 1)) %>%
    select(date, kl_jolts_sa = layoffs_JOLTS_SA, kl_warn_hat_sa = num_affected_sa) %>%
    mutate(kl_warn_hat_sa = kl_warn_hat_sa / 1000) # Convert to Thousands
# Note: JOLTS data is already in thousands based on typical reporting,
# but let's assume it matches the scale of the provided image (800-1600 range)

# 2. Merge Data ----------------------------------------------------------------
message("Merging data...")

comparison_data <- full_join(warn_data, kl_data, by = "date") %>%
    arrange(date) %>%
    filter(date >= min(warn_data$date)) %>% # Filter to start of our data
    filter(year(date) <= 2021, year(date) >= 2006) # Filter to end in 2019 as requested

# 3. Correlation Matrix -------------------------------------------------------
message("Computing correlation matrix...")

# Compute correlations
cor_data <- comparison_data %>%
    select(warn_sa, kl_warn_hat_sa, kl_jolts_sa) %>%
    na.omit()

cor_matrix <- cor(cor_data)
colnames(cor_matrix) <- c("WARN (Ours)", "WARN (K&L)", "JOLTS (K&L)")
rownames(cor_matrix) <- c("WARN (Ours)", "WARN (K&L)", "JOLTS (K&L)")

message("\nCorrelation Matrix:")
print(round(cor_matrix, 3))

# 4. Visualization -------------------------------------------------------------
message("\nCreating visualization...")

# Calculate scaling factors for dual axis
# We want to map JOLTS range to WARN range
warn_range <- range(c(comparison_data$warn_sa, comparison_data$kl_warn_hat_sa), na.rm = TRUE)
jolts_range <- range(comparison_data$kl_jolts_sa, na.rm = TRUE)

scale_factor <- diff(warn_range) / diff(jolts_range)
shift_factor <- warn_range[1] - jolts_range[1] * scale_factor

# Function to transform JOLTS to WARN scale
trans_jolts <- function(x) {
    x * scale_factor + shift_factor
}

# Function to inverse transform (for axis labels)
inv_trans_jolts <- function(x) {
    (x - shift_factor) / scale_factor
}

p <- ggplot(comparison_data, aes(x = date)) +
    # WARN Series (Left Axis)
    geom_line(aes(y = warn_sa, color = "WARN (Ours)"), linewidth = 1) +
    geom_line(aes(y = kl_warn_hat_sa, color = "WARN (K&L)"), linewidth = 1) +
    # JOLTS Series (Right Axis - Transformed)
    geom_line(aes(y = trans_jolts(kl_jolts_sa), color = "JOLTS (K&L)"), linewidth = 1) +

    # Axes
    scale_y_continuous(
        name = "Number of workers (Thousands, SA)",
        labels = comma,
        sec.axis = sec_axis(~ inv_trans_jolts(.),
            name = "Layoffs and discharges (Thousands, SA)",
            labels = comma
        )
    ) +

    # Colors
    scale_color_manual(values = c(
        "WARN (Ours)" = "#E41A1C",
        "WARN (K&L)" = "#377EB8",
        "JOLTS (K&L)" = "#4DAF4A"
    )) +

    # Labels and Theme
    labs(
        title = "WARN Compared to Layoffs and Discharges at Large Establishments",
        x = NULL,
        color = NULL,
        caption = "Source: WARN National Aggregate & K&L Replication Files"
    ) +
    theme_minimal() +
    theme(
        legend.position = c(0.85, 0.9),
        legend.background = element_rect(fill = "white", color = "grey80"),
        plot.title = element_text(face = "bold", size = 14, hjust = 0.5),
        axis.title.y.left = element_text(margin = margin(r = 10)),
        axis.title.y.right = element_text(margin = margin(l = 10))
    )

print(p)

# 5. Save Plot -----------------------------------------------------------------
ggsave(OUTPUT_PLOT, plot = p, width = 12, height = 6)
message(sprintf("\nPlot saved to: %s", OUTPUT_PLOT))
