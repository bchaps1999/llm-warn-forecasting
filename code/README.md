# code/

All project code. Scripts locate files only through `lib/project.py` (see its
docstring for the three-line bootstrap block every script starts with), so they
run from any working directory. Run everything with `.venv/bin/python` from the
repository root; commands below are root-relative.

| Folder | Role |
|---|---|
| `lib/` | Shared libraries: paths, constants, K&L DFM port, WARN signal and forecast pipelines, LLM classification helpers |
| `build/` | Source retrieval, WARN signal panels, forecast source manifests and LLM classification (writes `data/derived/`) |
| `explore/` | Diagnostics, audits and descriptive plots (writes new folders under `output/`) |
| `run/` | Adopted analysis: forecasting exercise, evaluation, paper figures, OSCAR templates |
| `tests/` | Automated checks (`.venv/bin/python -m unittest discover -s code/tests -v`) |

## Files

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `tests/lib/test_warn_reconstruction.py` | test | Hat arithmetic, fixed membership, affine invariance and calendar boundaries | unittest |
| `lib/warn_reconstruction.py` | library | Count-scale common component from fitted log state workers | lib/forecast_pipeline.py |
| `build/get_macro_history.py` | entry point | Immutable pre2000 macro extension preserving later parent | manual |
| `lib/forecast_sources.py` | library | Origin-specific source admission and four worker shares | run/run_forecasts.py |
| `lib/warn_components.py` | library | Forecast-universe masks, placebo permutations, labelled subpanels and component cells (EXP-036) | lib/forecast_sources.py, run/make_paper_figures.py |
| `lib/project.py` | library | Locate the repo root (folder holding AGENTS.md) and build data/output paths | every script |
| `lib/geography.py` | library | `US_STATE_ABBREV`, K&L 28 states as names and abbreviations | build, explore, run scripts |
| `lib/sectors.py` | library | NAICS label to CES sector map; goods/services and tradable/non-tradable lists | `lib/classification_data.py` |
| `lib/dfm_em.py` | library | K&L Kalman filter/smoother and EM estimation of the one-factor DFM | `lib/warn_factors.py` |
| `lib/var_model.py` | library | Masked OLS VAR fit and forecasts | `run/run_forecasts.py` |
| `lib/forecast_tests.py` | library | Clark–West and DM/HLN forecast-comparison tests | `run/evaluate_forecasts.py` |
| `lib/classification_data.py` | library | Masked notice packets, separated references, grouped splits, exports and metrics | `build/classify/*.py` |
| `lib/llm_classify.py` | library | Typed Jev/chat backends, guarded execution and offline replay | `build/classify/apply_model.py` |
| `lib/notice_matching.py` | library | Exact-key candidate audit; snapshot row IDs and unaudited date roles | `build/classify/build_match_candidates.py` |
| `lib/classification_scores.py` | library | Strict vectors, proper scores, reliability and expected worker shares | classification evaluator and model parser |
| `lib/classification_diagnostics.py` | library | Public benchmark strata, confusion/class balance and employer-group bootstrap sampling stability | build/classify/evaluate_classification.py |
| `lib/classification_recovery.py` | library | Credit-only audited halt reset preserving jobs, receipts and charges | build/classify/clear_credit_halt.py |
| `build/classify/clear_credit_halt.py` | entry point | Free verified provider credit check and explicit safe halt clearance | manual |
| `tests/classify/test_classification_recovery.py` | test | Credit-only/funding/schema/lock guards and unchanged accounting | unittest |
| `lib/classification_journal.py` | library | Locked SQLite production ledger, durable reservations/settlement and exact prior-run reuse | build/classify/apply_production.py |
| `build/classify/apply_production.py` | entry point | Eight HTTP workers under local/global budgets with canary resume and periodic exports | manual |
| `build/classify/close_production_campaign.py` | entry point | Close a finished campaign at its reconciled cumulative total | manual |
| `build/classify/select_refresh_notices.py` | entry point | Select new or evidence-changed notices after a warn-live refresh | manual |
| `build/classify/combine_predictions.py` | entry point | Merge earlier and refreshed predictions into one complete table | manual |
| `tests/classify/test_classification_journal.py` | test | Concurrent 100-row replay, cap/crash/usage/halt guards and verified reuse | unittest |
| `lib/classification_aggregation.py` | library | Hard and expected monthly worker totals with unallocated mass | build/classify/aggregate_classification.py |
| `build/classify/aggregate_classification.py` | entry point | Allocate hard and expected workers by explicit date role with accounting | manual |
| `tests/classify/test_classification_scores.py` | test | Analytical log loss, Brier, weighting and probability coverage checks | unittest |
| `tests/classify/test_classification_diagnostics.py` | test | Group multiplicity, infinite-loss intervals, strata, exposure and optional evaluation CLI checks | unittest |
| `tests/classify/test_probability_contract.py` | test | Forced contracts, rounded Jev projection and monthly mass conservation | unittest |
| `build/classify/build_match_candidates.py` | entry point | Build an immutable offline K&L/LayoffData candidate bundle | manual |
| `tests/classify/test_notice_matching.py` | test | Candidate matching, ambiguity, leakage and provenance regressions | unittest |
| `build/get_ces_data.py` | entry point | Download CES employment by state and supersector (BLS API) | manual |
| `build/classify/prepare_classification.py` | entry point | Prepare frozen masked, matched benchmark or complete rich warn-live packets with separate references | manual |
| `build/classify/apply_model.py` | entry point | Guarded notice-specific classification, dry run/replay and explicit export | manual |
| `build/classify/evaluate_classification.py` | entry point | Evaluate by split and reference provenance | manual |
| `explore/map_warn_coverage.py` | entry point | Frozen warn-live state x year coverage and closure/layoff label heatmaps | manual |
| `explore/plot_hat_components.py` | entry point | Descriptive full-sample WARN-hat series for headline, T/NT and closure/layoff components | manual |
| `run/run_forecasts.py` | entry point | Rebuilt per-origin masked factors/VAR and archived K&L benchmarks; frozen sources and checkpoints | manual |
| `run/evaluate_forecasts.py` | entry point | RMSPE ratios and Clark–West/DM tests by outcome, period and horizon for one run | manual |
| `run/evaluate_component_forecasts.py` | entry point | Placebo-rank Clark–West evaluation of component WARN-hat contrasts (EXP-036) | manual |
| `run/oscar/setup_python_env.sh` | shell script | Build the OSCAR `.venv` from pinned requirements (network: PyPI) | manual |
| `run/oscar/forecast_shards.sbatch` | Slurm template | Array over `run_forecasts.py --origin-shard` | manual |
| `run/oscar/forecast_assemble.sbatch` | Slurm template | Assemble checkpoints and run both evaluations | manual |
| `build/build_forecast_sources.py` | entry point | Register-based coverage limits and hashed historical forecast source manifest | manual |
| `tests/lib/test_warn_components.py` | test | Universe rules, placebo permutations, subpanel timing, no look-ahead and component accounting | unittest |
| `tests/run/test_evaluate_component_forecasts.py` | test | Synthetic placebo ranks, accounting exclusion, Holm bound and EXP-036 decision rules | unittest |
| `tests/run/__init__.py` | test | Package marker for unittest discovery | unittest |
| `run/make_paper_figures.py` | entry point | Paper figures, LaTeX tables and self-checked `paper_numbers.json` from saved classification, hat-series and forecast outputs (no fits, no network) | manual |
| `tests/run/test_make_paper_figures.py` | test | Synthetic table building, n/agreement checks, LaTeX writer and cited-number self-check | unittest |
| `tests/classify/__init__.py` | library | Enable unittest discovery | unittest |
| `tests/classify/classification_replay.json` | fixture | Offline classified and abstained Jev replies | classification integration test |
| `tests/classify/test_classification_pipeline.py` | test | Packets, leakage, splits, transport, resume, export and scoring | unittest |
| `tests/lib/__init__.py` | test | Package marker for unittest discovery | unittest |
| `tests/lib/test_var_model.py` | test | Masked VAR vs statsmodels; exclusion mask | `.venv/bin/python -m unittest discover -s code/tests -v` |
| `tests/lib/test_forecast_tests.py` | test | CW and DM vs hand calculations | `.venv/bin/python -m unittest discover -s code/tests -v` |
| `tests/repo/__init__.py` | test | Package marker for unittest discovery | unittest |
| `tests/repo/test_repo_hygiene.py` | test | Layout, docstring, path and README checks | `.venv/bin/python -m unittest discover -s code/tests -v` |
| `lib/probability_sensitivity.py` | library | Fixed uniform-mixture score sensitivity without fitting | explore/audit_probability_adjustments.py |
| `explore/audit_probability_adjustments.py` | entry point | Audit predeclared probability mixtures on frozen score reports | manual |
| `tests/classify/test_probability_sensitivity.py` | test | Mixture algebra, coverage and unchanged NAICS argmax | unittest |
| `lib/notice_evidence.py` | library | Rich source notice facts with provenance and label masking | classification preparation |
| `lib/classification_validation.py` | library | Shared rich evidence and immutable matched benchmark/complete unlabelled production preparation | build/classify/prepare_classification.py |
| `build/classify/snapshot_notice_evidence.py` | entry point | Freeze versioned raw source evidence from read-only SQLite | manual |
| `tests/classify/test_notice_evidence.py` | test | Rich production/benchmark identity, provenance, unlabelled export and immutable preparation | unittest |
| `lib/classification_retry.py` | library | Locked manual credit recovery, exact requests and merged prediction lineage | build/classify/recover_credit_declines.py |
| `build/classify/recover_credit_declines.py` | entry point | Sequential bounded recovery of confirmed credit declines | manual |
| `tests/classify/test_classification_retry.py` | test | Offline recovery identity, accounting and immutable history | unittest |
| `lib/warn_composition.py` | library | Matched layoff shares and employment/intensity decomposition | explore/analyze_warn_composition.py |
| `explore/analyze_warn_composition.py` | entry point | Diagnose tradable-share decline and measurement sensitivities | manual |
| `tests/lib/test_warn_composition.py` | test | Synthetic composition and missingness identities | unittest |

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `tests/build/test_get_ces_data.py` | test | BLS batching, M13 exclusion and immutable source checks | unittest |
| `tests/build/__init__.py` | test | Build-test package marker | unittest |

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `lib/warn_factors.py` | library | Guarded AR1 descriptive factors and residual composition with observed masks | build/build_warn_signals.py |
| `tests/lib/test_warn_factors.py` | test | Synthetic factor recovery, missing/zero/calendar and numerical guards | unittest |
| `lib/warn_signals.py` | library | State support, conserved expected workers and matched employment rates | build/build_warn_signals.py |

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `tests/build/test_build_warn_signals.py` | test | End-to-end synthetic source accounting and signal plots | unittest |
| `tests/build/test_warn_signals.py` | test | Probability conservation, archive gaps and denominator completeness | unittest |

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `build/build_warn_signals.py` | entry point | Comparable descriptive WARN factors and verified saved-factor redraws | manual |
| `explore/plot_sector_vacancies.py` | entry point | Selected-state WARN and national sector vacancies; dated FRED snapshots | manual |
| `explore/verify_forecast_run.py` | entry point | Independent saved-error evaluation and source/cutoff checks | manual |
| `explore/audit_warn_history.py` | entry point | Audit ragged WARN history against K&L inputs | manual |
| `explore/verify_warn_history.py` | entry point | Independent raw-notice historical rate/mask/accounting and balanced-default regression verification | manual |
| `lib/vacancies.py` | library | Shared FRED retrieval and conserved four-group WARN/vacancy comparisons | explore/plot_sector_vacancies.py |
| `tests/lib/test_vacancies.py` | test | Exact four-group conservation and missing retail checks | unittest |
| `lib/forecast_pipeline.py` | library | Rebuilt vintage inputs, factors, macro transformations and VAR output | run/run_forecasts.py |
| `lib/warn_history.py` | library | Historical state-month count support and K&L overlap | explore/audit_warn_history.py, run/make_paper_figures.py |
| `tests/lib/test_forecast_pipeline.py` | test | Origin cutoff, archived K&L timing, missing calendar and model nesting checks | unittest |
| `tests/lib/test_warn_history.py` | test | Historical date/count/missing masks and overlap arithmetic | unittest |
| `build/get_state_macro.py` | entry point | Immutable SA state CES Total Private and SA state LAUS unemployment FRED pull (network) | manual |
| `lib/warn_breadth.py` | library | Deterministic real-time `firm_id_clean` and state-month breadth/scale aggregators | run/run_state_panel.py |
| `lib/state_panel.py` | library | Two-way FE OLS with Driscoll–Kraay, two-way clustered and state-clustered SEs | run/run_state_panel.py |
| `run/run_state_panel.py` | entry point | EXP-038 state-panel mechanism regressions (SA CES & LAUS, full admissible panel including zeros) | manual |
| `tests/lib/test_warn_breadth.py` | test | Real-notice false-split/false-merge fixtures for `firm_id_clean` and breadth accounting | unittest |
| `tests/lib/test_state_panel.py` | test | Two-way FE OLS vs statsmodels and COVID-gap Driscoll–Kraay lag isolation | unittest |
| `run/evaluate_breadth_forecasts.py` | entry point | EXP-039 national breadth-vs-scale evaluation (DM/HLN, bootstrap CW, Holm, encompassing, flows, LOYO) | manual |
| `tests/lib/test_breadth_forecasts.py` | test | EXP-039 no-look-ahead (T and T-2), cell-mask parity, Baseline/Agg invariance and flow outputs | unittest |
| `build/get_sector_ces.py` | entry point | Immutable national SA CES sector payroll levels (Goods/Services and four groups) from FRED (network) | manual |
| `lib/sector_payroll.py` | library | Origin-truncated sector WARN-hats, rolling sector CES payroll VAR(2) forecasts and Gate 1 evaluation | run/run_sector_forecasts.py |
| `run/run_sector_forecasts.py` | entry point | EXP-040 Gate 1 sector-specific CES payroll forecasts with Goods/Services and four-group WARN-hats | manual |
| `tests/lib/test_sector_payroll.py` | test | EXP-040 Goods/Services conservation, no-look-ahead poisoning, future-panel guard and Holm adjustment | unittest |
| `lib/sector_placebo.py` | library | Employer-block Goods/Services random-split placebos for bottom-up payroll forecasting (EXP-041 Stage 2B) | run/run_sector_placebos.py |
| `run/run_sector_placebos.py` | entry point | EXP-041 Stage 2B employer-block random-split placebos for two-way bottom-up payrolls | manual, OSCAR Slurm |
| `run/oscar/sector_placebo_shards.sbatch` | Slurm template | Array over `run_sector_placebos.py --origin-shard` | manual |
| `run/oscar/sector_placebo_assemble.sbatch` | Slurm template | Assemble EXP-041 Stage 2B placebo checkpoints and summary | manual |
| `tests/lib/test_sector_placebo.py` | test | EXP-041 Stage 2B employer-block Goods/Services permutation conservation and reproducibility | unittest |
