# EXP-005 — Fix COVID gap, add K&L + total control, correct tests; rerun forecasts

**Status:** running (full run). **Purpose:** confirmatory (replaces EXP-002 as the basis for the paper). **Date:** 2026-10-02. **Owner/reviewer:** primary agent; independent review before results go into the paper.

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

- Code: `2ab3e9d` (fixes) for the test and subsample runs; full run at the commit that adds failed-series logging and the DM fallback (see below).
- Inputs: `data/derived/aggregate/` as restored from `c68dfdb` (EXP-004); FRED snapshot `data/raw/fred/2026-10-02/fred_monthly.csv`, retrieved 2026-10-02T14:01:36, SHA-256 `46cd89ae6c3b95949de00ae06c154cd966d5c34d93dfa69f05f1ad6877956920`, data through 2026-09.
- Environment: fresh `.venv` from `requirements.txt` (EXP-004).
- Commands:
  - `run_forecasts.py --test_mode --n_jobs 2` → `output/tables/forecasts/2026-10-02_test/` (7 origins, 2009; 68 s; log `output/reports/logs/2026-10-02_test.log`)
  - `run_forecasts.py --subsample --n_jobs 4 --fred_snapshot 2026-10-02 --run_label 2026-10-02_subsample` (28 origins: 20 in 2008–17, 8 in 2022-04..2025-10; ~15 min)
  - `evaluate_forecasts.py --run_label 2026-10-02_subsample`

## What happened

- Test run: 0 failures of any kind.
- Subsample: 8 seasonal-adjustment failures, 0 DFM/VAR failures. Reproduced 2009-01: Arizona with exactly 12 months of data → singular matrix in `sa_func`. Each failing origin coincides with a state reaching 12 months (AZ 2008-01 start, IN 2008-07, CA 2009-01, MS/VA 2010-07, NC/SC/TN 2012-01, CT 2014-01). Those states are excluded by the 36-month history rule anyway, so the failures do not change the K&L panel. The old code returned the log-transformed series on failure, but it was excluded the same way.
- 2008–17 forecasts vs EXP-002 on the same origins (9,880 forecasts): median |Δ SSUR UR| 0.0008 pp, max 0.215 pp at origin 2009-01. Baseline (no WARN data) also moves by up to 0.075 pp at 2009-01, so FRED revisions since 2025-12 explain part; sector models amplify it at the turning point. Realized UR identical; realized Δ payrolls differ by ≤3k.
- Subsample SSUR, all 28 origins: K&L + T/NT vs K&L ratio 0.97–1.04 at h ≤ 5 (CW p 0.11–0.40) and K&L + T/NT vs KL_Agg 0.98–1.03 (CW p ≥ 0.20). Noisy (n ≈ 28) and not comparable to EXP-002's 165-origin sample; the full run decides.
- DM/HLN returned NaN in some small-sample cells (rectangular long-run variance ≤ 0). Added a Bartlett fallback (unit-tested). Failed-series names now logged in `run_diagnostics.csv`.

## Verification and interpretation
