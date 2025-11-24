# ==============================================================================
# WARN State-Level Dynamic Factor Model (K&L Replication)
# ==============================================================================
#
# This script replicates the DFM methodology from Krolikowski & Lunsford (2023)
# "Advance Layoff Notices and Aggregate Job Loss" (JAE).
#
# Methodology:
# - Single factor extracted from state-level SA WARN layoff counts
# - Factor follows AR(1) process
# - EM algorithm with Kalman filter/smoother
# - Missing data handled via selection matrices
# - Factor normalized to have variance = 1
#
# ==============================================================================

library(tidyverse)
library(lubridate)

# Kalman Filter and Smoother Function
kalman_filter_smoother <- function(Z, Lambda, A, Q, R, W, F0, P0) {
  T_obs <- nrow(Z)
  N <- ncol(Z)

  # Storage
  F_filt <- matrix(0, T_obs, 1)
  P_filt <- array(0, dim = c(1, 1, T_obs))
  F_smooth <- matrix(0, T_obs, 1)
  P_smooth <- array(0, dim = c(1, 1, T_obs))

  # Forward pass (filter)
  F_pred <- F0
  P_pred <- P0

  for (t in 1:T_obs) {
    # Observed states for this time period
    W_t <- W[, , t]
    obs_idx <- diag(W_t) == 1

    if (sum(obs_idx) > 0) {
      # Measurement equation for observed states
      Lambda_obs <- Lambda[obs_idx, , drop = FALSE]
      R_obs <- R[obs_idx, obs_idx, drop = FALSE]
      Z_obs <- Z[t, obs_idx]

      # Kalman gain
      S <- Lambda_obs %*% P_pred %*% t(Lambda_obs) + R_obs
      K <- P_pred %*% t(Lambda_obs) %*% solve(S)

      # Update
      F_filt[t, ] <- F_pred + K %*% (Z_obs - Lambda_obs %*% F_pred)
      P_filt[, , t] <- (1 - K %*% Lambda_obs) %*% P_pred
    } else {
      # No observations
      F_filt[t, ] <- F_pred
      P_filt[, , t] <- P_pred
    }

    # Predict next period
    F_pred <- A * F_filt[t, ]
    P_pred <- A * P_filt[, , t] * A + Q
  }

  # Backward pass (smoother)
  F_smooth[T_obs, ] <- F_filt[T_obs, ]
  P_smooth[, , T_obs] <- P_filt[, , T_obs]

  for (t in (T_obs - 1):1) {
    P_pred_next <- A * P_filt[, , t] * A + Q
    J <- P_filt[, , t] * A / P_pred_next

    F_smooth[t, ] <- F_filt[t, ] + J * (F_smooth[t + 1, ] - A * F_filt[t, ])
    P_smooth[, , t] <- P_filt[, , t] + J * (P_smooth[, , t + 1] - P_pred_next) * J
  }

  return(list(F_smooth = F_smooth, P_smooth = P_smooth, F_filt = F_filt, P_filt = P_filt))
}

# Main Estimation Function
estimate_state_dfm <- function(sa_data, verbose = TRUE) {
  # Configuration
  MAX_ITER <- 500
  TOLERANCE <- 1e-5

  # States to exclude (K&L methodology: small states or too many zeros)
  EXCLUDED_STATES <- c(
    "Alaska", "Idaho", "Kentucky", "North Dakota", "New Mexico",
    "Oklahoma", "Rhode Island", "Utah", "West Virginia"
  )

  if (verbose) {
    message("=" %>% rep(80) %>% paste(collapse = ""))
    message("WARN State-Level DFM (K&L Methodology)")
    message("=" %>% rep(80) %>% paste(collapse = ""))
  }

  # Prepare data matrix ----------------------------------------------------------
  if (verbose) message("\n1. Preparing data matrix...")

  # Pivot to wide format
  data_wide <- sa_data %>%
    filter(series_type == "State") %>%
    dplyr::select(date, series_id, value_sa) %>%
    pivot_wider(names_from = series_id, values_from = value_sa) %>%
    arrange(date)

  dates <- data_wide$date

  X_raw <- data_wide %>%
    dplyr::select(-date) %>%
    dplyr::select(-any_of(EXCLUDED_STATES)) %>% # Exclude small states
    as.matrix()

  # Set zeros and small values to NA (K&L methodology)
  X_raw[X_raw < 1] <- NA

  # Take logs (K&L methodology)
  X <- log(X_raw)

  if (verbose) {
    message(sprintf(
      "  Observations after filtering: %d (%.1f%%)",
      sum(!is.na(X)),
      100 * sum(!is.na(X)) / length(X)
    ))
  }

  # Standardize data -------------------------------------------------------------
  if (verbose) message("\n2. Standardizing data...")

  T_obs <- nrow(X)
  N <- ncol(X)

  # Calculate means and variances
  X_mean <- apply(X, 2, mean, na.rm = TRUE)
  X_var <- apply(X, 2, var, na.rm = TRUE)

  # Standardize: de-mean and unit variance
  Z <- matrix(0, T_obs, N)
  for (i in 1:N) {
    obs_idx <- !is.na(X[, i])
    Z[obs_idx, i] <- (X[obs_idx, i] - X_mean[i]) / sqrt(X_var[i])
  }

  # Create selection matrices for missing data
  W <- array(0, dim = c(N, N, T_obs))
  for (t in 1:T_obs) {
    W[, , t] <- diag(as.numeric(!is.na(X[t, ])))
  }

  if (verbose) message(sprintf("  Standardized %d states", N))

  # Initialize parameters via PCA ------------------------------------------------
  if (verbose) message("\n3. Initializing parameters via PCA...")

  # PCA on standardized data (set NAs to 0 for PCA)
  Z_fill <- Z
  Z_fill[is.na(Z_fill)] <- 0

  S <- (t(Z_fill) %*% Z_fill) / T_obs
  eig <- eigen(S)

  # Extract first principal component
  F_init <- (Z_fill %*% eig$vectors[, 1]) / sqrt(eig$values[1])
  Lambda_init <- matrix(eig$vectors[, 1] * sqrt(eig$values[1]), ncol = 1)

  # Ensure factor is positively correlated with average data
  check <- rowMeans(Z, na.rm = TRUE)
  check <- check - mean(check, na.rm = TRUE)
  corr_check <- sum(check * F_init, na.rm = TRUE)
  if (!is.na(corr_check) && corr_check < 0) {
    F_init <- -F_init
    Lambda_init <- -Lambda_init
  }

  # Estimate AR(1) coefficient for factor
  F_lagged <- F_init[1:(T_obs - 1)]
  F_current <- F_init[2:T_obs]
  A_init <- sum(F_lagged * F_current) / sum(F_lagged^2)

  # Variance of AR innovation
  u <- F_current - A_init * F_lagged
  Q_init <- var(u)

  # Compute variance of factor
  f_var <- Q_init / (1 - A_init^2)

  # Normalize so factor has variance = 1
  Q_init <- Q_init / f_var
  Lambda_init <- Lambda_init * sqrt(f_var)
  F_init <- F_init / sqrt(f_var)

  # Measurement error variances
  E <- Z - F_init %*% t(Lambda_init)
  R_init <- diag(apply(E, 2, var, na.rm = TRUE))

  if (verbose) {
    message(sprintf("  Initial AR(1) coefficient: %.3f", A_init))
    message(sprintf("  Initial Q: %.4f", Q_init))
  }

  # EM Algorithm -----------------------------------------------------------------
  if (verbose) message("\n4. Running EM algorithm...")

  Lambda <- Lambda_init
  A <- A_init
  Q <- Q_init
  R <- R_init
  F0 <- matrix(0, 1, 1)
  P0 <- matrix(Q / (1 - A^2), 1, 1)

  delta <- 1.0

  for (iter in 1:MAX_ITER) {
    # E-step: Kalman filter and smoother
    ks <- kalman_filter_smoother(Z, Lambda, A, Q, R, W, F0, P0)
    F_smooth <- ks$F_smooth
    P_smooth <- ks$P_smooth

    # M-step: Update parameters

    # Update Lambda and R
    Lambda_new <- matrix(0, N, 1)
    R_new_diag <- numeric(N)

    for (i in 1:N) {
      obs_idx <- !is.na(Z[, i])
      if (sum(obs_idx) > 0) {
        Z_i <- Z[obs_idx, i]
        F_i <- F_smooth[obs_idx, ]

        # Sum of P matrices for observed times
        P_sum <- sum(P_smooth[1, 1, obs_idx])

        # Sufficient statistics
        Eff <- sum(F_i^2) + P_sum
        Eyf <- sum(Z_i * F_i)

        Lambda_new[i, 1] <- Eyf / Eff

        # Residual variance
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

    # Update A and Q
    F_curr <- F_smooth[2:T_obs, , drop = FALSE]
    F_prev <- F_smooth[1:(T_obs - 1), , drop = FALSE]

    A_new <- sum(F_prev * F_curr) / sum(F_prev^2)

    # Constrain AR coefficient to ensure stationarity
    # Common practice when data is limited/noisy
    if (abs(A_new) >= 0.99) {
      A_new <- sign(A_new) * 0.99
      if (verbose && iter <= 10) message(sprintf("  [INFO] AR coefficient constrained to %.3f for stationarity", A_new))
    }

    res <- F_curr - A_new * F_prev
    Q_new <- sum(res^2) / (T_obs - 1)

    # Check Q is positive
    if (Q_new <= 0) {
      if (verbose) message(sprintf("  ✗ Invalid Q (Q=%.3f) at iteration %d", Q_new, iter))
      return(NULL)
    }

    f_var <- Q_new / (1 - A_new^2)
    if (f_var <= 0 || is.na(f_var)) {
      if (verbose) message(sprintf("  ✗ Invalid factor variance (f_var=%.3f) at iteration %d", f_var, iter))
      return(NULL)
    }

    Q_new <- Q_new / f_var
    Lambda_new <- Lambda_new * matrix(sqrt(f_var), N, 1)

    # Check convergence
    delta <- max(abs(Lambda_new - Lambda), na.rm = TRUE)

    # Check for numerical issues
    if (is.na(delta) || is.infinite(delta) || any(is.na(Lambda_new)) || any(is.na(R_new))) {
      if (verbose) message(sprintf("  ✗ Numerical instability detected at iteration %d", iter))
      return(NULL)
    }

    Lambda <- Lambda_new
    A <- A_new
    Q <- Q_new
    R <- R_new

    if (verbose && iter %% 50 == 0) {
      message(sprintf("  Iteration %d: delta = %.6f", iter, delta))
    }

    if (delta < TOLERANCE) {
      if (verbose) message(sprintf("  ✓ Converged at iteration %d (delta = %.2e)", iter, delta))
      break
    }
  }

  if (verbose && delta >= TOLERANCE) {
    message(sprintf(
      "  ✗ Did not converge after %d iterations (delta = %.6f)",
      MAX_ITER, delta
    ))
  }

  # Final smoothed factor
  ks_final <- kalman_filter_smoother(Z, Lambda, A, Q, R, W, F0, P0)
  F_factor <- ks_final$F_smooth[, 1]
  P_factor <- ks_final$P_smooth[1, 1, ]

  # Convert factor back to layoff levels (WARN_hat) -----------------------------
  if (verbose) message("\n5. Converting factor to layoff levels...")

  # WARN_hat = sum over states of exp(mean + sd * loading * factor)
  warn_hat <- numeric(T_obs)
  for (t in 1:T_obs) {
    tmp <- sqrt(X_var) * (Lambda[, 1] * F_factor[t])
    warn_hat[t] <- sum(exp(X_mean + tmp))
  }

  if (verbose) {
    message(sprintf(
      "  Average implied layoffs: %s",
      format(round(mean(warn_hat)), big.mark = ",")
    ))
    message("\n✓ State DFM estimation complete!")
  }

  # Return results
  df_results <- tibble(
    date = dates,
    factor = F_factor,
    warn_hat = warn_hat,
    mse = P_factor
  )

  return(list(
    results = df_results,
    params = list(A = A, Q = Q, Lambda = Lambda, R = R)
  ))
}

# Execution block (only if run as script)
if (sys.nframe() == 0) {
  INPUT_FILE <- "results/build/aggregate/warn_sa_series.csv"
  OUTPUT_DIR <- "results/dfm"

  if (!dir.exists(OUTPUT_DIR)) {
    dir.create(OUTPUT_DIR, recursive = TRUE)
  }

  message("Running DFM estimation from script...")
  sa_data <- read_csv(INPUT_FILE, show_col_types = FALSE)
  results <- estimate_state_dfm(sa_data, verbose = TRUE)

  write_csv(results$results, file.path(OUTPUT_DIR, "warn_state_factor.csv"))
  message("Done.")
}
