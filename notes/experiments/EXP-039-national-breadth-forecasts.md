# EXP-039 — National pseudo-real-time forecasts: firm breadth versus worker-count WARN-hat

**Status:** planned (gated on EXP-038 Gate 1). **Purpose:** confirmatory for the primary Family A and Family B contrasts below; secondary breadth measures, flow outcomes, and sensitivity runs exploratory/robustness. **Date:** 2026-12-01. **Owner/reviewer:** primary agent; architect design review completed before pre-registration; independent reviewer recomputation after completion.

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

*Pending Gate 1 (EXP-038) and Phase 2 implementation.*

## What happened

*Pending.*

## Verification and interpretation

*Pending.*
