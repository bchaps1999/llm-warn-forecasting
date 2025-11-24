# ============================================================================ #
# Orthogonalize Sector Series
# ============================================================================ #
# This script orthogonalizes sector series against the national aggregate
# and extracts principal components from the residuals.
#
# The resulting factors capture sector-specific variation independent of
# the national trend.
# ============================================================================ #

library(tidyverse)
library(lubridate)

# Configuration ----------------------------------------------------------------
INPUT_FILE <- "results/build/aggregate/warn_national_aggregate.csv"
OUTPUT_DIR <- "results/build/aggregate"
OUTPUT_FILE <- file.path(OUTPUT_DIR, "warn_sector_factors.csv")
PLOT_DIR <- "results/plots"

N_FACTORS <- 3 # Number of PCA factors to extract

# Helper Function --------------------------------------------------------------
orthogonalize_sectors <- function(sector_raw, national_agg, n_factors = 3) {
    # Extract National series from national_agg
    nat_df <- national_agg %>%
        dplyr::filter(series_type == "National") %>%
        dplyr::select(date, value_sa) %>%
        dplyr::rename(national = value_sa)

    # Extract Sector series from sector_raw and pivot wide
    sec_df <- sector_raw %>%
        dplyr::select(date, series_id, value_sa) %>%
        tidyr::pivot_wider(names_from = series_id, values_from = value_sa)

    # Merge
    merged <- nat_df %>%
        inner_join(sec_df, by = "date")

    # Extract matrices
    dates <- merged$date
    nat_vec <- merged$national
    sec_mat <- as.matrix(merged %>% dplyr::select(-date, -national))

    # Orthogonalize: regress each sector on national
    resid_mat <- matrix(NA, nrow = nrow(sec_mat), ncol = ncol(sec_mat))
    colnames(resid_mat) <- colnames(sec_mat)

    for (j in 1:ncol(sec_mat)) {
        mod <- lm(sec_mat[, j] ~ nat_vec, na.action = na.exclude)
        resid_mat[, j] <- residuals(mod)
    }

    # Impute NAs with 0 (mean of residuals)
    resid_mat[is.na(resid_mat)] <- 0

    # PCA on residuals
    pca <- prcomp(resid_mat, scale. = TRUE)

    # Extract factors (rename to PC1, PC2, PC3 for consistency)
    factors <- as.data.frame(pca$x[, 1:n_factors])
    colnames(factors) <- paste0("PC", 1:n_factors)
    factors <- factors %>%
        mutate(date = dates) %>%
        dplyr::select(date, everything())

    # Prepare residuals for export
    resid_df <- as.data.frame(resid_mat)
    resid_df$date <- dates
    resid_long <- resid_df %>%
        pivot_longer(-date, names_to = "sector", values_to = "residual")

    return(list(
        factors = factors,
        residuals = resid_long,
        pca = pca,
        variance_explained = summary(pca)$importance[2, 1:n_factors]
    ))
}

# Execution Block --------------------------------------------------------------
if (sys.nframe() == 0) {
    message("=" %>% rep(80) %>% paste(collapse = ""))
    message("Sector Orthogonalization")
    message("=" %>% rep(80) %>% paste(collapse = ""))

    if (file.exists(INPUT_FILE)) {
        message("\n1. Loading data...")
        national_agg <- read_csv(INPUT_FILE, show_col_types = FALSE)

        # Load sector data from national aggregate file (it contains sectors too)
        sector_raw <- national_agg %>%
            filter(series_type == "Sector")

        message("\n2. Orthogonalizing sectors...")
        result <- orthogonalize_sectors(
            sector_raw = sector_raw,
            national_agg = national_agg,
            n_factors = N_FACTORS
        )

        message(sprintf(
            "   Variance explained by %d factors: %.1f%%",
            N_FACTORS,
            sum(result$variance_explained) * 100
        ))

        # Export factors
        if (!dir.exists(OUTPUT_DIR)) {
            dir.create(OUTPUT_DIR, recursive = TRUE)
        }

        write_csv(result$factors, OUTPUT_FILE)
        message(sprintf("   ✓ Saved factors to: %s", OUTPUT_FILE))

        # Create visualization
        message("\n3. Creating residual plot...")

        if (!dir.exists(PLOT_DIR)) {
            dir.create(PLOT_DIR, recursive = TRUE)
        }

        # Plot 1: Residuals over time (faceted by sector)
        p1 <- ggplot(result$residuals, aes(x = date, y = residual)) +
            geom_line(color = "#2C3E50", linewidth = 0.3) +
            geom_hline(yintercept = 0, linetype = "dashed", color = "#E74C3C", linewidth = 0.5) +
            facet_wrap(~sector, scales = "free_y", ncol = 3) +
            labs(
                title = "Sector Residuals (Orthogonalized against National Aggregate)",
                subtitle = "Residuals capture sector-specific variation independent of national trend",
                x = NULL,
                y = "Residual (Layoffs)"
            ) +
            theme_minimal() +
            theme(
                plot.title = element_text(face = "bold", size = 14),
                plot.subtitle = element_text(size = 10, color = "#7F8C8D"),
                strip.text = element_text(face = "bold", size = 9),
                axis.text.x = element_text(angle = 45, hjust = 1, size = 7)
            )

        ggsave(
            file.path(PLOT_DIR, "sector_residuals.png"),
            p1,
            width = 12,
            height = 10,
            dpi = 300
        )

        # Plot 2: PCA factors over time
        factor_long <- result$factors %>%
            pivot_longer(-date, names_to = "factor", values_to = "value")

        p2 <- ggplot(factor_long, aes(x = date, y = value, color = factor)) +
            geom_line(linewidth = 0.8) +
            geom_hline(yintercept = 0, linetype = "dashed", color = "#95A5A6", linewidth = 0.5) +
            scale_color_manual(
                values = c("#E74C3C", "#3498DB", "#2ECC71"),
                labels = paste0(
                    "Factor ", 1:N_FACTORS, " (",
                    round(result$variance_explained * 100, 1), "%)"
                )
            ) +
            labs(
                title = "Orthogonal Sector Factors (PCA)",
                subtitle = sprintf("First %d principal components of sector residuals", N_FACTORS),
                x = NULL,
                y = "Factor Value",
                color = "PCA Factor"
            ) +
            theme_minimal() +
            theme(
                plot.title = element_text(face = "bold", size = 14),
                plot.subtitle = element_text(size = 10, color = "#7F8C8D"),
                legend.position = "bottom"
            )

        # Ensure figures subdirectory exists
        if (!dir.exists(file.path(OUTPUT_DIR, "figures"))) {
            dir.create(file.path(OUTPUT_DIR, "figures"), recursive = TRUE)
        }
        ggsave(
            file.path(OUTPUT_DIR, "figures", "sector_factors_loadings.pdf"),
            p2,
            width = 10,
            height = 6,
            dpi = 300
        )

        ggsave(
            file.path(PLOT_DIR, "sector_factors.png"),
            p2,
            width = 10,
            height = 6,
            dpi = 300
        )

        message(sprintf("   ✓ Saved plots to: %s", PLOT_DIR))

        message("\nDone!")
    } else {
        stop(sprintf("Input file not found: %s", INPUT_FILE))
    }
}
