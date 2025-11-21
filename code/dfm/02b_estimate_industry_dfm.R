# ==============================================================================
# WARN Industry-Level Dynamic Factor Model (Super-Sector Factors)
# ==============================================================================
#
# This script extracts a single latent factor for each Super-Sector from
# state-level SA WARN data.
#
# Methodology:
# - For each Super-Sector (e.g., Goods, Services):
#   - Construct a panel of state-level SA series for that super-sector
#   - Extract a single factor (K=1) using the EM algorithm (same as State DFM)
#   - Factor follows AR(1) process
#   - Missing data handled via selection matrices
#
# ==============================================================================

library(tidyverse)
library(lubridate)

# Configuration ----------------------------------------------------------------
INPUT_FILE <- "data/clean/aggregated/warn_sa_series.csv"
OUTPUT_DIR <- "data/clean/dfm"
MAX_ITER <- 500
TOLERANCE <- 1e-5

# States to exclude (consistent with State DFM)
EXCLUDED_STATES <- c(
    "Alaska", "Idaho", "Kentucky", "North Dakota", "New Mexico",
    "Oklahoma", "Rhode Island", "Utah", "West Virginia"
)

message("=" %>% rep(80) %>% paste(collapse = ""))
message("WARN Industry-Level DFM (Super-Sector Factors)")
message("=" %>% rep(80) %>% paste(collapse = ""))

# Create output directory
if (!dir.exists(OUTPUT_DIR)) {
    dir.create(OUTPUT_DIR, recursive = TRUE)
}

# Load Data --------------------------------------------------------------------
message("\n1. Loading data...")

sa_data <- read_csv(INPUT_FILE, show_col_types = FALSE) %>%
    filter(series_type == "StateSuperSector")

# Parse series_id to get State and SuperSector
sa_data <- sa_data %>%
    separate(series_id, into = c("state", "super_sector"), sep = "_", extra = "merge")

message(sprintf("  Loaded %d observations", nrow(sa_data)))
message(sprintf("  Super-Sectors found: %s", paste(unique(sa_data$super_sector), collapse = ", ")))

# DFM Estimation Function (Single Factor) --------------------------------------
estimate_single_factor <- function(X_raw, max_iter = MAX_ITER, tol = TOLERANCE, detrend = FALSE, use_levels = FALSE) {
    # Pre-processing
    X_raw[X_raw < 1] <- NA

    if (use_levels) {
        X <- X_raw # Use levels directly
    } else {
        X <- log(X_raw) # Use logs
    }

    T_obs <- nrow(X)
    N <- ncol(X)

    # Optionally de-trend each series
    X_orig_mean <- apply(X, 2, mean, na.rm = TRUE)
    X_orig_var <- apply(X, 2, var, na.rm = TRUE)

    if (detrend) {
        time_index <- 1:T_obs
        X_detrended <- matrix(NA, T_obs, N)
        colnames(X_detrended) <- colnames(X) # Preserve column names
        for (i in 1:N) {
            obs_idx <- !is.na(X[, i])
            if (sum(obs_idx) > 10) { # Need enough obs to estimate trend
                # Fit linear trend
                fit <- lm(X[obs_idx, i] ~ time_index[obs_idx])
                # Remove trend, keep only cycle + noise
                X_detrended[obs_idx, i] <- residuals(fit)
            } else {
                X_detrended[obs_idx, i] <- X[obs_idx, i]
            }
        }
        X <- X_detrended
    }

    # Standardize (using de-trended data if detrend=TRUE)
    X_mean <- apply(X, 2, mean, na.rm = TRUE)
    X_var <- apply(X, 2, var, na.rm = TRUE)

    Z <- matrix(0, T_obs, N)
    for (i in 1:N) {
        obs_idx <- !is.na(X[, i])
        if (sum(obs_idx) > 0) {
            Z[obs_idx, i] <- (X[obs_idx, i] - X_mean[i]) / sqrt(X_var[i])
        }
    }

    # Selection matrices
    W <- array(0, dim = c(N, N, T_obs))
    for (t in 1:T_obs) {
        W[, , t] <- diag(as.numeric(!is.na(X[t, ])))
    }

    # Initialization via PCA
    Z_fill <- Z
    Z_fill[is.na(Z_fill)] <- 0
    S <- (t(Z_fill) %*% Z_fill) / T_obs
    eig <- eigen(S)

    # Ensure positive eigenvalue
    eig_val <- max(1e-8, eig$values[1])

    F_init <- (Z_fill %*% eig$vectors[, 1]) / sqrt(eig_val)
    Lambda_init <- matrix(eig$vectors[, 1] * sqrt(eig_val), ncol = 1)

    if (any(is.na(F_init))) {
        # Fallback if PCA produces NAs (rare)
        F_init[is.na(F_init)] <- 0
    }

    # Sign convention: positively correlated with average
    check <- rowMeans(Z, na.rm = TRUE)
    check[is.na(check)] <- 0 # Handle months with no data
    check <- check - mean(check, na.rm = TRUE)

    if (sum(check * F_init, na.rm = TRUE) < 0) {
        F_init <- -F_init
        Lambda_init <- -Lambda_init
    }

    # AR(1) with drift init: F_t = mu + A*F_{t-1} + epsilon_t
    F_lagged <- F_init[1:(T_obs - 1)]
    F_current <- F_init[2:T_obs]

    # Estimate mu and A via OLS
    n_obs <- length(F_lagged)
    denom <- n_obs * sum(F_lagged^2) - sum(F_lagged)^2

    if (abs(denom) < 1e-10) {
        mu_init <- 0
        A_init <- 0.9
    } else {
        A_init <- (n_obs * sum(F_lagged * F_current) - sum(F_lagged) * sum(F_current)) / denom
        mu_init <- (sum(F_current) - A_init * sum(F_lagged)) / n_obs
    }

    # Enforce stationarity
    if (abs(A_init) >= 0.99) {
        A_init <- 0.99 * sign(A_init)
    }

    u <- F_current - mu_init - A_init * F_lagged
    Q_init <- var(u, na.rm = TRUE)

    # Factor variance (unconditional)
    f_var <- Q_init / (1 - A_init^2)

    # Safety check
    if (is.na(f_var) || f_var <= 0) {
        f_var <- 1
    }

    # Normalize (drift also gets scaled)
    Q_init <- Q_init / f_var
    Lambda_init <- Lambda_init * sqrt(f_var)
    F_init <- F_init / sqrt(f_var)
    mu_init <- mu_init / sqrt(f_var)

    E <- Z - F_init %*% t(Lambda_init)
    R_init <- diag(apply(E, 2, var, na.rm = TRUE))

    # Kalman Filter/Smoother (with drift)
    kalman_filter_smoother <- function(Z, Lambda, A, mu, Q, R, W, F0, P0) {
        T_obs <- nrow(Z)
        F_filt <- matrix(0, T_obs, 1)
        P_filt <- array(0, dim = c(1, 1, T_obs))
        F_smooth <- matrix(0, T_obs, 1)
        P_smooth <- array(0, dim = c(1, 1, T_obs))

        F_pred <- F0
        P_pred <- P0

        for (t in 1:T_obs) {
            obs_idx <- diag(W[, , t]) == 1
            if (sum(obs_idx) > 0) {
                Lambda_obs <- Lambda[obs_idx, , drop = FALSE]
                R_obs <- R[obs_idx, obs_idx, drop = FALSE]
                Z_obs <- Z[t, obs_idx]
                S <- Lambda_obs %*% P_pred %*% t(Lambda_obs) + R_obs
                K <- P_pred %*% t(Lambda_obs) %*% solve(S)
                F_filt[t, ] <- F_pred + K %*% (Z_obs - Lambda_obs %*% F_pred)
                P_filt[, , t] <- (1 - K %*% Lambda_obs) %*% P_pred
            } else {
                F_filt[t, ] <- F_pred
                P_filt[, , t] <- P_pred
            }
            F_pred <- mu + A * F_filt[t, ]
            P_pred <- A * P_filt[, , t] * A + Q
        }

        F_smooth[T_obs, ] <- F_filt[T_obs, ]
        P_smooth[, , T_obs] <- P_filt[, , T_obs]

        for (t in (T_obs - 1):1) {
            P_pred_next <- A * P_filt[, , t] * A + Q
            J <- P_filt[, , t] * A / P_pred_next
            F_smooth[t, ] <- F_filt[t, ] + J * (F_smooth[t + 1, ] - mu - A * F_filt[t, ])
            P_smooth[, , t] <- P_filt[, , t] + J * (P_smooth[, , t + 1] - P_pred_next) * J
        }
        return(list(F_smooth = F_smooth, P_smooth = P_smooth))
    }

    # EM Loop
    Lambda <- Lambda_init
    A <- A_init
    mu <- mu_init
    Q <- Q_init
    R <- R_init
    F0 <- matrix(mu / (1 - A), 1, 1) # Long-run mean with drift
    P0 <- matrix(Q / (1 - A^2), 1, 1)

    for (iter in 1:max_iter) {
        ks <- kalman_filter_smoother(Z, Lambda, A, mu, Q, R, W, F0, P0)
        F_smooth <- ks$F_smooth
        P_smooth <- ks$P_smooth

        # M-step
        Lambda_new <- matrix(0, N, 1)
        R_new_diag <- numeric(N)

        for (i in 1:N) {
            obs_idx <- !is.na(Z[, i])
            if (sum(obs_idx) > 0) {
                Z_i <- Z[obs_idx, i]
                F_i <- F_smooth[obs_idx, ]
                P_sum <- sum(P_smooth[1, 1, obs_idx])
                Eff <- sum(F_i^2) + P_sum
                Eyf <- sum(Z_i * F_i)
                Lambda_new[i, 1] <- Eyf / Eff
                yy <- sum(Z_i^2)
                term2 <- 2 * Lambda_new[i, 1] * Eyf
                term3 <- Lambda_new[i, 1]^2 * Eff
                R_new_diag[i] <- max(0.01, (yy - term2 + term3) / sum(obs_idx))
            } else {
                Lambda_new[i, 1] <- Lambda[i, 1]
                R_new_diag[i] <- R[i, i]
            }
        }
        R_new <- diag(R_new_diag)

        F_curr <- F_smooth[2:T_obs, , drop = FALSE]
        F_prev <- F_smooth[1:(T_obs - 1), , drop = FALSE]

        # Estimate mu and A via OLS
        n_obs <- nrow(F_prev)
        denom <- n_obs * sum(F_prev^2) - sum(F_prev)^2

        if (abs(denom) < 1e-10) {
            mu_new <- mu
            A_new <- A
        } else {
            A_new <- (n_obs * sum(F_prev * F_curr) - sum(F_prev) * sum(F_curr)) / denom
            mu_new <- (sum(F_curr) - A_new * sum(F_prev)) / n_obs
        }

        # Enforce stationarity
        if (abs(A_new) >= 0.99) {
            A_new <- 0.99 * sign(A_new)
        }

        res <- F_curr - mu_new - A_new * F_prev
        Q_new <- sum(res^2) / (T_obs - 1)

        f_var <- Q_new / (1 - A_new^2)

        # Safety check
        if (is.na(f_var) || f_var <= 0) {
            f_var <- 1
        }

        Q_new <- Q_new / f_var
        Lambda_new <- Lambda_new * matrix(sqrt(f_var), N, 1)
        mu_new <- mu_new / sqrt(f_var)

        delta <- max(abs(Lambda_new - Lambda))
        Lambda <- Lambda_new
        A <- A_new
        mu <- mu_new
        Q <- Q_new
        R <- R_new

        # Update F0 with new drift
        F0 <- matrix(mu / (1 - A), 1, 1)

        if (delta < tol) break
    }

    ks_final <- kalman_filter_smoother(Z, Lambda, A, mu, Q, R, W, F0, P0)

    # Calculate WARN_hat (Implied Layoffs) - use original scale
    F_factor <- ks_final$F_smooth[, 1]
    warn_hat <- numeric(T_obs)

    if (use_levels) {
        # For levels: reconstruct as mean + sd * loading * factor
        for (t in 1:T_obs) {
            tmp <- sqrt(X_orig_var) * (Lambda[, 1] * F_factor[t])
            warn_hat[t] <- sum(X_orig_mean + tmp, na.rm = TRUE)
        }
    } else {
        # For logs: reconstruct as exp(mean + sd * loading * factor)
        for (t in 1:T_obs) {
            tmp <- sqrt(X_orig_var) * (Lambda[, 1] * F_factor[t])
            warn_hat[t] <- sum(exp(X_orig_mean + tmp))
        }
    }

    return(list(
        factor = F_factor,
        warn_hat = warn_hat,
        mse = ks_final$P_smooth[1, 1, ],
        params = list(A = A, mu = mu, Q = Q, Lambda = Lambda, R = R),
        states = colnames(X)
    ))
}

# Main Processing --------------------------------------------------------------

# Excluded
EXCLUDED_STATES <- c("Texas", "New York")
EXCLUDED_SUPERSECTORS <- c() # Empty for now

message("\n2. Estimating factors by Super-Sector...")

super_sectors <- unique(sa_data$super_sector)
super_sectors <- super_sectors[!super_sectors %in% EXCLUDED_SUPERSECTORS]
results_list <- list()
params_list <- list()

for (ss in super_sectors) {
    message(sprintf("\nProcessing: %s", ss))

    # Prepare data matrix for this super-sector
    ss_data <- sa_data %>%
        filter(super_sector == ss) %>%
        select(date, state, value_sa) %>%
        pivot_wider(names_from = state, values_from = value_sa) %>%
        arrange(date)

    dates <- ss_data$date

    # Apply sparsity filter: Remove states with too many zeros or too few observations
    state_cols <- ss_data %>% select(-date)

    # Calculate zero percentage and observation count for each state
    state_quality <- tibble(
        state = names(state_cols),
        n_obs = colSums(!is.na(state_cols)),
        n_zeros = colSums(state_cols < 1, na.rm = TRUE),
        pct_zeros = 100 * n_zeros / n_obs
    )

    # Filter criteria: <15% zeros AND >=50 observations
    valid_states <- state_quality %>%
        filter(pct_zeros < 15, n_obs >= 50) %>%
        pull(state)

    message(sprintf("  States before filtering: %d", ncol(state_cols)))
    message(sprintf("  States after sparsity filter: %d", length(valid_states)))

    if (length(valid_states) < 5) {
        message("  Skipping: Too few valid states after filtering.")
        next
    }

    X_raw <- ss_data %>%
        select(-date) %>%
        select(all_of(valid_states)) %>%
        select(-any_of(EXCLUDED_STATES)) %>%
        as.matrix()

    if (ncol(X_raw) < 5) {
        message("  Skipping: Too few states.")
        next
    }

    message(sprintf("  Final panel: %d states", ncol(X_raw)))

    # Estimate
    tryCatch(
        {
            # Estimate (using levels, no de-trending to avoid data leakage)
            est <- estimate_single_factor(X_raw, detrend = FALSE, use_levels = TRUE)

            # Store results (dates vector must match number of rows in X_raw)
            results_list[[ss]] <- tibble(
                date = dates, # dates was extracted from ss_data before filtering
                super_sector = ss,
                factor = est$factor,
                warn_hat = est$warn_hat,
                mse = est$mse
            )

            # Store params
            params_list[[ss]] <- tibble(
                super_sector = ss,
                parameter = c("A", "mu", "Q", rep("Lambda", length(est$states))),
                state = c(NA, NA, NA, est$states),
                value = c(est$params$A, est$params$mu, est$params$Q, est$params$Lambda[, 1])
            )

            message(sprintf("  ✓ Factor estimated (A=%.3f, mu=%.4f, Q=%.3f)", est$params$A, est$params$mu, est$params$Q))
        },
        error = function(e) {
            message(sprintf("  ✗ Failed: %s", e$message))
        }
    )
}

# Export Results ---------------------------------------------------------------
message("\n3. Exporting results...")

if (length(results_list) > 0) {
    # Combine factors
    all_factors <- bind_rows(results_list)

    write_csv(all_factors, file.path(OUTPUT_DIR, "warn_industry_factors.csv"))
    message(sprintf("  ✓ %s", file.path(OUTPUT_DIR, "warn_industry_factors.csv")))

    # Save params
    all_params <- bind_rows(params_list)
    write_csv(all_params, file.path(OUTPUT_DIR, "warn_industry_factors_params.csv"))
    message(sprintf("  ✓ %s", file.path(OUTPUT_DIR, "warn_industry_factors_params.csv")))
} else {
    message("  ✗ No factors estimated.")
}

message("\n✓ Industry DFM (Super-Sector) estimation complete!")
