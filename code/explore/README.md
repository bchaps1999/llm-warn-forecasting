# code/explore/

Diagnostics, coverage maps and descriptive plots. Not part of the adopted forecasting results.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `map_warn_coverage.py` | entry point | Frozen warn-live state x year coverage and closure/layoff label heatmaps (`output/tables/coverage/`, `output/figures/coverage/`) | manual |
| `plot_hat_components.py` | entry point | Descriptive full-sample WARN-hat series for headline, T/NT and closure/layoff components (`output/tables/signals/`, `output/figures/signals/`) | manual |
| `analyze_warn_composition.py` | entry point | Diagnose tradable-share changes, employment mix vs. intensity decomposition and sensitivities (EXP-021) | manual |
