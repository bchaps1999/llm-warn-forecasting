# EXP-032 — Complementarity of archived K&L and rebuilt WARN-hat

**Status:** completed. **Purpose:** exploratory. **Date:** 2026-10-07.

Test user-requested K&L alone, own WARN-hat alone, both, and both plus existing four-group composition. Changes primary; own hat levels retained as sensitivity, K&L always differenced as before. Fixed2009–2017 requested origins intersect exact K&L archived origin columns. Same frozen EXP-029 inputs,137-calendar-month VAR2 and13horizons. No new data/model calls. Combined model retains both single benchmarks' columns; sector augmentation retains combination columns. CW for nested pairs, DM for nonnested single-aggregate comparison. No tuning/default adoption. Planned checks: exact column nesting, prior forecasts unchanged, identical nested training samples, source/cutoff and independent evaluation checks, convergence/stability, raw ratios by horizon and recession concentration. One-origin pilot then full108origins. Independent review-agent attempt failed at session thread limit; arithmetic review remains required.

Implementation revision03aca1a6611ef212b4300a68ad40f9e5d9980555. Full222unittests passed;10hygiene checks passed. January2009pilot passed:234forecasts,6converged factorfits,3354evaluation rows independently recomputed, no model failures,135training rows per nested contrast, maximumroot0.987269. Memory40%free before full run. All commands use OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/private/tmp/warn-mpl.

```sh
.venv/bin/python code/run/run_forecasts.py --run_label exp032_pilot --historical --signals output/tables/signals/exp026_historical_final --fred_snapshot 2026-10-07-exp027 --with-hat --hat-sectors --kl-combination --only_vintage 2009-01-01
.venv/bin/python code/run/evaluate_forecasts.py --run_label exp032_pilot
.venv/bin/python code/explore/verify_forecast_run.py --run_label exp032_pilot --output output/reports/exp032_pilot_verification.json
.venv/bin/python code/run/run_forecasts.py --run_label exp032_full --historical --signals output/tables/signals/exp026_historical_final --fred_snapshot 2026-10-07-exp027 --with-hat --hat-sectors --kl-combination
.venv/bin/python code/run/evaluate_forecasts.py --run_label exp032_full
.venv/bin/python code/explore/verify_forecast_run.py --run_label exp032_full --output output/reports/exp032_verification.json
.venv/bin/python code/run/make_paper_figures.py --run_label exp032_full
.venv/bin/python /private/tmp/check_combined_aggregates.py
```

Logs under output/reports/logs/exp032_*.log; new output labels preserve prior runs. Frozen source paths/SHA256 in configuration.json, identical to EXP-029. Full results completed and independently verified.

## Results and checks

25272forecasts,108matched origins,648converged factorfits,3354evaluation rows independently verified.222tests;10hygiene tests. All19656EXP-029 historical forecasts/108feature frames exactly unchanged;216nested training-row comparisons match.1944stableVARfits, maxroot0.990218; combined0.987514. Full configuration hashes match input sources. Figures inspected.

Primary six-month combination/K&L unemployment ratios0.902856(flow),0.880044(direct), payroll1.006399. Own changes/K&L0.888418/0.855596/0.984731. Combination/ownchanges1.016250/1.028574/1.022004: no useful primary complementarity. Sector addition to combination1.059411/1.068525/1.030480, worse. Level sensitivity unemployment combination/own0.972341/0.956523 with supportive exploratory CW; payroll1.001274. Detailed nulls/sensitivities/concentration: output/reports/exp032_results.md. No default change or sector claim.

Independent controls script /private/tmp/check_combined_aggregates.py compares frozen historical rows with assert_frame_equal(check_exact=True) after panel/origin/model/horizon indexing, similarly compares feature CSVs, and asserts all four compared models' var_rows match per mode/origin. Saved roots summarized in var_diagnostics.csv; reports exp032_controls_check.json. Additional Python saved-error check paired by origin at h6/h12 computes netSSEgain and2009–2010share, and late2011–2017ratio, saved combined_gain_concentration.csv. Checks do not import production evaluation. Earlier/later exclusions diagnostic only. Separate reviewer spawn failed at thread limit; independent numerical/provenance checks passed. Next: preserve representation-dependent aggregate findings and historical sector null; prospective claims require stronger benchmarking/release-vintage validation.
