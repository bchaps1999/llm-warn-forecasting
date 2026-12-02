# code/lib/

Shared libraries. Modules here only define functions and constants: no argument
parsing, no `__main__` blocks. Scripts reach them through the bootstrap block
documented in `project.py`; modules in this folder import each other directly.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `warn_reconstruction.py` | library | Positive-log count factors and fixed-universe count-scale common components | forecast_pipeline.py |
| `forecast_sources.py` | library | Origin-specific source admission, matched rates and conserved four worker shares | run/run_forecasts.py |
| `warn_components.py` | library | Forecast-universe masks, fixed placebo permutations, past-only labelled subpanels and component worker cells (EXP-036) | `forecast_sources.py`, `run/make_paper_figures.py` |
| `warn_factors.py` | library | Unit-variance AR(1) factors and conditional posterior errors with globally constrained transition M-step, bounded PCA initialization, likelihood guard, state exclusions and composition residuals | build/build_warn_signals.py |
| `project.py` | library | Repository root (folder holding AGENTS.md) and `path`, `data_raw`, `data_derived`, `output` helpers | every script |
| `geography.py` | library | `US_STATE_ABBREV`, `KL_STATE_NAMES`, `KL_STATE_ABBREVS` (K&L 28 states) | build, explore and run scripts |
| `sectors.py` | library | `get_ces_sector_from_label`, `get_supersector`, goods/services and tradable/non-tradable CES sector lists | `classification_data.py` |
| `dfm_em.py` | library | K&L one-factor DFM: autocovariances, initial guess, Kalman smoother, EM | `warn_factors.py` |
| `var_model.py` | library | VAR(p) with constant by OLS on an explicit row mask, so excluded months (2020–21) never enter estimation | `run/run_forecasts.py` |
| `forecast_tests.py` | library | One-sided Clark–West and DM/HLN tests with horizon-matched HAC lags | `run/evaluate_forecasts.py` |
| `classification_data.py` | library | Masked packets, source adapters, grouped splits, frozen bundles, compatibility exports and evaluation | `build/classify/*.py` |
| `llm_classify.py` | library | Typed Jev/chat requests, strict responses, guarded serial execution and offline replay | `build/classify/apply_model.py` |
| `classification_journal.py` | library | Single-coordinator SQLite WAL reservations/settlement, bounded HTTP concurrency and exact verified prior-run reuse | build/classify/apply_production.py |
| `classification_recovery.py` | library | Offline credit-only clearance requiring verified positive balance, fixed project/run locks, preserved accounting and recovery audit | build/classify/clear_credit_halt.py |
| `notice_matching.py` | library | Immutable exact-key candidate audit and corroborated warn-live adoption with separate references | `build/classify/build_match_candidates.py`, `classification_aggregation.py` (no-replace publisher) |
| `classification_scores.py` | library | Strict vectors, proper scores, rounding bounds, reliability and expected worker shares | classification evaluator and model parser |
| `classification_diagnostics.py` | library | Public benchmark strata, confusion/class balance and employer-group bootstrap sampling stability with explicit infinity handling | build/classify/evaluate_classification.py |
| `classification_aggregation.py` | library | Hard and expected monthly worker totals with unallocated mass | build/classify/aggregate_classification.py |
| `probability_sensitivity.py` | library | Fixed uniform-mixture score sensitivity without fitting or adoption | explore/audit_probability_adjustments.py |
| `notice_evidence.py` | library | Source-only rich notice facts with field provenance and code masking | classification_data.py, classification_validation.py |
| `classification_validation.py` | library | Shared rich evidence, complete unlabelled warn-live production and matched full/labelled/paired benchmark preparation | build/classify/prepare_classification.py |
| `warn_signals.py` | library | Balanced/ragged archive support, conserved probability workers and matched CES intensity panels | build/build_warn_signals.py |
| `classification_retry.py` | library | Locked one-attempt credit-decline recovery with retained old caps, raw-response verification and new merged lineage | build/classify/recover_credit_declines.py |
| `warn_composition.py` | library | Matched WARN shares, employment/intensity accounting and fixed geographic sensitivities | explore/analyze_warn_composition.py |
| `vacancies.py` | library | Frozen FRED retrieval with optional request pacing, exact four-group accounting and vacancy level aggregation | explore/plot_sector_vacancies.py |
| `forecast_pipeline.py` | library | Exact flows, origin-truncated factors, rolling VAR, hat-sector and combined-aggregate models with archived K&L forecasts | run/run_forecasts.py |
| `warn_history.py` | library | Historical state-month count support and K&L overlap diagnostics | explore/audit_warn_history.py, warn_signals.py, build/build_warn_signals.py, run/make_paper_figures.py |
| `warn_breadth.py` | library | Deterministic real-time `firm_id_clean` and state-month breadth/scale aggregators (firms, 1/HHI, workplace counties, sector breadth) | `run/run_state_panel.py` |
| `state_panel.py` | library | Two-way FE OLS with Driscoll–Kraay, two-way clustered, and state-clustered SEs | `run/run_state_panel.py` |
| `sector_payroll.py` | library | Origin-truncated sector WARN-hats, rolling sector CES payroll VAR(2) forecasts, and Gate 1 evaluation | `run/run_sector_forecasts.py` |
| `sector_placebo.py` | library | Employer-block Goods/Services random-split placebos for bottom-up payroll forecasting (EXP-041 Stage 2B) | `run/run_sector_placebos.py` |

`dfm_em.py` is a port of the K&L replication package (`data/raw/kl_replication/`).
