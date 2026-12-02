# code/build/

Source retrieval, forecast source manifests and LLM classification. Outputs go
to `data/raw/` or `data/derived/` (git-ignored except `data/source_manifest.csv`).
Each entry point is run separately with recorded arguments; classification is a
separate explicit workflow documented in `classify/README.md`.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `get_macro_history.py` | entry point | Frozen pre-2000 FRED macro extension preserving later parent values (network) | manual |
| `get_ces_data.py` | entry point | Explicit state/year BLS/FRED pull to a new CSV and immutable raw-response directory (network) | manual |
| `get_sector_ces.py` | entry point | Immutable national SA CES sector payroll levels (2-way Goods/Services and 4-group) from FRED (network) | manual |
| `get_alfred_sector_ces.py` | entry point | Immutable ALFRED revision histories for USPRIV, USGOOD, CES0800000001 (network) | manual |
| `build_forecast_sources.py` | entry point | Convert register known-source-gap flags to coverage limits and freeze a hashed source manifest for historical forecasts | manual |
| `classify/` | folder | Frozen packets, explicit classification and provenance-aware evaluation | see `classify/README.md` |
