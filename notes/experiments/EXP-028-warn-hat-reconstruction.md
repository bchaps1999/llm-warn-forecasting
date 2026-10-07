# EXP-028 — Backtransform our common layoff component into WARN-hat

**Status:** planned. **Purpose:** exploratory. **Date:** 2026-10-07. **Owner/reviewer:** primary; independent numerical review requested.

## Question and plan

Does a K&L-like count-scale common component improve forecasts versus our existing rate factor? A simple affine rescaling of the rate factor cannot change unrestricted OLS VAR forecasts. Instead fit a log-positive worker-count factor on exactly the origin-rebuilt Aggregate support, remove observed log calendar effects using prior data, then reconstruct sum_s exp(mean_s+sd_s*loading_s*F_t). This is a seasonally adjusted common-component index, not an unbiased conditional expectation: no Jensen/posterior-variance correction. Fix informative state membership within each origin, reconstruct missing histories explicitly as model estimates, and never insert later state activity/parameters. Zero counts remain missing for the log factor; no log1p adjustment. Expected sector allocations may be fractional; positive counts qualify. This adapts K&L without replacing our data or current source/coverage rules.

Freeze same162origins/13horizons/137-month input windows as EXP-027, archived K&L benchmarks and all original models. Add four diagnostic predictors: log-count factor level/change and reconstructed hat level/change. These isolate nonlinear backtransform from differencing within the new count model; comparisons to the original factor also change normalization/log transform. No specification selection or paid calls. Reuse unchanged existing origin factors/checkpoints only with verified EXP027 configuration/source hashes; fit only the additional count factor if feasible.

Planned checks: hand backtransform; factor sign invariance; fixed membership; no seasonal restoration; nonfinite overflow rejected; COVID calendar difference boundary masks; no lookahead; affine level predictor invariance; matched origins and nested/non-nested tests; baseline/original predictions unchanged; all new predictions/error metrics independently recomputed; pilot plus memory check and one serial full job; plots and all null findings. Keep previous outputs immutable.

## Exact inputs and execution

EXP-027 configuration/source hashes and frozen macro snapshot. Commands, code revision and outputs recorded after execution.

## What happened

Architect delegation failed at the session agent thread limit. Primary implements; existing independent arithmetic verifier extended to reconstruct each saved hat from state parameters. Refit original models instead of checkpoint reuse to allow direct equality checks against EXP-027.

## Verification and interpretation

Pending.
