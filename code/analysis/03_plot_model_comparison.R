library(tidyverse)
library(ggplot2)
library(lubridate)

# Configuration
ERRORS_FILE <- "results/analysis/forecasts/five_model_forecast_errors.csv"
OUTPUT_DIR <- "results/analysis/figures"

# Create output directory
if (!dir.exists(OUTPUT_DIR)) {
    dir.create(OUTPUT_DIR, recursive = TRUE)
}

# Load forecast errors data
if (!file.exists(ERRORS_FILE)) {
    stop("Forecast errors file not found. Run forecasting exercise first.")
}

forecast_errors <- read_csv(ERRORS_FILE, show_col_types = FALSE)

# Helper function to calculate metrics for a given sample
calculate_metrics_for_sample <- function(errors_df, sample_name, date_filter_fn) {
    errors_df %>%
        filter(date_filter_fn(origin_date)) %>%
        group_by(model, horizon) %>%
        summarize(
            RMSPE_UR = sqrt(mean(error_UR^2, na.rm = TRUE)),
            RMSPE_PAYEMS = sqrt(mean(error_PAYEMS^2, na.rm = TRUE)),
            n = n(),
            .groups = "drop"
        ) %>%
        mutate(
            sample = sample_name,
            model = factor(model, levels = c(
                "Baseline",
                "WARN_hat",
                "WARN_hat_sectors",
                "WARN_agg",
                "WARN_agg_sectors"
            ))
        )
}

# Helper function to create and save plot
create_comparison_plot <- function(metrics_df, title_text, subtitle_text, filename) {
    plot_data <- metrics_df %>%
        dplyr::select(model, horizon, RMSPE_UR, RMSPE_PAYEMS) %>%
        pivot_longer(cols = c(RMSPE_UR, RMSPE_PAYEMS), names_to = "metric", values_to = "rmspe") %>%
        mutate(
            metric_label = case_when(
                metric == "RMSPE_UR" ~ "Unemployment Rate",
                metric == "RMSPE_PAYEMS" ~ "Nonfarm Payrolls"
            ),
            horizon_label = factor(paste(horizon, "Months"), levels = paste(sort(unique(horizon)), "Months"))
        )

    p <- ggplot(plot_data, aes(x = horizon_label, y = rmspe, fill = model)) +
        geom_bar(stat = "identity", position = "dodge", width = 0.7) +
        facet_wrap(~metric_label, scales = "free_y", ncol = 1) +
        scale_fill_brewer(palette = "Set2") +
        labs(
            title = title_text,
            subtitle = subtitle_text,
            x = "Forecast Horizon",
            y = "Root Mean Squared Prediction Error",
            fill = "Model"
        ) +
        theme_minimal() +
        theme(
            legend.position = "bottom",
            strip.text = element_text(face = "bold", size = 12),
            plot.title = element_text(face = "bold", size = 14)
        )

    output_file <- file.path(OUTPUT_DIR, filename)
    ggsave(output_file, plot = p, width = 10, height = 8)
    message(sprintf("✓ Saved %s", filename))

    return(metrics_df)
}

# Sample 1: Full Sample (2006-2023)
message("Generating Full Sample plot (2006-2023)...")
metrics_full <- calculate_metrics_for_sample(
    forecast_errors,
    "Full Sample",
    function(date) date >= as.Date("2006-01-01") & date <= as.Date("2023-12-01")
)

create_comparison_plot(
    metrics_full,
    "Forecast Accuracy Comparison (RMSPE)",
    "Full Sample: 2006-2023 (all periods)",
    "model_comparison_full_sample.pdf"
)

# Sample 2: K&L Replication (2008-2019)
message("Generating K&L replication plot (2008-2019)...")
metrics_kl <- calculate_metrics_for_sample(
    forecast_errors,
    "K&L Sample",
    function(date) {
        date >= as.Date("2008-01-01") & date <= as.Date("2019-12-01")
    }
)

create_comparison_plot(
    metrics_kl,
    "Forecast Accuracy Comparison (RMSPE)",
    "K&L Sample: 2008-2019 (pre-COVID)",
    "model_comparison_kl_sample.pdf"
)

# Sample 3: Excluding COVID (2006-2018, 2021-2023)
message("Generating no-COVID plot (2006-2018, 2021-2023)...")
metrics_no_covid <- calculate_metrics_for_sample(
    forecast_errors,
    "No COVID",
    function(date) {
        (date >= as.Date("2006-01-01") & date <= as.Date("2018-12-01")) |
            (date >= as.Date("2021-01-01") & date <= as.Date("2023-12-01"))
    }
)

create_comparison_plot(
    metrics_no_covid,
    "Forecast Accuracy Comparison (RMSPE)",
    "Excluding COVID: 2006-2018, 2021-2023",
    "model_comparison_no_covid.pdf"
)

# Save all metrics to a combined CSV
all_metrics <- bind_rows(metrics_full, metrics_kl, metrics_no_covid)
write_csv(all_metrics, file.path(OUTPUT_DIR, "model_metrics_by_sample.csv"))
message(sprintf("✓ Saved combined metrics to model_metrics_by_sample.csv"))

message("\n=== Summary ===")
message("Generated 3 comparison plots:")
message("  1. Full Sample (2006-2023)")
message("  2. K&L Sample (2008-2019)")
message("  3. No COVID (2006-2018, 2021-2023)")
message(sprintf("\nAll outputs saved to: %s", OUTPUT_DIR))
