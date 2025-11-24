library(tidyverse)
library(ggplot2)

# Configuration
INPUT_FILE <- "results/analysis/forecasts/four_model_metrics.csv"
OUTPUT_DIR <- "results/analysis/figures"
OUTPUT_FILE <- file.path(OUTPUT_DIR, "model_comparison_rmspe.pdf")

# Create output directory
if (!dir.exists(OUTPUT_DIR)) {
    dir.create(OUTPUT_DIR, recursive = TRUE)
}

# Load Data
if (!file.exists(INPUT_FILE)) {
    stop("Metrics file not found. Run forecasting exercise first.")
}

metrics <- read_csv(INPUT_FILE, show_col_types = FALSE)

# Reshape for plotting
plot_data <- metrics %>%
    dplyr::select(model, horizon, RMSPE_UR, RMSPE_PAYEMS) %>%
    pivot_longer(cols = c(RMSPE_UR, RMSPE_PAYEMS), names_to = "metric", values_to = "rmspe") %>%
    mutate(
        metric_label = case_when(
            metric == "RMSPE_UR" ~ "Unemployment Rate",
            metric == "RMSPE_PAYEMS" ~ "Nonfarm Payrolls"
        ),
        horizon_label = factor(paste(horizon, "Months"), levels = paste(sort(unique(horizon)), "Months"))
    )

# Plot
p <- ggplot(plot_data, aes(x = horizon_label, y = rmspe, fill = model)) +
    geom_bar(stat = "identity", position = "dodge", width = 0.7) +
    facet_wrap(~metric_label, scales = "free_y", ncol = 1) +
    scale_fill_brewer(palette = "Set2") +
    labs(
        title = "Forecast Accuracy Comparison (RMSPE)",
        subtitle = "Comparison of 5 VAR specifications over 2008-2023 period (excl. 2019-2020)",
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

# Save
ggsave(OUTPUT_FILE, plot = p, width = 10, height = 8)
message(sprintf("Saved comparison plot to %s", OUTPUT_FILE))
