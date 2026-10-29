# code/build/

Data cleaning, LLM classification, aggregation and seasonal adjustment. Outputs
go to `data/derived/` (git-ignored). Run the standard sequence with
`.venv/bin/python code/build/run_build.py`. Classification is a separate explicit
workflow documented in `classify/README.md`.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `get_macro_history.py` | entry point | Frozen pre2000 FRED macro extension preserving later parent values | manual |
| `run_build.py` | entry point | Run clean, aggregate, seasonal adjustment and explore plots in order | manual |
| `clean_warn_data.py` | entry point | `data/raw/warn_raw*.csv` to `data/derived/clean/warn_clean.csv`, `warn_companies.csv` | `run_build.py` |
| `get_ces_data.py` | entry point | Explicit state/year BLS/FRED pull to a new CSV and immutable raw-response directory (network) | manual |
| `aggregate_state_data.py` | entry point | State-month and state-sector-month counts in `data/derived/aggregate/` | `run_build.py` |
| `aggregate_sector_data.py` | entry point | CES-weighted sector, supersector and state-supersector series | `run_build.py` |
| `seasonal_adjust_series.py` | entry point | `data/derived/aggregate/warn_sa_series.csv` (about 10 minutes) | `run_build.py` |
| `build_national_aggregate.py` | entry point | `data/derived/aggregate/warn_national_aggregate.csv` and plot | manual |
| `classify/` | folder | Frozen packets, explicit classification and provenance-aware evaluation | see `classify/README.md` |
| `build_warn_signals.py` | entry point | Balanced/ragged descriptive WARN factors, historical coverage plots and verified saved-factor redraws | manual |
| `build_forecast_sources.py` | entry point | Convert register known-source-gap flags to coverage limits and freeze a hashed source manifest for historical forecasts | manual |
