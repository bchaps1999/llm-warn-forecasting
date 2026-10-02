# EXP-005 — Fix COVID gap, add K&L + total control, correct tests; rerun forecasts

**Status:** completed (full run); independent review pending before any result enters the paper. **Purpose:** confirmatory (replaces EXP-002 as the basis for the paper). **Date:** 2026-10-02. **Owner/reviewer:** primary agent; independent review before results go into the paper.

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
  - Full: `run_forecasts.py --n_jobs 4 --fred_snapshot 2026-10-02 --run_label 2026-10-02_full` at code `caf5bb9` (later commits change notes only; `git diff caf5bb9 -- code` empty). 164 origins (120 in 2008–17, 44 in 2022-04..2025-11), 39 models; ~14:19–16:36 (2 h 15 min); log `output/reports/logs/2026-10-02_full.log`.
  - `evaluate_forecasts.py --run_label 2026-10-02_full` → `evaluation.csv`; `make_paper_figures.py --run_label 2026-10-02_full` → `output/figures/paper/` (paper text not updated).

## What happened

- Test run: 0 failures of any kind.
- Subsample: 8 seasonal-adjustment failures, 0 DFM/VAR failures. Reproduced 2009-01: Arizona with exactly 12 months of data → singular matrix in `sa_func`. Each failing origin coincides with a state reaching 12 months (AZ 2008-01 start, IN 2008-07, CA 2009-01, MS/VA 2010-07, NC/SC/TN 2012-01, CT 2014-01). Those states are excluded by the 36-month history rule anyway, so the failures do not change the K&L panel. The old code returned the log-transformed series on failure, but it was excluded the same way.
- 2008–17 forecasts vs EXP-002 on the same origins (9,880 forecasts): median |Δ SSUR UR| 0.0008 pp, max 0.215 pp at origin 2009-01. Baseline (no WARN data) also moves by up to 0.075 pp at 2009-01, so FRED revisions since 2025-12 explain part; sector models amplify it at the turning point. Realized UR identical; realized Δ payrolls differ by ≤3k.
- Subsample SSUR, all 28 origins: K&L + T/NT vs K&L ratio 0.97–1.04 at h ≤ 5 (CW p 0.11–0.40) and K&L + T/NT vs KL_Agg 0.98–1.03 (CW p ≥ 0.20). Noisy (n ≈ 28) and not comparable to EXP-002's 165-origin sample; the full run decides.
- DM/HLN returned NaN in some small-sample cells (rectangular long-run variance ≤ 0). Added a Bartlett fallback (unit-tested). Failed-series names now logged in `run_diagnostics.csv`.

### Full run

- Diagnostics: 0 DFM, VAR or model-skip failures. 20 seasonal-adjustment failures, all in states not yet eligible for the K&L panel: 12–13-month histories (LA, AZ, IN, CA, MS, VA, OR, TN, NC, CT, CO, WI) or Illinois at 30–36 calendar months, which is ≤12 months outside the masked window. All are excluded by the 36-month rule, so the panel is unaffected.
- 2008–17 forecasts vs EXP-002 (59,280 forecasts): median |Δ SSUR UR| 0.0007 pp, max 0.215 pp (origin 2009-01), as in the subsample: FRED revisions.
- **SSUR relative RMSPE, all origins** (`*` = lower RMSPE and one-sided CW p < 0.10):

| Comparison | h=1 | h=3 | h=5 | h=9 | h=12 | h=24 |
|---|---|---|---|---|---|---|
| K&L / Baseline | 0.968* | 0.918* | 0.895* | 0.872* | 0.867* | 0.880* |
| KL_Agg / K&L | 0.962* | 0.962* | 0.946* | 0.983* | 1.001 | 1.068 |
| K&L + T/NT / K&L | 0.950* | 0.942* | 0.926* | 0.967* | 0.996 | 1.125 |
| K&L + T/NT / KL_Agg | 0.987* | 0.979* | 0.980* | 0.984 | 0.994 | 1.053 |
| K&L + G/S / KL_Agg | 0.997 | 1.000 | 0.999 | 0.995* | 0.993* | 0.985* |

  Most of the T/NT gain over K&L comes from adding the total CES-weighted aggregate (DEC-005): at h=5, 5.4 of the 7.4% reduction. The T/NT split adds a further ~2% at h=1–6, significant by CW in 2008–17. G/S adds nothing at short horizons. Same pattern for VAR UR. For payrolls, WARN helps vs Baseline; the split adds nothing over KL_Agg.
- **2022+ (44 origins; 29 at h=24):** no WARN model beats Baseline beyond h=1. K&L / Baseline 1.07–1.23 at h=2–24; the split models are worse than KL_Agg at every horizon (1.01–1.03).
  - On identical origins and realized targets (42 origins), the fix alone moves K&L / Baseline from 0.98–1.00 (EXP-002 code) to 1.05–1.16. **The COVID-gap bug was flattering the WARN models after 2022.**
  - By origin year: WARN models help in 2022 (K&L / Baseline 0.94 at h=3, 0.88 at h=9) and hurt in 2023–25 (1.06–1.43). In 2023–25 all models under-predict unemployment and the WARN models more so, which is consistent with a rise in unemployment driven by weak job finding rather than layoffs. EXP-006 tests this.

## Verification and interpretation

- Unit tests (20) pass; hygiene test passes.
- Identical origin sets: 164 for all 39 models.
- Independent recomputation from `forecast_errors.csv`: KL_Agg / K&L SSUR RMSPE at h=5 = 0.9458 (evaluation table: 0.946).
- 2008–17 forecasts reproduce EXP-002 up to FRED revisions (planned check passed).
- **Interpretation (provisional, pending review):** the evidence for a *sectoral composition* effect is weak: a ~2% short-horizon gain of T/NT over K&L + total in 2008–17, none for G/S, and none after 2022. The paper's headline (T/NT beats K&L) mostly reflects adding a second aggregate WARN measure. EXP-002's post-2022 support for WARN was an artefact of the COVID-gap bug. The concentration of the EXP-002 gain in ~10 origins (EXP-003) should be rechecked on these errors. DEC-007 (same-panel benchmark) would make KL_Agg-type comparisons the main test.
- Next: independent review (reviewer subagent recomputing key cells from saved errors); then EXP-006 (flow decomposition); then decide paper framing with the user.
