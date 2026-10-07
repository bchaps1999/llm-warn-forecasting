# EXP-028 — Backtransform our common layoff component into WARN-hat

**Status:** completed. **Purpose:** exploratory. **Date:** 2026-10-07. **Owner/reviewer:** primary; independent numerical review requested.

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

Implementation `a9cdda50028438276fe30a8c0f622e8d453e70cf`. Full220tests pass (24.598seconds), including5new reconstruction tests;10hygiene checks pass. Pilot command `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/private/tmp/warn-mpl .venv/bin/python code/run/run_forecasts.py --run_label exp028_pilot --historical --signals output/tables/signals/exp026_historical_final --fred_snapshot 2026-10-07-exp027 --with-hat --test_mode > output/reports/logs/exp028_pilot.log 2>&1`. All24pilot factor fits converge and new VAR roots<1. Pilot evaluation/verifier commands: `.venv/bin/python code/run/evaluate_forecasts.py --run_label exp028_pilot`; `.venv/bin/python code/explore/verify_forecast_run.py --run_label exp028_pilot --output output/reports/exp028_pilot_verification.json`; passed arithmetic/backtransform/nesting checks.

Full command `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/private/tmp/warn-mpl .venv/bin/python code/run/run_forecasts.py --run_label exp028_full --historical --signals output/tables/signals/exp026_historical_final --fred_snapshot 2026-10-07-exp027 --with-hat > output/reports/logs/exp028_full.log 2>&1`. Memory free42percent before run. Plan evaluation/plots: `.venv/bin/python code/run/evaluate_forecasts.py --run_label exp028_full`; `MPLBACKEND=Agg MPLCONFIGDIR=/private/tmp/warn-mpl .venv/bin/python code/run/make_paper_figures.py --run_label exp028_full`; independent `.venv/bin/python code/explore/verify_forecast_run.py --run_label exp028_full --output output/reports/exp028_verification.json`. No new retrieval or paid calls; frozen EXP027 sources/hash lineage reused.

Full run complete:162requested/159matched origins,19344forecasts,972converged factors,2301independently recomputed evaluation rows; all1512VAR roots<1 (max0.998531), no factor failures. Original11076forecast/actual/error rows exactly identical to EXP-027. Outputs in `output/tables/forecasts/exp028_full/`, figures `output/figures/forecasts/exp028_full/`; `output/reports/exp028_results.md` gives all principal results and limitations. Independent reports `exp028_verification.json`, `exp028_original_model_check.json`; saved-row year/K&L diagnostics `exp028_diagnostics.json`, `hat_gain_by_year.csv`, `hat_vs_kl.csv`. Plots inspected visually.

At6months historical hat change reduces flow/direct unemployment RMSPE17.0/21.6percent versus original aggregate;10.8/13.3percent versus matching count-factor change. Historical counts differencing and nonlinear hat both matter. Recent six-month hat-change forecasts slightly worsen all3outcomes; level payroll gains weak. Gains concentrate partly in2009–2010 but unemployment improvements persist descriptively outside those origins. Diagnostic year exclusions/K&L direct ratios are post-result descriptive arithmetic, not new fitted confirmatory tests. No specification automatically adopted or period-selected. Default rate pipeline unchanged.
