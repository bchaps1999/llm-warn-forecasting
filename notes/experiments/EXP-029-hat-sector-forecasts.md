# EXP-029 — Sector information beyond count-scale WARN-hat

**Status:** completed. **Purpose:** exploratory. **Date:** 2026-10-07.

## Question and plan

Does existing T/NT or four-group composition improve forecasts beyond CountHat_Change? CountHat_Level is a prespecified sensitivity. Add exactly the existing Composition or Group_0/1/2 predictors, preserving their rate-aggregate residualization and origin-specific fits; orthogonality to the new benchmark is not required for nested VAR comparisons. No new classification, calibration or sector count reconstruction. Same EXP-028 frozen sources, 137-calendar-month windows, origins, horizons and COVID masks. Compare each augmentation to its own hat benchmark using one-sided Clark–West and DM; retain all controls. No outcome-selected specification or sample.

Planned checks: model-column nesting and unchanged controls; full tests/hygiene; four-origin pilot; source hashes/cutoffs, convergence and saved-row independent evaluation; exact equality of original EXP-028 predictions; VAR stability and matched sample counts. Report historical/recent outcomes, nulls and multiple-comparison limits. Separate-agent review attempted but unavailable (agent thread limit); independent arithmetic verifier remains required.

## Exact inputs and execution

Source lineage: output/tables/forecasts/exp028_full/configuration.json; same immutable inputs, no network or paid calls. Code committed before empirical execution. Outputs use new exp029_pilot/full labels.

## What happened

Pending.

Implementation commit: c33edcb93409d5cd4055071877c63c42a2d26dd1. Tests: single-threaded full unittest discovery, 221 passed; repo hygiene, 10 passed. Memory before pilot: 41% free.

Commands (with OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/private/tmp/warn-mpl):

```sh
.venv/bin/python code/run/run_forecasts.py --run_label exp029_pilot --historical --signals output/tables/signals/exp026_historical_final --fred_snapshot 2026-10-07-exp027 --with-hat --hat-sectors --test_mode
.venv/bin/python code/run/evaluate_forecasts.py --run_label exp029_pilot
.venv/bin/python code/explore/verify_forecast_run.py --run_label exp029_pilot --output output/reports/exp029_pilot_verification.json
.venv/bin/python code/run/run_forecasts.py --run_label exp029_full --historical --signals output/tables/signals/exp026_historical_final --fred_snapshot 2026-10-07-exp027 --with-hat --hat-sectors
.venv/bin/python code/run/evaluate_forecasts.py --run_label exp029_full
.venv/bin/python code/explore/verify_forecast_run.py --run_label exp029_full --output output/reports/exp029_verification.json
.venv/bin/python code/run/make_paper_figures.py --run_label exp029_full
```

Long-run logs: output/reports/logs/exp029_pilot.log and exp029_full.log. Completed: pilot4/4origins; full159/162coreorigins.

## Results and verification

Full run27612forecasts,3237comparisons;972convergedfits;221tests passed. Independent verifier passed all hashes/cutoffs/backtransforms/differences/pairedRMSPE/CW/DM. Pilot676forecasts/24fits checked. 19344prior forecast rows and162feature frames exactly unchanged;324 nested training samples identical;2160VAR fits, maximumroot0.998531, none unstable. Original three missing-macro origins preserved. Detailed results and all key ratios: output/reports/exp029_results.md. Recent four-group payroll h6 ratio0.964892 (CW0.000537,DM0.007007,n45); historical payroll1.012964,n108. Recent unemployment mixed/weak; historical four groups generally worse. Level sensitivity supports recent payroll gain (h6ratio0.95713). T/NT does not add a general gain. No default adoption.

Independent controls command: `OPENBLAS_NUM_THREADS=1 .venv/bin/python /private/tmp/check_hat_sectors.py`. It indexes both runs by panel/origin/model/horizon and asserts frame equality with check_exact=True for all original model rows; similarly compares each saved feature frame. Per checkpoint it asserts benchmark/TNT/Four var_rows counts equal in each level/change mode, then summarizes saved roots and fit failures. Reports exp029_controls_check.json and var_diagnostics.csv; key rows saved as hat_sector_key_comparisons.csv. Additional saved-error accounting groups recent h6 payroll SSE differences by origin year in recent_payroll_gain_by_year.csv:33/45months improve; excluding2022 ratio0.960049. No production evaluation function used for these checks. New plots visually checked for readable axes/legend and correct denominator.

Limitations: current vintages/retrospective coverage assertions, small overlapping recent sample and multiple specification/outcome/horizon tests. Review-agent spawn failed at thread limit; numerical verification completed independently instead. Next: retain narrow recent-payroll interpretation and historical/unemployment null; further robustness requires a recorded design.
