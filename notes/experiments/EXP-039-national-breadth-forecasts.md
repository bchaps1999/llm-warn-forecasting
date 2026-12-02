# EXP-039 — National pseudo-real-time forecasts: firm breadth versus worker-count WARN-hat

**Status:** completed (Gate 2 stop — clean falsification: `AggHat` strictly dominates and encompasses `FirmHat` nationally). **Purpose:** confirmatory for the primary Family A and Family B contrasts below; secondary breadth measures, flow outcomes, and sensitivity runs exploratory/robustness. **Date:** 2026-12-01. **Owner/reviewer:** primary agent; architect design review completed before pre-registration.

## Question and plan

User-approved plan (DEC-032, 2026-12-01): test in pseudo-real time whether a count-scale WARN-hat built on **employer breadth** (`FirmHat`, distinct `firm_id_clean` per state-month) beats or encompasses the worker-count aggregate WARN-hat (`AggHat`) for national unemployment and private payroll forecasts, whether breadth specifically improves forecasts of the **job-finding rate** ($\ln f_t$) as well as **separations** ($\ln s_t$), and whether gains survive a uniform $T-2$ publication lag and origin-dated ALFRED real-time macro vintages across both `2009–2017` and `2022–2026`.

### Data and cell-mask parity

- **Sources:** Same frozen EXP-036 source manifest (`data/derived/forecast_sources/exp036/sources.json`) and `2026-10-07-exp027` FRED snapshot for the Phase 2 core run (guaranteeing exact reproduction of `exp036_full` `Baseline` and `Agg` rows).
- **Phase 3 real-time vintages:** On-disk K&L ALFRED files (`2009–2017`) plus origin-dated `2022–2026` ALFRED vintages pulled from FRED API for the same 5 macro series.
- **Cell-mask parity:** Every national breadth series uses the exact same origin-rebuilt `(state, month)` mask as `AggHat` (24-month ragged admission through $T-1$, `non_warn` excluded, 75 `coverage_limits` masked, complete CES employment, COVID `2020–21` masked). `CountyHat` additionally masks non-workplace counties and zero-county cells (secondary).

### Features and models (fitted at every origin through $T-1$, or $T-2$ under `--warn-lag 1`)

- **Primary breadth series:** `FirmHat` (`fit_count_index` on distinct `firm_id_clean`, first differences).
- **Secondary series (exploratory):** `EffFirmHat` ($1/\text{HHI}$ after summing workers to `(state, month, firm_id_clean)`), `CountyHat` (workplace `county_fips`), `SectorBreadthHat` ($1/\text{HHI}$ across 18 private NAICS expected shares), `AvgSizeHat`, and zero-inclusive `asinh(Firms/E)` sensitivity.
- **Core models (VAR(2), 5 macro variables, 137-month rolling window, horizons 0–9, 12, 18, 24):**
  - `Baseline`, `Persistence`, `KL_ArchivedWARN`, `Agg` (`CountHat_Change`), `Firm` (`FirmHat_Change`), `Agg+Firm`, plus single-predictor secondary models (`EffFirm`, `County`, `SectorBreadth`, `AvgSize`).
- **Saved mechanism outcomes:** Record `pred_ln_find`, `pred_ln_sep`, `act_ln_find`, `act_ln_sep` at every origin and horizon alongside `ur_ssur`, `ur_var`, and `d_uspriv`.

### Decision rules (Gate 2, fixed now)

Primary sample: historical origins `2009-01..2017-12` ($n = 108$). Primary outcomes: `ur_ssur` and `d_uspriv`. Primary horizons: $h \in \{3, 6\}$ (4 cells per family; Holm-adjusted within each family).
- **Family A (non-nested head-to-head, $k = 6$ vs. $k = 6$):** `Firm` vs. `Agg`, two-sided Diebold–Mariano / HLN test.
- **Family B (nested addition):** `Agg + Firm` vs. `Agg`, one-sided Clark–West calibrated via synthetic-validated residual/wild VAR bootstrap ($\le 5\%$ empirical size at $h = 3, 6, 12$).
- **Symmetric encompassing check:** `Agg + Firm` vs. `Firm` (tests whether headcount adds anything once firm breadth is included).
- **Guardrails:** Require `2011–2017` ($n = 84$) ratio $< 1$ (not solely 2009–10 GFC), leave-one-year-out stability, recent `2022–2026` ratio $\le 1.05$, and persistence benchmark shown ($h \le 9$ headline).
- **Gate 2 action:**
  - If `Firm` beats `Agg` (Family A) or encompasses `Agg` (Family B significant while `Agg+Firm` vs. `Firm` is null): proceed to Phase 3 (uniform $T-2$ publication-lag run, full `2009–2017 + 2022–2026` ALFRED run, `employer_key`/`normalized_name`/`asinh` sensitivities, and optional OSCAR `PseudoAgg_r` worker-shuffle permutation).
  - If `Firm ≈ Agg` and neither adds to the other: run `PseudoAgg_r` check and reassess framing with user before rewriting the paper.
  - If `Agg` decisively beats `Firm`: stop before Phase 3/4 rewrites and record the clean falsification.

### Planned checks

1. Pre-run block-bootstrap power check on saved `exp036_full` `CountHat_Change` errors (108 origins) to record minimum detectable DM/CW RMSPE ratio at 80% power.
2. Unit tests: no look-ahead at $T$ (and $T-2$ under `--warn-lag 1`), exact cell-mask parity with `AggHat`, `firm_id_clean` aggregation prior to `HHI`, exact reproduction of `exp036_full` `Baseline` and `Agg`, and synthetic VAR bootstrap calibration confirming $\le 5\%$ CW size.
3. 4-origin `--test_mode` pilot before full 162-origin run (smoke firewall: check only shapes, counts, convergence, runtime, and `Agg` reproduction).
4. Independent reviewer recomputation from saved error CSVs before reporting.

## Exact inputs and execution

- Source manifest: `data/derived/forecast_sources/exp036/sources.json` (identical hashes to EXP-036); FRED snapshot `2026-10-07-exp027`.
- Code revision: `36ca05a` (clean committed tree; `.venv` Python 3.13.2; `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`; 43% memory free).
- Pre-run power check (block bootstrap, 4,000 draws on saved `exp036_full` `CountHat_Change` errors, $n=108$): 80%-power MDE ratio 0.940 ($h=3$) and 0.881 ($h=6$) for non-nested DM on `ur_ssur` (0.886 / 0.851 on `d_uspriv`); 0.975 / 0.950 for nested CW on `ur_ssur` (0.957 / 0.970 on `d_uspriv`).
- Pilot (`exp039_pilot_test`, `--test_mode`, 4 origins): 208/208/182/182 forecasts, zero failures, 5.7–18.5s per origin; exact reproduction of `exp036_full` `Baseline` and `CountHat_Change` (`max_abs_diff <= 8.9e-9`).
- Full core run: `.venv/bin/python code/run/run_forecasts.py --run_label exp039_core --historical --with-hat --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --universe non_warn --breadth-hats` followed by `.venv/bin/python code/run/evaluate_breadth_forecasts.py --run_label exp039_core` (log: `output/reports/logs/exp039_core.log`, ~17 min total).
- Outputs: `output/tables/forecasts/exp039_core/{breadth_primary.csv, breadth_all_models.csv, breadth_flows.csv, breadth_loyo.csv, alignment.json, configuration.json, run_diagnostics.csv}`.

## What happened

Sample: 162 origins requested; **159 shared** by all 14 non-K&L core models (108 historical `2009–2017`, 51 recent `2022–2026`; same 3 federal-shutdown origins lost as EXP-036). Zero factor or VAR failures on shared origins.

Primary contrasts (`2009–2017`, $n = 108$; ratios $< 1$ favor the second-named model):

| Family | Outcome | $h$ | Ratio (hist) | Stat | Asym $p$ | Boot $p$ | Holm $p$ (4) | 2009–10 | 2011–17 | 2022+ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Family A: `Firm` vs `Agg` (DM 2-sided) | `ur_ssur` | 3 | **1.044** | −1.81 | 0.073 | — | 0.244 | 1.079 | 1.011 | 1.014 |
| Family A: `Firm` vs `Agg` (DM 2-sided) | `ur_ssur` | 6 | **1.112** | −1.89 | 0.061 | — | 0.244 | 1.158 | 1.057 | 1.006 |
| Family A: `Firm` vs `Agg` (DM 2-sided) | `d_uspriv` | 3 | **1.025** | −0.33 | 0.741 | — | 1.000 | 1.104 | 0.965 | 1.019 |
| Family A: `Firm` vs `Agg` (DM 2-sided) | `d_uspriv` | 6 | **1.027** | −0.48 | 0.635 | — | 1.000 | 1.091 | 0.958 | 1.007 |
| Family B: `Agg+Firm` vs `Agg` (CW 1-sided) | `ur_ssur` | 3 | **1.010** | −1.04 | 0.852 | 0.931 | 0.954 | 1.015 | 1.005 | 1.004 |
| Family B: `Agg+Firm` vs `Agg` (CW 1-sided) | `ur_ssur` | 6 | **1.008** | −0.41 | 0.658 | 0.477 | 0.954 | 1.012 | 1.005 | 0.995 |
| Family B: `Agg+Firm` vs `Agg` (CW 1-sided) | `d_uspriv` | 3 | **1.000** | +0.57 | 0.284 | 0.191 | 0.766 | 1.009 | 0.994 | 1.025 |
| Family B: `Agg+Firm` vs `Agg` (CW 1-sided) | `d_uspriv` | 6 | **1.010** | +0.02 | 0.490 | 0.305 | 0.916 | 1.006 | 1.014 | 1.001 |
| Encompassing: `Agg+Firm` vs `Firm` (CW) | `ur_ssur` | 3 | **0.968** | +2.29 | 0.011 | **0.001** | — | 0.941 | 0.994 | 0.991 |
| Encompassing: `Agg+Firm` vs `Firm` (CW) | `ur_ssur` | 6 | **0.907** | +2.68 | 0.004 | **<0.001** | — | 0.874 | 0.951 | 0.989 |
| Encompassing: `Agg+Firm` vs `Firm` (CW) | `d_uspriv` | 3 | **0.976** | +1.64 | 0.051 | **0.001** | — | 0.914 | 1.030 | 1.006 |
| Encompassing: `Agg+Firm` vs `Firm` (CW) | `d_uspriv` | 6 | **0.983** | +1.45 | 0.073 | **0.005** | — | 0.923 | 1.058 | 0.994 |

Secondary models and direct flow forecasts (`2009–2017`):
- `FirmHat` beats the macro-only `Baseline` substantially (`0.924` at $h=3$, `0.881` at $h=6$ on `ur_ssur`; `0.933` / `0.877` on `d_uspriv`), but `CountHat_Change` (`Agg`) beats `Baseline` by more (`0.885` / `0.792` on `ur_ssur`; `0.911` / `0.853` on `d_uspriv`).
- All secondary breadth hats (`EffFirmHat`, `CountyHat`, `SectorBreadthHat`, `AvgSizeHat`) also underperform `Agg` at every primary horizon (`ratio_vs_agg` 1.05–1.27).
- Direct flows (`ln_sep`, `ln_find`): `Agg` works primarily through separations (`ln_sep` vs Baseline: `0.919` at $h=3$, `0.896` at $h=6$) and significantly beats `Firm` on `ln_sep` (`ratio_vs_agg = 1.024`, $p_2=0.012$ at $h=3$; `1.040`, $p_2=0.001$ at $h=6$). Neither materially improves `ln_find` at $h=3$ (`0.997` / `1.001`), and `Agg` edges `Firm` at $h=6$ (`0.960` vs. `0.979`).
- LOYO stability (`Firm` vs `Agg`, `ur_ssur`): `Firm` is worse than `Agg` in every dropped year (min 1.027 at $h=3$, min 1.087 at $h=6$).

## Verification and interpretation

- Automated checks: `test_breadth_forecasts.py` (2/2 no-look-ahead at $T$ and $T-2$, cell-mask parity, `Baseline`/`Agg` invariance, flow outputs), `test_forecast_pipeline.py` (10/10), `test_warn_components.py` (7/7), `test_warn_reconstruction.py` (5/5), `test_forecast_tests.py` (6/6), `test_repo_hygiene.py` (10/10); pilot matched `exp036_full` to `8.9e-9`.
- **Gate 2 decision rule applied as written:** **STOP (clean falsification).** `Agg` decisively beats and encompasses `Firm` (`Agg+Firm` improves `Firm` by 3.2–9.3%, bootstrap CW $p \le 0.001$, while `Firm` adds nothing to `Agg`, ratios 1.000–1.010). Per DEC-032, stop before Phase 3 OSCAR permutation runs and Phase 4 paper rewrite, and report the full Gate 2 finding to the user.
- **Economic interpretation of EXP-038 vs. EXP-039:** Within states (EXP-038, year-month FEs absorbing the national cycle), idiosyncratic mega-layoffs make `AvgSize` pure noise so employer/county breadth dominates. At the national DFM level (EXP-039), cross-state factor averaging already strips out idiosyncratic single-state mega-layoffs, so total worker counts (`AggHat`) preserve the true *national amplitude* of recessionary layoff waves (especially separations `ln_sep`), whereas pure firm counts discard scale information and underperform.
