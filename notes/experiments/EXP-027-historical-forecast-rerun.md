# EXP-027 — Forecast comparisons using the longer warn-live history

**Status:** planned. **Purpose:** exploratory. **Date:** 2026-10-07. **Owner/reviewer:** primary agent; independent arithmetic verifier (agent delegation unavailable at session limit).

## Question and plan

Does composition improve predictions beyond aggregate WARN when training includes the historical archive? Use EXP-026 sources only for our WARN series, and exact archived K&L vintage columns as separate benchmarks. Reconstruct source admission (24 activity months), spans, annual activity, numerator/denominator support at every origin using rows through T-1. Four shares use probability worker mass on exactly the aggregate support; employment denominators for individual groups are unnecessary for composition.

Freeze the existing 2009–2017 and April2022 onward origin calendar and 13 horizons; use a 137-calendar-month VAR input window, matching K&L section6.2 (July1996–January2008 inclusive minus2). Fit factors on all available history starting July1996. Replace approximate separation with the original continuous-time flow identity solved by bisection. Preserve the existing October2 macro snapshot from2000 onward, append newly retrieved pre2000 FRED levels to isolate the history/design change. Current vintages and retrospective coverage assertions remain conditional pseudo-real-time, not release replay. No paid classification calls.

Checks before results: conserved group mass; future notice/CES poisoning and source admission; exact flow identity and rolling window; full tests/hygiene; early and recent pilot convergence, regression rows, companion roots and forecast magnitudes; memory pressure before full serial logged run; recompute all ratios/tests independently from saved rows and verify source hashes/checkpoints. Do not discard finite unstable models based on outcomes. Report failures/null findings and unadjusted multiple-comparison limitations. Existing EXP-025 outputs remain immutable.

## Exact inputs and execution

Sources and hashes: EXP-026 historical-final summary plus its frozen notices, predictions, four CES inputs and coverage limits; October2 macro plus dated new FRED responses; original warn_factors_rt.xlsx. Commands, committed revision and output paths will be recorded after execution.

## What happened

Implementation in progress. Architect spawn failed because session agent thread limit was reached.

## Verification and interpretation

Pending.

Implementation checkpoint `8ef7f16`; full suite214tests passed, new targeted8tests and10hygiene checks passed. Macro command `.venv/bin/python code/build/get_macro_history.py --snapshot 2026-10-07-exp027` succeeded; response/parent hashes in snapshot manifest. Actual January2009 full-source versus future-row-deleted reconstruction gives identical29250rate rows and7800group cells,13states; check `output/reports/exp027_source_cutoff_check.json`.

Initial pilot `--run_label exp027_pilot --historical --signals output/tables/signals/exp026_historical_final --fred_snapshot 2026-10-07-exp027 --test_mode` was interrupted before its first checkpoint because default BLAS threading was slow; partial configuration/log retained. Restarted with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python code/run/run_forecasts.py --run_label exp027_pilot_serial --historical --signals output/tables/signals/exp026_historical_final --fred_snapshot 2026-10-07-exp027 --test_mode > output/reports/logs/exp027_pilot_serial.log 2>&1`.

Pilot complete: all20factor fits converged; January2009 all6models135usable rows, spectral radii0.969–0.978, forecast unemployment7.6–14.8percent. Other2017December/2022April/2026September pilot origins pass; K&L unavailable for recent origins as expected. Full code revision `fdfe17b`, memory free39percent. Full command `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/private/tmp/warn-mpl .venv/bin/python code/run/run_forecasts.py --run_label exp027_full --historical --signals output/tables/signals/exp026_historical_final --fred_snapshot 2026-10-07-exp027 > output/reports/logs/exp027_full.log 2>&1`. Evaluation `.venv/bin/python code/run/evaluate_forecasts.py --run_label exp027_full`; plots `MPLBACKEND=Agg MPLCONFIGDIR=/private/tmp/warn-mpl .venv/bin/python code/run/make_paper_figures.py --run_label exp027_full`; independent verifier `.venv/bin/python code/explore/verify_forecast_run.py --run_label exp027_full --output output/reports/exp027_verification.json`.
