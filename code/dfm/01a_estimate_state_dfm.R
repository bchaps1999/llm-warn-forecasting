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

# Configuration ----------------------------------------------------------------
INPUT_FILE <- "data/clean/aggregated/warn_sa_series.csv"
OUTPUT_DIR <- "data/clean/dfm"
MAX_ITER <- 500
TOLERANCE <- 1e-5

# States to exclude (K&L methodology: small states or too many zeros)
EXCLUDED_STATES <- c(
  "Alaska", "Idaho", "Kentucky", "North Dakota", "New Mexico",
  "Oklahoma", "Rhode Island", "Utah", "West Virginia"
)

message("=" %>% rep(80) %>% paste(collapse = ""))
message("WARN State-Level DFM (K&L Methodology)")
message("=" %>% rep(80) %>% paste(collapse = ""))

# Create output directory
if (!dir.exists(OUTPUT_DIR)) {
  dir.create(OUTPUT_DIR, recursive = TRUE)
}

# Load Data --------------------------------------------------------------------
message("\n1. Loading data...")

sa_data <- read_csv(INPUT_FILE, show_col_types = FALSE) %>%
  filter(series_type == "State")

message(sprintf(
  "  Loaded %d observations for %d states",
  nrow(sa_data), n_distinct(sa_data$series_id)
))

# Prepare data matrix ----------------------------------------------------------
message("\n2. Preparing data matrix...")

# Pivot to wide format
data_wide <- sa_data %>%
  select(date, series_id, value_sa) %>%
  pivot_wider(names_from = series_id, values_from = value_sa) %>%
  arrange(date)

dates <- data_wide$date

X_raw <- data_wide %>%
  select(-date) %>%
  select(-any_of(EXCLUDED_STATES)) %>% # Exclude small states
  as.matrix()

message(sprintf("  Data matrix: %d months x %d states", nrow(X_raw), ncol(X_raw)))
message(sprintf("  Excluded states: %s", paste(EXCLUDED_STATES, collapse = ", ")))

# Set zeros and small values to NA (K&L methodology)
X_raw[X_raw < 1] <- NA

# Take logs (K&L methodology)
X <- log(X_raw)

message(sprintf(
  "  Observations after filtering: %d (%.1f%%)",
  sum(!is.na(X)),
  100 * sum(!is.na(X)) / length(X)
))

# Standardize data -------------------------------------------------------------
message("\n3. Standardizing data...")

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

message(sprintf("  Standardized %d states", N))

# Initialize parameters via PCA ------------------------------------------------
message("\n4. Initializing parameters via PCA...")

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
check <- check - mean(check)
if (sum(check * F_init) < 0) {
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

message(sprintf("  Initial AR(1) coefficient: %.3f", A_init))
message(sprintf("  Initial Q: %.4f", Q_init))

# Kalman Filter and Smoother ---------------------------------------------------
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

# EM Algorithm -----------------------------------------------------------------
message("\n5. Running EM algorithm...")

Lambda <- Lambda_init
A <- A_init
Q <- Q_init
R <- R_init
F0 <- matrix(0, 1, 1)
P0 <- matrix(Q / (1 - A^2), 1, 1)

log_likes <- numeric(MAX_ITER)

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

  res <- F_curr - A_new * F_prev
  Q_new <- sum(res^2) / (T_obs - 1)

  # Normalize factor to have variance = 1
  f_var <- Q_new / (1 - A_new^2)
  Q_new <- Q_new / f_var
  Lambda_new <- Lambda_new * matrix(sqrt(f_var), N, 1)

  # Check convergence
  delta <- max(abs(Lambda_new - Lambda))

  Lambda <- Lambda_new
  A <- A_new
  Q <- Q_new
  R <- R_new

  if (iter %% 50 == 0) {
    message(sprintf("  Iteration %d: delta = %.6f", iter, delta))
  }

  if (delta < TOLERANCE) {
    message(sprintf("  ✓ Converged at iteration %d (delta = %.2e)", iter, delta))
    break
  }
}

if (delta >= TOLERANCE) {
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
message("\n6. Converting factor to layoff levels...")

# WARN_hat = sum over states of exp(mean + sd * loading * factor)
warn_hat <- numeric(T_obs)
for (t in 1:T_obs) {
  tmp <- sqrt(X_var) * (Lambda[, 1] * F_factor[t])
  warn_hat[t] <- sum(exp(X_mean + tmp))
}

message(sprintf(
  "  Average implied layoffs: %s",
  format(round(mean(warn_hat)), big.mark = ",")
))

# Export Results ---------------------------------------------------------------
message("\n7. Exporting results...")

# Main results
df_results <- tibble(
  date = dates,
  warn_factor = F_factor,
  warn_hat = warn_hat,
  mse = P_factor # MSE is the smoothed variance
)

write_csv(df_results, file.path(OUTPUT_DIR, "warn_state_factor.csv"))
message(sprintf("  ✓ %s", file.path(OUTPUT_DIR, "warn_state_factor.csv")))

# Model parameters
df_params <- tibble(
  parameter = c("A", "Q", rep("Lambda", N), rep("R_diag", N)),
  value = c(A, Q, Lambda[, 1], diag(R)),
  state = c(
    NA, NA, colnames(X_raw)[!colnames(X_raw) %in% EXCLUDED_STATES],
    colnames(X_raw)[!colnames(X_raw) %in% EXCLUDED_STATES]
  )
)

write_csv(
  df_params,
  file.path(OUTPUT_DIR, "warn_state_factor_params.csv")
)
message(sprintf("  ✓ %s", file.path(OUTPUT_DIR, "warn_state_factor_params.csv")))

# Summary ----------------------------------------------------------------------
message("\n" %>% paste(rep("=", 80), collapse = ""))
message("SUMMARY")
message("=" %>% rep(80) %>% paste(collapse = ""))
message(sprintf("States included: %d", N))
message(sprintf("Time periods: %d", T_obs))
message(sprintf("Date range: %s to %s", min(dates), max(dates)))
message(sprintf("\nModel Parameters:"))
message(sprintf("  AR(1) coefficient (A): %.4f", A))
message(sprintf("  State variance (Q): %.4f", Q))
message(sprintf("  Factor persistence: %.2f%%", 100 * A))
message(sprintf("\nFactor Statistics:"))
message(sprintf("  Mean: %.4f", mean(F_factor)))
message(sprintf("  SD: %.4f", sd(F_factor)))
message(sprintf("  Min: %.4f", min(F_factor)))
message(sprintf("  Max: %.4f", max(F_factor)))
message(sprintf("\nWARN_hat Statistics:"))
message(sprintf("  Mean: %s", format(round(mean(warn_hat)), big.mark = ",")))
message(sprintf("  SD: %s", format(round(sd(warn_hat)), big.mark = ",")))
message(sprintf("  Min: %s", format(round(min(warn_hat)), big.mark = ",")))
message(sprintf("  Max: %s", format(round(max(warn_hat)), big.mark = ",")))

message("\n✓ State DFM estimation complete!")
