# Verification record

Execution evidence for checks. A check listed here ran; anything else is unverified.

## 2026-10-02 (EXP-003 audit, from saved outputs at `c68dfdb`)

| Check | Outcome | Scope |
|---|---|---|
| Recompute SSUR relative RMSPE from `forecast_errors.csv` | Matches paper: 12.0% vs 7.3% at h=0–6; 4.66 pp; 6.29 pp at h=5 | Arithmetic of saved errors only |
| Recompute DM/HLN p-values, K&L + T/NT vs K&L, h=1–5 | 0.019, 0.023, 0.050, 0.070, 0.081 (match paper) | Reproduces the paper's code, which EXP-003 found defective |
| Origins per model | 167 for all 38 | Equal evaluation samples |
| Rebuilt WARN_hat vs K&L published factor | Level corr 0.987; change corr 0.965 (0.844 over 2008–17) | Full-sample estimate, not per-vintage |
| Classification accuracy from `test_predictions.csv` | 76.4% NAICS; 80.5% CES; 88.3% T/NT; 90.9% G/S | 924 test notices, 2019 only |
| FRED USPRIV cross-gap difference | Jan-2022 − Dec-2019 = −1,111k vs 2017–19 SD 71k | Confirms COVID-gap defect size (current FRED vintage) |

## 2026-10-02 (EXP-004 layout migration)

| Check | Outcome | Scope |
|---|---|---|
| Rebuild clean, aggregates, SA series, national aggregate, paper tables before vs after move | 15 CSV/TeX files byte-identical | Same fresh environment; FRED/BLS/LLM steps not run |
| Rebuilt aggregates vs `c68dfdb` committed copies | 6 identical; `warn_sa_series`, `warn_national_aggregate` differ ≤1.5e-9 relative | Library-version float noise |
| `.venv/bin/python -m unittest discover -s code/tests` | 10 tests OK | Repository hygiene rules |
| Shared lists in `code/lib/sectors.py`, `geography.py` vs originals | Identical, same order | Constants used by forecasts |

## 2026-10-02 (EXP-005 full run `2026-10-02_full`, code `caf5bb9`)

| Check | Outcome | Scope |
|---|---|---|
| Unit and hygiene tests | 20 OK | `code/lib/var_model.py`, `forecast_tests.py`, repo rules |
| Origins per model | 164 for all 39 models | Equal evaluation samples |
| Failure diagnostics | 0 DFM/VAR/model-skip; 20 SA failures, all in states excluded by the 36-month rule | `run_diagnostics.csv` with series names |
| 2008–17 forecasts vs EXP-002 | median abs. diff 0.0007 pp, max 0.215 pp; Baseline also moves | Attributed to FRED revisions (realized UR identical) |
| Independent recomputation | KL_Agg / K&L SSUR RMSPE h=5: 0.9458 vs table 0.946 | From raw errors |
| Post-2022, identical origins and targets, EXP-002 vs EXP-005 | K&L / Baseline 0.98–1.00 → 1.05–1.16 | Isolates the COVID-gap fix |
