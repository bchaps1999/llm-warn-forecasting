# code/

All project code. Scripts locate files only through `lib/project.py` (see its
docstring for the three-line bootstrap block every script starts with), so they
run from any working directory. Run everything with `.venv/bin/python` from the
repository root; commands below are root-relative.

| Folder | Role |
|---|---|
| `lib/` | Shared libraries: paths, constants, FRED/ALFRED I/O, K&L DFM port, WARN signal/forecast/sector-payroll pipelines, LLM classification helpers |
| `build/` | Source retrieval, forecast source manifests and LLM classification (writes `data/derived/`) |
| `explore/` | Coverage heatmaps, descriptive WARN-hat series and composition diagnostics (writes new folders under `output/`) |
| `run/` | Adopted analysis: aggregate/component forecasting, bottom-up sector payroll forecasting & placebos, evaluation, paper figures, OSCAR templates |
| `tests/` | Automated checks (`.venv/bin/python -m unittest discover -s code/tests -v`) |

## Files

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `lib/project.py` | library | Locate the repo root (folder holding AGENTS.md) and build data/output paths | every script |
| `lib/geography.py` | library | `US_STATE_ABBREV`, K&L 28 states as names and abbreviations | `build/get_ces_data.py`, `lib/notice_matching.py`, `lib/warn_signals.py` |
| `lib/sectors.py` | library | Canonical private CES partitions (2-, 4-, 10-way, Tradable/Nontradable) and K&L benchmark scoring map | `lib/classification_data.py`, `lib/warn_signals.py`, `lib/forecast_sources.py`, `lib/sector_payroll.py` |
| `lib/fred_io.py` | library | Immutable FRED and ALFRED vintage JSON retrieval helpers | `build/get_ces_data.py`, `build/get_macro_history.py`, `build/get_sector_ces.py`, `build/get_alfred_sector_ces.py` |
| `lib/alfred_vintages.py` | library | Origin-dated ALFRED CES payroll vintages and fixed-lag realizations without look-ahead | `build/get_alfred_sector_ces.py`, `run/run_sector_forecasts.py` |
| `lib/dfm_em.py` | library | K&L Kalman filter/smoother and EM estimation of the one-factor DFM | `lib/warn_factors.py` |
| `lib/warn_factors.py` | library | Guarded stationary AR(1) factors and composition residuals with observed masks | `lib/forecast_pipeline.py`, `lib/warn_reconstruction.py` |
| `lib/warn_reconstruction.py` | library | Count-scale common component (`fit_count_index`) from fitted log state workers | `explore/plot_hat_components.py`, `lib/forecast_pipeline.py`, `lib/sector_payroll.py`, `lib/sector_placebo.py` |
| `lib/warn_signals.py` | library | State support, conserved expected workers and matched CES monthly panels | `build/build_forecast_sources.py`, `explore/*.py`, `lib/forecast_sources.py`, `lib/warn_composition.py`, `run/*.py` |
| `lib/warn_history.py` | library | Historical notice preparation, date/count/missing masks and K&L overlap helpers | `lib/forecast_sources.py`, `lib/warn_signals.py`, `run/make_paper_figures.py` |
| `lib/warn_components.py` | library | Forecast-universe masks, employer-block placebo permutations, labelled subpanels and component cells (EXP-036/041) | `lib/forecast_sources.py`, `lib/sector_placebo.py`, `run/run_forecasts.py`, `run/make_paper_figures.py` |
| `lib/warn_composition.py` | library | Matched layoff shares and employment/intensity Shapley decomposition (EXP-021) | `explore/analyze_warn_composition.py` |
| `lib/var_model.py` | library | Masked OLS VAR(p) and Minnesota-prior BVAR(p) estimation and iterated forecasts | `lib/forecast_pipeline.py`, `lib/sector_payroll.py`, `lib/sector_placebo.py` |
| `lib/forecast_tests.py` | library | Clark–West and DM/HLN forecast-comparison tests with calendar-gap HAC | `lib/sector_payroll.py`, `lib/sector_placebo.py`, `run/evaluate_forecasts.py`, `run/evaluate_component_forecasts.py` |
| `lib/forecast_sources.py` | library | Origin-specific ragged source admission and component/group worker preparation | `run/run_forecasts.py`, `run/run_sector_forecasts.py`, `run/run_sector_placebos.py` |
| `lib/forecast_pipeline.py` | library | Origin-rebuilt factors/hats, exact labor-flow transformations and VAR(2) forecasts | `lib/sector_payroll.py`, `lib/sector_placebo.py`, `run/run_forecasts.py` |
| `lib/sector_payroll.py` | library | Origin-truncated sector WARN-hats, rolling sector CES payroll OLS/BVAR(2) forecasts and bottom-up evaluation (EXP-040/041) | `lib/sector_placebo.py`, `run/run_sector_forecasts.py`, `run/run_sector_placebos.py` |
| `lib/sector_placebo.py` | library | Employer-block Goods/Services random-split placebos for bottom-up payroll forecasting (EXP-041) | `run/run_sector_placebos.py` |
| `lib/paper_bottomup.py` | library | Bottom-up Goods/Services payroll paper tables, figures and self-checked cited numbers (EXP-043) | `run/make_paper_figures.py` |
| `lib/classification_data.py` | library | Masked notice packets, separated references, grouped splits, exports and metrics | `build/classify/*.py`, `lib/classification_*.py`, `lib/llm_classify.py`, `lib/notice_matching.py` |
| `lib/classification_scores.py` | library | Strict probability vectors, proper scores, rounding bounds and reliability | `lib/classification_data.py`, `lib/llm_classify.py` |
| `lib/classification_diagnostics.py` | library | Public benchmark strata, confusion/class balance and employer-group bootstrap stability | `build/classify/evaluate_classification.py` |
| `lib/classification_journal.py` | library | Locked SQLite WAL production ledger, durable dual-budget settlement and verified reuse | `build/classify/apply_production.py`, `build/classify/close_production_campaign.py` |
| `lib/classification_validation.py` | library | Rich source evidence alignment and immutable matched benchmark / production preparation | `build/classify/prepare_classification.py`, `build/classify/snapshot_notice_evidence.py` |
| `lib/llm_classify.py` | library | Typed Jev/chat backends, guarded execution and offline replay | `build/classify/apply_model.py`, `build/classify/apply_production.py`, `lib/classification_journal.py` |
| `lib/notice_evidence.py` | library | Source-only rich notice facts with field provenance and label masking | `lib/classification_data.py`, `lib/classification_validation.py` |
| `lib/notice_matching.py` | library | Exact-key K&L/LayoffData/warn-live candidate matching and corroborated benchmark pairs | `build/classify/build_match_candidates.py`, `lib/classification_validation.py` |
| `build/get_ces_data.py` | entry point | Download immutable state CES employment snapshots (BLS or FRED mirror; network) | manual |
| `build/get_macro_history.py` | entry point | Immutable pre-2000 FRED macro extension preserving frozen later parent (network) | manual |
| `build/get_sector_ces.py` | entry point | Immutable national SA CES sector payroll levels from FRED (network) | manual |
| `build/get_alfred_sector_ces.py` | entry point | Immutable ALFRED revision histories for USPRIV, USGOOD, CES0800000001 (network) | manual |
| `build/build_forecast_sources.py` | entry point | Convert register gap flags to coverage limits and freeze hashed historical forecast manifest | manual |
| `build/classify/snapshot_notice_evidence.py` | entry point | Freeze versioned raw source evidence from read-only warn-live SQLite | manual |
| `build/classify/build_match_candidates.py` | entry point | Build an immutable offline K&L/LayoffData or corroborated K&L/warn-live candidate bundle | manual |
| `build/classify/prepare_classification.py` | entry point | Prepare frozen masked, matched benchmark or complete rich warn-live packets | manual |
| `build/classify/select_refresh_notices.py` | entry point | Select new or evidence-changed notices after a warn-live refresh | manual |
| `build/classify/apply_model.py` | entry point | Guarded serial notice classification, dry run, offline replay and export | manual |
| `build/classify/apply_production.py` | entry point | Eight-worker production classification with SQLite WAL dual-budget ledger and reuse | manual |
| `build/classify/close_production_campaign.py` | entry point | Close a finished production campaign at its reconciled cumulative spend | manual |
| `build/classify/combine_predictions.py` | entry point | Merge earlier and refreshed predictions into one complete table with packet-hash checks | manual |
| `build/classify/evaluate_classification.py` | entry point | Evaluate classification predictions by split and reference provenance with bootstrap CIs | manual |
| `explore/map_warn_coverage.py` | entry point | Frozen warn-live state x year coverage and closure/layoff label heatmaps | manual |
| `explore/plot_hat_components.py` | entry point | Descriptive full-sample WARN-hat series for headline, T/NT and closure/layoff components | manual |
| `explore/analyze_warn_composition.py` | entry point | Diagnose tradable-share decline and employment-mix vs. intensity decomposition (EXP-021) | manual |
| `run/run_forecasts.py` | entry point | Origin-rebuilt aggregate/component WARN-hat VAR(2) forecasts, archived K&L and EXP-036 placebos | manual, `run/oscar/forecast_*.sbatch` |
| `run/evaluate_forecasts.py` | entry point | RMSPE ratios and Clark–West/DM tests by outcome, period and horizon | manual, `run/oscar/forecast_assemble.sbatch` |
| `run/evaluate_component_forecasts.py` | entry point | Placebo-rank Clark–West evaluation of EXP-036 component WARN-hat contrasts | manual, `run/oscar/forecast_assemble.sbatch` |
| `run/run_sector_forecasts.py` | entry point | Origin-truncated sector CES payroll forecasts and bottom-up aggregation (OLS, BVAR, AR+ICSA, Trailing12m; EXP-040/041) | manual |
| `run/run_sector_placebos.py` | entry point | Employer-block random-split placebos for bottom-up payrolls (EXP-041; supports `--origin-shard`) | manual, `run/oscar/sector_placebo_*.sbatch` |
| `run/make_paper_figures.py` | entry point | Paper figures, booktabs LaTeX tables and self-checked `paper_numbers.json` from saved outputs only | manual |
| `run/oscar/setup_python_env.sh` | shell script | Build the OSCAR `.venv` from pinned requirements (network: PyPI) | manual |
| `run/oscar/forecast_shards.sbatch` | Slurm template | Array over `run_forecasts.py --origin-shard` | `sbatch` |
| `run/oscar/forecast_assemble.sbatch` | Slurm template | Assemble `run_forecasts.py` checkpoints and run both evaluations | `sbatch` |
| `run/oscar/sector_placebo_shards.sbatch` | Slurm template | Array over `run_sector_placebos.py --origin-shard` | `sbatch` |
| `run/oscar/sector_placebo_assemble.sbatch` | Slurm template | Assemble `run_sector_placebos.py` checkpoints and summary | `sbatch` |
| `tests/build/__init__.py` | test | Package marker for unittest discovery | unittest |
| `tests/build/test_get_ces_data.py` | test | BLS batching, FRED mirror metadata, M13 exclusion and immutable source checks | unittest |
| `tests/build/test_warn_signals.py` | test | Probability conservation, archive gaps and denominator completeness | unittest |
| `tests/classify/__init__.py` | test | Package marker for unittest discovery | unittest |
| `tests/classify/classification_replay.json` | fixture | Offline Jev replies for classification integration tests | unittest |
| `tests/classify/test_classification_pipeline.py` | test | Packets, leakage, splits, transport, resume, export and scoring | unittest |
| `tests/classify/test_classification_journal.py` | test | Concurrent 100-row replay, cap/crash/usage/halt guards and verified reuse | unittest |
| `tests/classify/test_classification_scores.py` | test | Analytical log loss, Brier, weighting and probability coverage checks | unittest |
| `tests/classify/test_classification_diagnostics.py` | test | Group multiplicity, infinite-loss intervals, strata, exposure and CLI checks | unittest |
| `tests/classify/test_notice_evidence.py` | test | Rich production/benchmark identity, provenance, unlabelled export and immutable preparation | unittest |
| `tests/classify/test_notice_matching.py` | test | Candidate matching, ambiguity, leakage and provenance regressions | unittest |
| `tests/classify/test_probability_contract.py` | test | Forced probability contracts, prompt profiles and rounded Jev projection | unittest |
| `tests/lib/__init__.py` | test | Package marker for unittest discovery | unittest |
| `tests/lib/test_dfm_em.py` | test | Exact parity (<= 1e-12) and logdet stability for optimized 1-factor DFM Kalman/EM | unittest |
| `tests/lib/test_alfred_vintages.py` | test | Origin-dated ALFRED vintage cutoffs and future-revision no-look-ahead | unittest |
| `tests/lib/test_var_model.py` | test | Masked OLS VAR vs statsmodels and exclusion mask | unittest |
| `tests/lib/test_forecast_tests.py` | test | Clark–West and DM/HLN vs hand calculations | unittest |
| `tests/lib/test_forecast_pipeline.py` | test | Origin cutoff, archived K&L timing, rolling window, exact flows and calendar HAC | unittest |
| `tests/lib/test_warn_factors.py` | test | Synthetic factor recovery, constrained transition, missing/zero/calendar and numerical guards | unittest |
| `tests/lib/test_warn_reconstruction.py` | test | Hat arithmetic, fixed membership, affine invariance and calendar boundaries | unittest |
| `tests/lib/test_warn_components.py` | test | Universe rules, placebo permutations, subpanel timing, no look-ahead and component accounting | unittest |
| `tests/lib/test_warn_composition.py` | test | Synthetic composition and missingness identities | unittest |
| `tests/lib/test_warn_history.py` | test | Historical date/count/missing masks and overlap arithmetic | unittest |
| `tests/lib/test_sector_payroll.py` | test | Sector worker conservation, no-look-ahead poisoning, BVAR limits, bottom-up and Holm checks | unittest |
| `tests/lib/test_sector_placebo.py` | test | Employer-block Goods/Services permutation conservation and reproducibility | unittest |
| `tests/lib/test_paper_bottomup.py` | test | Bottom-up paper tables and self-checked number resolution in `paper_bottomup.py` | unittest |
| `tests/repo/__init__.py` | test | Package marker for unittest discovery | unittest |
| `tests/repo/test_repo_hygiene.py` | test | Layout, docstring, path and README hygiene checks | unittest |
| `tests/run/__init__.py` | test | Package marker for unittest discovery | unittest |
| `tests/run/test_evaluate_component_forecasts.py` | test | Synthetic placebo ranks, accounting exclusion, Holm bound and EXP-036 decision rules | unittest |
| `tests/run/test_make_paper_figures.py` | test | Synthetic table building, n/agreement checks, booktabs writer and cited-number self-check | unittest |
