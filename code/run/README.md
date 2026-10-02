# code/run/

Adopted main analysis.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `run_forecasts.py` | entry point | Recursive pseudo-real-time DFM + VAR forecasts; writes `output/tables/forecasts/` (FRED; hours in full mode) | manual |
| `make_paper_figures.py` | entry point | Paper figures, Diebold-Mariano tests and summary tables in `output/figures/paper/` | manual |
| `estimate_warn_factor.py` | entry point | K&L DFM program on a state-month CSV; `--input` and `--output-dir` required | manual |

Commands:

- `.venv/bin/python code/run/run_forecasts.py --test_mode` (quick check; full run omits the flag)
- `.venv/bin/python code/run/make_paper_figures.py`
- `.venv/bin/python code/run/estimate_warn_factor.py --input data/derived/aggregate/warn_state_month.csv --output-dir output/tables/dfm`
