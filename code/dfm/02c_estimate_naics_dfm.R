# ==============================================================================
# WARN NAICS Industry-Level DFM
# ==============================================================================
#
# This script estimates single-factor DFMs for each NAICS 2-digit industry
# using state-level variation (NSA data).
#
# Input:
# - data/clean/aggregated/warn_state_sector_month.csv (state x industry x month NSA panel)
#
# Output:
# - data/clean/dfm/warn_naics_factors.csv (factor time series for each industry)
# - data/clean/dfm/warn_naics_factors_params.csv (estimated parameters)
#
# ==============================================================================

library(tidyverse)
library(lubridate)

# Configuration ----------------------------------------------------------------
INPUT_FILE <- "data/clean/aggregated/warn_state_sector_month.csv"
OUTPUT_FACTORS <- "data/clean/dfm/warn_naics_factors.csv"
OUTPUT_PARAMS <- "data/clean/dfm/warn_naics_factors_params.csv"

MAX_ITER <- 500
TOLERANCE <- 1e-4
MIN_STATES <- 5 # Minimum number of states required to estimate a factor
MIN_OBS_PER_STATE <- 30 # Minimum observations per state (relaxed from 50)
MAX_ZERO_PCT <- 25 # Maximum % of zeros allowed per state (relaxed from 15)

# Excluded
EXCLUDED_STATES <- c("Texas", "New York")

message("=" %>% rep(80) %>% paste(collapse = ""))
message("WARN NAICS Industry-Level DFM")
message("=" %>% rep(80) %>% paste(collapse = ""))

# ==============================================================================
# DFM Estimation Function
# ==============================================================================

estimate_single_factor <- function(X_raw, max_iter = MAX_ITER, tol = TOLERANCE) {
    # Pre-processing
    X_raw[X_raw < 1] <- NA
    X <- log(X_raw)

    T_obs <- nrow(X)
    N <- ncol(X)

    # Standardize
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

        F_pred <- F0
        P_pred <- P0

        for (t in 1:T_obs) {
            W_t <- W[, , t]
            y <- Z[t, ]
            K <- P_pred %*% t(Lambda) %*% solve(Lambda %*% P_pred %*% t(Lambda) + W_t %*% R %*% W_t + diag(1e-6, N))
            innov <- y - Lambda %*% F_pred
            innov[is.na(innov)] <- 0

            F_filt[t, ] <- F_pred + K %*% innov
            P_filt[, , t] <- P_pred - K %*% Lambda %*% P_pred

            if (t < T_obs) {
                F_pred <- mu + A * F_filt[t, ]
                P_pred <- A * P_filt[, , t] * A + Q
            } else {
                F_filt[t, ] <- F_pred
                P_filt[, , t] <- P_pred
            }
            F_pred <- mu + A * F_filt[t, ]
            P_pred <- A * P_filt[, , t] * A + Q
        }

        F_smooth <- matrix(0, T_obs, 1)
        P_smooth <- array(0, dim = c(1, 1, T_obs))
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

        # M-step: Update Lambda
        num <- matrix(0, N, 1)
        denom <- 0
        for (t in 1:T_obs) {
            W_t <- W[, , t]
            y <- Z[t, ]
            obs_idx <- diag(W_t) == 1
            if (sum(obs_idx) > 0) {
                num[obs_idx, ] <- num[obs_idx, ] + y[obs_idx] * F_smooth[t, ]
                denom <- denom + F_smooth[t, ]^2 + P_smooth[1, 1, t]
            }
        }
        Lambda_new <- num / denom

        # M-step: Update R
        R_new <- matrix(0, N, N)
        for (t in 1:T_obs) {
            W_t <- W[, , t]
            y <- Z[t, ]
            obs_idx <- diag(W_t) == 1
            if (sum(obs_idx) > 0) {
                resid <- y[obs_idx] - Lambda_new[obs_idx, ] * F_smooth[t, ]
                R_new[obs_idx, obs_idx] <- R_new[obs_idx, obs_idx] + diag(resid^2, sum(obs_idx))
            }
        }
        R_new <- R_new / T_obs
        R_new <- diag(pmax(diag(R_new), 1e-6))

        # M-step: Update A, mu, Q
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

    # Calculate WARN_hat (Implied Layoffs)
    F_factor <- ks_final$F_smooth[, 1]
    warn_hat <- matrix(0, T_obs, N)
    for (t in 1:T_obs) {
        for (i in 1:N) {
            if (!is.na(X[t, i])) {
                z_hat <- Lambda[i, 1] * F_factor[t]
                warn_hat[t, i] <- exp(z_hat * sqrt(X_var[i]) + X_mean[i])
            }
        }
    }
    colnames(warn_hat) <- colnames(X)

    return(list(
        factor = F_factor,
        warn_hat = warn_hat,
        mse = ks_final$P_smooth[1, 1, ],
        params = list(A = A, mu = mu, Q = Q, Lambda = Lambda, R = R),
        states = colnames(X),
        loading_sd = sd(Lambda[, 1], na.rm = TRUE),
        loading_max = max(abs(Lambda[, 1]), na.rm = TRUE)
    ))
}

# ==============================================================================
# Main Estimation
# ==============================================================================

message("\n1. Loading data...")
state_industry_data <- read_csv(INPUT_FILE, show_col_types = FALSE)

message(sprintf("  Loaded %s rows", format(nrow(state_industry_data), big.mark = ",")))

# Get unique industries
industries <- sort(unique(state_industry_data$sector))
industries <- industries[industries != "Unknown"] # Exclude Unknown category

message(sprintf("  %d industries found (excluding 'Unknown')", length(industries)))

message("\n2. Estimating factors by Industry...")

factors_list <- list()
warn_hat_list <- list()
params_list <- list()
success_count <- 0
fail_count <- 0

for (ind in industries) {
    message(sprintf("\nProcessing: %s", ind))

    tryCatch(
        {
            # Prepare data matrix for this industry
            ind_data <- state_industry_data %>%
                filter(sector == ind) %>%
                select(month, state, layoffs_announced) %>%
                pivot_wider(names_from = state, values_from = layoffs_announced) %>%
                arrange(month)

            dates <- ind_data$month

            # Apply sparsity filter: Remove states with too many zeros or too few observations
            state_cols <- ind_data %>% select(-month)

            # Calculate zero percentage and observation count for each state
            state_quality <- tibble(
                state = names(state_cols),
                n_obs = colSums(!is.na(state_cols)),
                n_zeros = colSums(state_cols < 1, na.rm = TRUE),
                pct_zeros = 100 * n_zeros / n_obs
            )

            # Filter criteria: <MAX_ZERO_PCT% zeros AND >=MIN_OBS_PER_STATE observations
            valid_states <- state_quality %>%
                filter(pct_zeros < MAX_ZERO_PCT, n_obs >= MIN_OBS_PER_STATE) %>%
                pull(state)

            message(sprintf("  States before filtering: %d", ncol(state_cols)))
            message(sprintf("  States after sparsity filter: %d", length(valid_states)))

            if (length(valid_states) < MIN_STATES) {
                message(sprintf("  Skipping: Too few valid states (need >= %d).", MIN_STATES))
                fail_count <- fail_count + 1
                next
            }

            X_raw <- ind_data %>%
                select(-month) %>%
                select(all_of(valid_states)) %>%
                select(-any_of(EXCLUDED_STATES)) %>%
                as.matrix()

            if (ncol(X_raw) < MIN_STATES) {
                message(sprintf("  Skipping: Too few states after exclusions."))
                fail_count <- fail_count + 1
                next
            }

            message(sprintf("  Final panel: %d states", ncol(X_raw)))

            # Estimate
            est <- estimate_single_factor(X_raw)

            # Check if factor is degenerate (near-zero loadings)
            if (est$loading_max < 1e-4) {
                message(sprintf("  Skipping: Degenerate factor (max loading = %.2e)", est$loading_max))
                fail_count <- fail_count + 1
                next
            }

            # Store factor
            factors_list[[ind]] <- tibble(
                industry = ind,
                month = dates,
                factor = est$factor,
                mse = est$mse
            )

            # Store warn_hat
            warn_hat_long <- est$warn_hat %>%
                as_tibble() %>%
                mutate(month = dates, industry = ind) %>%
                pivot_longer(cols = -c(month, industry), names_to = "state", values_to = "warn_hat")

            warn_hat_list[[ind]] <- warn_hat_long

            # Store params
            params_list[[ind]] <- tibble(
                industry = ind,
                parameter = c("A", "mu", "Q", rep("Lambda", length(est$states))),
                state = c(NA, NA, NA, est$states),
                value = c(est$params$A, est$params$mu, est$params$Q, est$params$Lambda[, 1])
            )

            message(sprintf(
                "  ✓ Factor estimated (A=%.3f, mu=%.4f, Q=%.3f, max|λ|=%.3f)",
                est$params$A, est$params$mu, est$params$Q, est$loading_max
            ))
            success_count <- success_count + 1
        },
        error = function(e) {
            message(sprintf("  ✗ Failed: %s", e$message))
            fail_count <<- fail_count + 1
        }
    )
}

message(sprintf("\n\nSummary: %d successful, %d failed/skipped", success_count, fail_count))

# Combine results
if (length(factors_list) > 0) {
    factors_df <- bind_rows(factors_list)
    warn_hat_df <- bind_rows(warn_hat_list)
    params_df <- bind_rows(params_list)

    message("\n3. Exporting results...")

    # Export factors (including warn_hat)
    factors_with_hat <- factors_df %>%
        left_join(
            warn_hat_df %>%
                group_by(industry, month) %>%
                summarize(warn_hat_sum = sum(warn_hat, na.rm = TRUE), .groups = "drop"),
            by = c("industry", "month")
        )

    write_csv(factors_with_hat, OUTPUT_FACTORS)
    message(sprintf("  ✓ %s", OUTPUT_FACTORS))

    # Export parameters
    write_csv(params_df, OUTPUT_PARAMS)
    message(sprintf("  ✓ %s", OUTPUT_PARAMS))

    message(sprintf("\n✓ NAICS Industry DFM estimation complete! (%d industries)", success_count))
} else {
    message("\n✗ No industries successfully estimated.")
}
