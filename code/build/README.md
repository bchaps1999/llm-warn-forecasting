# code/build/

Source retrieval, WARN signal panels, forecast source manifests and LLM
classification. Outputs go to `data/derived/` (git-ignored). Each entry point is
run separately with recorded arguments; classification is a separate explicit
workflow documented in `classify/README.md`.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `get_macro_history.py` | entry point | Frozen pre2000 FRED macro extension preserving later parent values | manual |
| `get_ces_data.py` | entry point | Explicit state/year BLS/FRED pull to a new CSV and immutable raw-response directory (network) | manual |
| `get_state_macro.py` | entry point | Immutable SA state CES Total Private and SA state LAUS unemployment FRED pull (network) | manual |
| `get_sector_ces.py` | entry point | Immutable national SA CES sector payroll levels (2-way Goods/Services and 4-group) from FRED (network) | manual |
| `classify/` | folder | Frozen packets, explicit classification and provenance-aware evaluation | see `classify/README.md` |
| `build_warn_signals.py` | entry point | Balanced/ragged descriptive WARN factors, historical coverage plots and verified saved-factor redraws | manual |
| `build_forecast_sources.py` | entry point | Convert register known-source-gap flags to coverage limits and freeze a hashed source manifest for historical forecasts | manual |
