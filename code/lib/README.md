# code/lib/

Shared libraries. Modules here only define functions and constants: no argument
parsing, no `__main__` blocks. Scripts reach them through the bootstrap block
documented in `project.py`; modules in this folder import each other directly.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `project.py` | library | Repository root (folder holding AGENTS.md) and `path`, `data_raw`, `data_derived`, `output` helpers | every script |
| `geography.py` | library | `US_STATE_ABBREV`, `KL_STATE_NAMES`, `KL_STATE_ABBREVS` (K&L 28 states) | `build/get_ces_data.py`, `notice_matching.py`, `warn_signals.py` |
| `sectors.py` | library | Canonical private CES partitions (2-, 4-, 10-way, Tradable/Nontradable) and K&L benchmark scoring map | `classification_data.py`, `warn_signals.py`, `forecast_sources.py`, `sector_payroll.py` |
| `fred_io.py` | library | Immutable FRED and ALFRED vintage JSON retrieval helpers (network: api.stlouisfed.org) | `build/get_ces_data.py`, `build/get_macro_history.py`, `build/get_sector_ces.py`, `build/get_alfred_sector_ces.py` |
| `alfred_vintages.py` | library | Origin-dated ALFRED CES payroll vintages and fixed-lag realizations without look-ahead | `build/get_alfred_sector_ces.py`, `run/run_sector_forecasts.py` |
| `dfm_em.py` | library | K&L one-factor DFM: autocovariances, initial guess, Kalman filter/smoother, EM | `warn_factors.py` |
| `warn_factors.py` | library | Unit-variance AR(1) factors with globally constrained transition M-step, bounded PCA init and composition residuals | `forecast_pipeline.py`, `warn_reconstruction.py` |
| `warn_reconstruction.py` | library | Positive-log count factors and fixed-universe count-scale common components (`fit_count_index`) | `explore/plot_hat_components.py`, `forecast_pipeline.py`, `sector_payroll.py`, `sector_placebo.py` |
| `warn_signals.py` | library | Balanced/ragged archive support, conserved probability workers and matched CES monthly panels | `build/build_forecast_sources.py`, `explore/*.py`, `forecast_sources.py`, `warn_composition.py`, `run/*.py` |
| `warn_history.py` | library | Historical notice preparation, state-month count support and K&L overlap diagnostics | `forecast_sources.py`, `warn_signals.py`, `run/make_paper_figures.py` |
| `warn_components.py` | library | Forecast-universe masks, fixed placebo permutations, past-only labelled subpanels and component cells | `forecast_sources.py`, `sector_placebo.py`, `run/run_forecasts.py`, `run/make_paper_figures.py` |
| `warn_composition.py` | library | Matched WARN shares, employment/intensity Shapley accounting and fixed geographic sensitivities (EXP-021) | `explore/analyze_warn_composition.py` |
| `var_model.py` | library | Masked OLS VAR(p) and Minnesota-prior BVAR(p) estimation and iterated forecasts | `forecast_pipeline.py`, `sector_payroll.py`, `sector_placebo.py` |
| `forecast_tests.py` | library | One-sided Clark–West and DM/HLN tests with calendar-gap HAC lags | `sector_payroll.py`, `sector_placebo.py`, `run/evaluate_forecasts.py`, `run/evaluate_component_forecasts.py` |
| `forecast_sources.py` | library | Origin-specific ragged source admission, matched rates and conserved worker shares | `run/run_forecasts.py`, `run/run_sector_forecasts.py`, `run/run_sector_placebos.py` |
| `forecast_pipeline.py` | library | Exact labor flows, origin-truncated factors/hats and rolling VAR(2) forecasts with archived K&L | `sector_payroll.py`, `sector_placebo.py`, `run/run_forecasts.py` |
| `sector_payroll.py` | library | Origin-truncated sector WARN-hats, rolling sector CES payroll OLS/BVAR(2) forecasts and bottom-up evaluation | `sector_placebo.py`, `run/run_sector_forecasts.py`, `run/run_sector_placebos.py` |
| `sector_placebo.py` | library | Employer-block Goods/Services random-split placebos for bottom-up payroll forecasting (EXP-041) | `run/run_sector_placebos.py` |
| `paper_bottomup.py` | library | Bottom-up Goods/Services payroll paper tables, figures and self-checked cited numbers (EXP-043) | `run/make_paper_figures.py` |
| `classification_data.py` | library | Masked packets, source adapters, grouped splits, frozen bundles, compatibility exports and evaluation | `build/classify/*.py`, `classification_*.py`, `llm_classify.py`, `notice_matching.py` |
| `classification_scores.py` | library | Strict probability vectors, proper scores, rounding bounds, reliability and expected worker shares | `classification_data.py`, `llm_classify.py` |
| `classification_diagnostics.py` | library | Public benchmark strata, confusion/class balance and employer-group bootstrap stability | `build/classify/evaluate_classification.py` |
| `classification_journal.py` | library | Single-coordinator SQLite WAL reservations/settlement, bounded HTTP concurrency and verified reuse | `build/classify/apply_production.py`, `build/classify/close_production_campaign.py` |
| `classification_validation.py` | library | Shared rich evidence, complete unlabelled warn-live production and matched benchmark preparation | `build/classify/prepare_classification.py`, `build/classify/snapshot_notice_evidence.py` |
| `llm_classify.py` | library | Typed Jev/chat requests, strict responses, guarded serial execution and offline replay | `build/classify/apply_model.py`, `build/classify/apply_production.py`, `classification_journal.py` |
| `notice_evidence.py` | library | Source-only rich notice facts with field provenance and code masking | `classification_data.py`, `classification_validation.py` |
| `notice_matching.py` | library | Immutable exact-key candidate audit and corroborated K&L/warn-live benchmark matching | `build/classify/build_match_candidates.py`, `classification_validation.py` |

`dfm_em.py` is a port of the K&L replication package (`data/raw/kl_replication/`).
