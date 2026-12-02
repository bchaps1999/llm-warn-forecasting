# code/run/

Adopted main analysis. A forecast run writes to `output/tables/forecasts/<run_label>/`; evaluation takes that label and the paper builder takes it as `--forecast-run`.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `run_forecasts.py` | entry point | Origin-rebuilt historical or balanced WARN comparisons,137-month VAR inputs and archived K&L benchmarks | manual |
| `evaluate_forecasts.py` | entry point | RMSPE ratios and one-sided Clark–West/DM tests by outcome, period, horizon and nested pair; writes `evaluation.csv` in the run folder | manual |
| `evaluate_component_forecasts.py` | entry point | EXP-036 component contrasts: ratios, Clark–West, placebo ranks, Holm and decision rules; writes `component_*.csv` | manual |
| `oscar/` | folder | Slurm templates and environment setup for OSCAR forecast runs | manual |
| `make_paper_figures.py` | entry point | Paper figures, LaTeX table fragments and self-checked `paper_numbers.json` from saved outputs only (classification scores, descriptive hat series, one forecast run); NEW `output/{figures,tables}/paper/<label>/` | manual |
| `run_state_panel.py` | entry point | EXP-038 state-panel mechanism regressions (SA state CES & LAUS, full admissible panel including zeros, Driscoll–Kraay and two-way SEs) | manual |
| `evaluate_breadth_forecasts.py` | entry point | EXP-039 national breadth-vs-scale evaluation: DM/HLN, moving-block bootstrap CW, Holm, encompassing, flow outcomes and LOYO | manual |
| `run_sector_forecasts.py` | entry point | EXP-040 Gate 1 sector-specific CES payroll forecasts with origin-fitted Goods/Services and four-group WARN-hats | manual |
| `run_sector_placebos.py` | entry point | EXP-041 Stage 2B employer-block random-split placebos for two-way bottom-up payrolls (supports --origin-shard) | manual, `oscar/sector_placebo_*.sbatch` |

Commands:

- `.venv/bin/python code/run/run_forecasts.py --run_label CHECK_NAME --test_mode` (quick check; `--subsample` every 6 months; full run omits both)
- `.venv/bin/python code/run/evaluate_forecasts.py --run_label 2025-12-12_full`
- `.venv/bin/python code/run/make_paper_figures.py --forecast-run exp036_full --scores output/reports/classification/exp018_full_scores.json --hat-series output/tables/signals/exp035_hat_components/series.csv --supplementary output/reports/exp036_supplementary_comparisons.csv --label exp037` (reads saved outputs only; refuses to overwrite)

Current runs use frozen EXP-020 inputs, EXP-024 long-group cells and FRED2026-10-02 macro data; no network. `--resume` requires identical config, source hashes and code commit. `--transform rate` is the default unlogged rate, `log1p` an explicit sensitivity. No parallel heavy jobs.

Historical reruns use `--historical --signals output/tables/signals/exp026_historical_final --fred_snapshot 2026-10-07-exp027`. Admission, spans and annual activity are reconstructed through each origin's previous month. The default VAR input window is137 calendar months (`--window-months`); four-group worker shares use aggregate support. Create the macro extension once with `.venv/bin/python code/build/get_macro_history.py --snapshot 2026-10-07-exp027`. This is a current-vintage conditional reconstruction, not a historical-release replication.

Add `--with-hat` to a historical run to compare an origin-fitted log-count factor and its backtransformed fixed-state worker common component in levels and differences. This is a common-component index, not expected total layoffs; no paid calls.

Add `--hat-sectors --with-hat` for EXP-029: existing T/NT and four-group share factors augment each count-hat level/change benchmark, with nested comparisons against the matching hat model. Changes are primary; levels are a sensitivity.

Add `--kl-combination --historical --with-hat` for historical2009–2017 complementarity comparisons: exact archived K&L + own hat changes/levels, then four-group composition. Other controls retained; no recent-origin substitution.
