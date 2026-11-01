# code/explore/

Diagnostics and descriptive plots. Not part of the adopted forecasting results.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `map_warn_coverage.py` | entry point | Frozen warn-live state x year coverage and closure/layoff label heatmaps (`output/tables/coverage/`, `output/figures/coverage/`) | manual |
| `plot_hat_components.py` | entry point | Descriptive full-sample WARN-hat series for headline, T/NT and closure/layoff components (`output/tables/signals/`, `output/figures/signals/`) | manual |
| `audit_probability_adjustments.py` | entry point | Compare predeclared probability mixtures on frozen score reports | manual |
| `analyze_warn_composition.py` | entry point | Diagnose tradable-share changes, employment mix, source support and large-event sensitivities | manual |
| `plot_sector_vacancies.py` | entry point | Compare selected-state sector WARN rates with explicitly national JOLTS vacancies | manual |
| `verify_forecast_run.py` | entry point | Independent saved-error evaluation and source/cutoff checks | manual |
| `audit_warn_history.py` | entry point | Audit ragged warn-live count support against K&L monthly inputs | manual |
| `verify_warn_history.py` | entry point | Independent raw-notice historical rate/mask/accounting and balanced-default regression verification | manual |
