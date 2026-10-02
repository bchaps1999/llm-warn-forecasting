# EXP-002 — Pseudo-real-time forecasting exercise (outputs of 2025-12-12)

**Status:** superseded once the EXP-003 fixes are rerun (retrospective backfill, 2026-10-02). **Purpose:** confirmatory (paper results). **Date of run:** 2025-12-12. **Owner/reviewer:** user; backfilled by primary agent.

## Question and plan

Do sector WARN indicators improve unemployment and payroll forecasts beyond K&L's aggregate WARN factor? At each origin T (monthly, 2008-01..2017-12 and 2022-01..2025-11), data through T−1 are used to: seasonally adjust each state and sector series; estimate the K&L state DFM and four sector DFMs; fit 38 VAR(2) specifications; forecast h = 0..9, 12, 18, 24. COVID months 2020–21 are dropped from training. RMSPE ratios vs a no-WARN baseline; DM tests with HLN correction.

## Exact inputs and execution

- Code: `code/analysis/forecasting_exercise.py` as committed in `c68dfdb` (snapshot of the then-uncommitted working tree; the exact file that ran on 2025-12-12 is presumed to be this one).
- Inputs: `results/build/aggregate/warn_state_month.csv`, `warn_sector_month.csv`, `warn_state_sector_month.csv`; FRED UNRATE, UEMPLT5, CLF16OV, USPRIV, ICSA (current vintage on the run date).
- Outputs: `results/analysis/forecasts/forecast_errors.csv`, `metrics.csv`, `table4_replication.csv`; figures from `generate_paper_figures.py` in `results/analysis/figures/paper/`.

## What happened

- 167 origins (120 + 47) for every one of 38 models.
- SSUR relative RMSPE, mean improvement over baseline h=0–6: K&L + T/NT 12.0%, K&L 7.3% (4.7 pp). h=5: 0.826 vs 0.888.
- By period: 2008–17 K&L + T/NT 0.814 vs K&L 0.885 at h=5; 2022–25 0.936 vs 0.924 (no gain).
- `Agg` and `Agg_Tradable_NonTradable` without K&L: 1.00–1.04 of baseline at all horizons.

## Verification and interpretation

- EXP-003 reproduced the headline numbers and p-values from the saved errors.
- Known defects (EXP-003): COVID rows dropped before differencing and VAR lags (d_uspriv Jan-2022 = −1,111k, ~16 SD); significance stars use SSUR p-values on all panels, are two-sided, and use one HAC lag too few; no K&L + total-aggregate control; best model chosen from 38 on the evaluation sample.
- Not a valid basis for the paper's claims until rerun with fixes (planned EXP-005).
