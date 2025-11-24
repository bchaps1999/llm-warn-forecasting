# ==============================================================================
# Formal Series Comparison: National Aggregate vs K&L Series
# ==============================================================================
#
# This script compares our National Aggregate series against the
# Krolikowski & Lunsford (K&L) WARN hat series and large employer JOLTS layoff series.
# It generates comparisons for two samples:
# 1. 2006-2019 (Pre-COVID)
# 2. 2006-2021 (Full Sample)
#
# Inputs:
# - data/clean/aggregated/warn_national_aggregate.csv
# - attic/KL_JAE_rep_files/Sections2_3/data/data_output/step1_final_dataset_by_timenotice_sa_JOLTS.csv
#
# Output:
# - results/figures/analysis/comparison_2006_2019.pdf
# - results/figures/analysis/comparison_2006_2021.pdf
#
# ==============================================================================

library(tidyverse)
library(lubridate)
library(scales)

# Configuration ----------------------------------------------------------------
WARN_AGG_FILE <- "results/build/aggregate/warn_national_aggregate.csv"
KL_JOLTS_FILE <- "attic/KL_JAE_rep_files/Sections2_3/data/data_output/step1_final_dataset_by_timenotice_sa_JOLTS.csv"
OUTPUT_DIR <- "results/analysis/figures"

if (!dir.exists(OUTPUT_DIR)) {
    dir.create(OUTPUT_DIR, recursive = TRUE)
}

# 1. Load Data -----------------------------------------------------------------
message("Loading data...")

# Load Our National Aggregate (State Space SA)
warn_data <- read_csv(WARN_AGG_FILE, show_col_types = FALSE) %>%
    filter(series_type == "National", series_id == "Total") %>%
    select(date, warn_sa = value_sa) %>%
    mutate(warn_sa = warn_sa / 1000) # Convert to Thousands

# Load K&L Data (JOLTS & WARN Hat)
kl_data <- read_csv(KL_JOLTS_FILE, show_col_types = FALSE) %>%
    mutate(date = make_date(year, month, 1)) %>%
    select(date, kl_jolts_sa = layoffs_JOLTS_SA, kl_warn_hat_sa = num_affected_sa) %>%
    mutate(kl_warn_hat_sa = kl_warn_hat_sa / 1000) # Convert to Thousands

# Merge
full_data <- full_join(warn_data, kl_data, by = "date") %>%
    arrange(date)

# 2. Comparison Function -------------------------------------------------------
generate_comparison <- function(data, start_year, end_year, suffix) {
    message(sprintf("\nGenerating comparison for %d-%d...", start_year, end_year))

    # Filter Data
    plot_data <- data %>%
        filter(year(date) >= start_year, year(date) <= end_year) %>%
        filter(!is.na(warn_sa), !is.na(kl_jolts_sa)) # Ensure overlap

    if (nrow(plot_data) == 0) {
        warning("No overlapping data found for this period.")
        return(NULL)
    }

    # Correlation Matrix
    cor_data <- plot_data %>%
        select(warn_sa, kl_warn_hat_sa, kl_jolts_sa) %>%
        na.omit()

    cor_matrix <- cor(cor_data)
    colnames(cor_matrix) <- c("Our WARN", "K&L WARN", "K&L JOLTS")
    rownames(cor_matrix) <- c("Our WARN", "K&L WARN", "K&L JOLTS")

    message("Correlation Matrix:")
    print(round(cor_matrix, 3))

    # Visualization
    # Calculate scaling for dual axis
    warn_range <- range(c(plot_data$warn_sa, plot_data$kl_warn_hat_sa), na.rm = TRUE)
    jolts_range <- range(plot_data$kl_jolts_sa, na.rm = TRUE)

    scale_factor <- diff(warn_range) / diff(jolts_range)
    shift_factor <- warn_range[1] - jolts_range[1] * scale_factor

    trans_jolts <- function(x) x * scale_factor + shift_factor
    inv_trans_jolts <- function(x) (x - shift_factor) / scale_factor

    p <- ggplot(plot_data, aes(x = date)) +
        # WARN Series (Left Axis)
        geom_line(aes(y = warn_sa, color = "Our WARN"), linewidth = 1) +
        geom_line(aes(y = kl_warn_hat_sa, color = "K&L WARN"), linewidth = 1, linetype = "dashed") +
        # JOLTS Series (Right Axis)
        geom_line(aes(y = trans_jolts(kl_jolts_sa), color = "K&L JOLTS"), linewidth = 1) +
        scale_y_continuous(
            name = "WARN Layoffs (Thousands, SA)",
            labels = comma,
            sec.axis = sec_axis(~ inv_trans_jolts(.),
                name = "JOLTS Layoffs (Thousands, SA)",
                labels = comma
            )
        ) +
        scale_color_manual(values = c(
            "Our WARN" = "#E41A1C", # Red
            "K&L WARN" = "#377EB8", # Blue
            "K&L JOLTS" = "#4DAF4A" # Green
        )) +
        labs(
            title = sprintf("WARN vs JOLTS (%d-%d)", start_year, end_year),
            subtitle = "Comparison of Our National Aggregate with K&L Series",
            x = NULL,
            color = NULL,
            caption = "Source: WARN National Aggregate & K&L Replication Files"
        ) +
        theme_minimal() +
        theme(
            legend.position = "bottom",
            plot.title = element_text(face = "bold", size = 14),
            axis.title.y.left = element_text(margin = margin(r = 10)),
            axis.title.y.right = element_text(margin = margin(l = 10))
        )

    # Save Plot
    filename <- file.path(OUTPUT_DIR, sprintf("comparison_%s.pdf", suffix))
    ggsave(filename, plot = p, width = 10, height = 6)
    message(sprintf("Plot saved to: %s", filename))
}

# 3. Run Comparisons -----------------------------------------------------------

# Sample 1: 2006-2019 (Pre-COVID)
generate_comparison(full_data, 2006, 2019, "2006_2019")

# Sample 2: 2006-2021 (Full Sample)
generate_comparison(full_data, 2006, 2021, "2006_2021")
