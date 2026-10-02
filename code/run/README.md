# code/run/

Adopted main analysis. A forecast run writes to `output/tables/forecasts/<run_label>/`; evaluation and paper figures take that label.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `run_forecasts.py` | entry point | Recursive pseudo-real-time DFM + VAR forecasts; saves the FRED pull to `data/raw/fred/<date>/` (FRED; hours in full mode) | manual |
| `evaluate_forecasts.py` | entry point | RMSPE ratios and one-sided Clark–West/DM tests by outcome, period, horizon and nested pair; writes `evaluation.csv` in the run folder | manual |
| `make_paper_figures.py` | entry point | Paper figures and summary tables in `output/figures/paper/` from one run | manual |
| `estimate_warn_factor.py` | entry point | K&L DFM program on a state-month CSV; `--input` and `--output-dir` required | manual |

Commands:

- `.venv/bin/python code/run/run_forecasts.py --test_mode` (quick check; `--subsample` every 6 months; full run omits both)
- `.venv/bin/python code/run/evaluate_forecasts.py --run_label 2025-12-12_full`
- `.venv/bin/python code/run/make_paper_figures.py --run_label 2025-12-12_full`
- `.venv/bin/python code/run/estimate_warn_factor.py --input data/derived/aggregate/warn_state_month.csv --output-dir output/tables/dfm`
