# code/run/

Adopted main analysis. A forecast run writes to `output/tables/forecasts/<run_label>/`; evaluation scripts take that label and the paper builder reads frozen saved outputs only.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `run_forecasts.py` | entry point | Origin-rebuilt aggregate/component WARN-hat VAR(2) forecasts, 137-month rolling window, archived K&L and EXP-036 placebos | manual, `oscar/forecast_*.sbatch` |
| `evaluate_forecasts.py` | entry point | RMSPE ratios and one-sided Clark–West/DM tests by outcome, period, horizon and nested pair; writes `evaluation.csv` | manual, `oscar/forecast_assemble.sbatch` |
| `evaluate_component_forecasts.py` | entry point | EXP-036 component contrasts: ratios, Clark–West, placebo ranks, Holm and decision rules; writes `component_*.csv` | manual, `oscar/forecast_assemble.sbatch` |
| `run_sector_forecasts.py` | entry point | Origin-truncated sector CES payroll forecasts and bottom-up aggregation across 2-, 4-, and 10-way splits (OLS, Minnesota BVAR, AR+ICSA, Trailing12m; EXP-040/041) | manual |
| `run_sector_placebos.py` | entry point | EXP-041 employer-block random-split placebos for bottom-up payrolls (supports `--origin-shard`) | manual, `oscar/sector_placebo_*.sbatch` |
| `make_paper_figures.py` | entry point | Paper figures, LaTeX table fragments and self-checked `paper_numbers.json` from saved outputs only; NEW `output/{figures,tables}/paper/<label>/` | manual |
| `oscar/` | folder | Slurm templates and environment setup for OSCAR forecast runs | manual |

Commands (run from the repository root):

- Aggregate/component forecasts (EXP-036): `.venv/bin/python code/run/run_forecasts.py --run_label LABEL --historical --with-hat --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --universe non_warn --component-hats --placebo-draws 999`
- Bottom-up sector payroll forecasts (EXP-041): `.venv/bin/python code/run/run_sector_forecasts.py --run_label LABEL --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --sector-ces-snapshot 2026-12-01-sector-ces --partitions two_way,four_group --target d_emp --include-direct --no-agg-own --benchmarks --universe non_warn`
- Bottom-up random-split placebos (EXP-041 Stage 2B): `.venv/bin/python code/run/run_sector_placebos.py --run_label LABEL --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --sector-ces-snapshot 2026-12-01-sector-ces --placebo-draws 499`
- Evaluation: `.venv/bin/python code/run/evaluate_forecasts.py --run_label exp036_full` and `.venv/bin/python code/run/evaluate_component_forecasts.py --run_label exp036_full`
- Paper artifacts: `.venv/bin/python code/run/make_paper_figures.py --forecast-run exp036_full --scores output/reports/classification/exp018_full_scores.json --hat-series output/tables/signals/exp035_hat_components/series.csv --supplementary output/reports/exp036_supplementary_comparisons.csv --label exp037`
