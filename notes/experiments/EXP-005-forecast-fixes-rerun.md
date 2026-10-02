# EXP-005 — Fix COVID gap, add K&L + total control, correct tests; rerun forecasts

**Status:** planned. **Purpose:** confirmatory (replaces EXP-002 as the basis for the paper). **Date:** 2026-10-02. **Owner/reviewer:** primary agent; independent review before results go into the paper.

## Question and plan

Do the EXP-002 conclusions survive (a) correct treatment of the 2020–21 exclusion, (b) a K&L + total-aggregate control (DEC-005) and (c) corrected forecast-comparison tests (DEC-004)?

Changes (decisions DEC-002, DEC-004, DEC-005):
1. **COVID handling.** Keep the full calendar. WARN inputs for 2020-01..2021-12 are set to zero, which the seasonal and DFM code treat as missing, so SA and Kalman estimation skip them without shifting the calendar. Macro flows and differences are computed on the full calendar. A VAR row for month t enters estimation only if t, t−1, t−2 and the level at t−3 all lie outside 2020-01..2021-12, i.e. t ≤ 2019-12 or t ≥ 2022-04. VAR(2) with constant estimated by equation-wise OLS on those rows (replaces `statsmodels.VAR`, which requires contiguous rows).
2. **Control model** `KL_Agg` = baseline + Δ K&L WARN_hat + Δ total CES-weighted aggregate.
3. **Diagnostics.** Per vintage, record counts of failed seasonal adjustments, failed DFMs and failed VARs (previously silent). Seasonal adjustment no longer mutates its input.
4. **Inputs frozen per run.** FRED pull saved to `data/raw/fred/<date>/`; outputs written to `output/tables/forecasts/<run label>/` so EXP-002 outputs stay intact.
5. **Evaluation** (`code/run/evaluate_forecasts.py`, library `code/lib/forecast_tests.py`): for each outcome (SSUR UR, VAR UR, Δ payrolls) separately, horizon and period (all, 2008–17, 2022+): RMSPE ratios, one-sided Clark–West for nested pairs and one-sided DM/HLN, both with HAC lags = h (a horizon-h forecast is h+1 steps ahead). Pairs: each model vs Baseline; WARN-augmented models vs K&L; split models vs `KL_Agg`. Report the number of specifications searched.

Checks planned before seeing results:
- Unit tests: OLS VAR equals `statsmodels.VAR` forecasts on a contiguous fixture; masked rows are excluded; CW and DM functions match hand calculations on a small fixture; sign convention (positive = model better).
- 2008–17 origins never touch COVID, so their forecasts should match EXP-002 up to FRED revisions and the library change. Report the max absolute difference in forecasts for 2008–17.
- Every model has the same origin set; report diagnostics counts (expect zero failures, or explain).
- Recompute one headline ratio and one CW p-value from saved errors independently.
- `--subsample` run first; then full run (memory check first, background, log to `output/reports/logs/`).

## Exact inputs and execution

(to be filled after the runs)

## What happened

## Verification and interpretation
