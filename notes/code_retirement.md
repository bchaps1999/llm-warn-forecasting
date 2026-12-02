# Code retirement log

**Policy.** The code tree holds only what the current workflow runs (see [AGENTS.md](../AGENTS.md)). Superseded code is removed with `git rm` and restored from Git history: `git show <commit>:<old path> > <old path>`.

## 2026-10-02 layout migration (EXP-004)

Every old path below is present in commit `c68dfdb` (main). Restore with `git show c68dfdb:<old path>`.

### Removed

| Old path | Used by | Why removed |
|---|---|---|
| `code/analysis/archive/compare_series.py` | earlier series comparisons | superseded exploration |
| `code/analysis/archive/forecasting_exercise_dfm_sectors.py` | sector-DFM forecast variant (outputs `output/tables/forecasts/*_dfm_sectors.csv`) | folded into `run_forecasts.py` model set |
| `code/analysis/archive/plot_best_model_focus.py`, `plot_dfm_sector_forecasts.py`, `plot_forecast_comparison.py`, `plot_model_comparison.py`, `visualize_forecast.py` | earlier paper figures (now `output/figures/archive/`) | replaced by `make_paper_figures.py` |
| `code/analysis/dfm/modules/__init__.py` | package marker | modules moved to `code/lib/` |
| `run_pipeline.py` | build runner | rewritten as `code/build/run_build.py` |

### Moved or renamed

| Old path | New path |
|---|---|
| `code/analysis/dfm/modules/dfm_em_module.py` | `code/lib/dfm_em.py` |
| `code/analysis/dfm/modules/seasonal_module.py` | `code/lib/seasonal.py` |
| `code/analysis/dfm/modules/fcast_eval_module.py` | `code/lib/fcast_eval.py` (not imported) |
| `code/build/enhance/llm_classify.py` | `code/lib/llm_classify.py` |
| `code/build/enhance/{tune,test,try,apply}_model.py`, `prompts/` | `code/build/classify/` |
| `code/build/clean_data.py` | `code/build/clean_warn_data.py` |
| `code/build/seasonal_adjustment.py` | `code/build/seasonal_adjust_series.py` |
| `code/build/national_aggregate.py` | `code/build/build_national_aggregate.py` |
| `code/analysis/forecasting_exercise.py` | `code/run/run_forecasts.py` |
| `code/analysis/generate_paper_figures.py` | `code/run/make_paper_figures.py` |
| `code/analysis/dfm/warn_dfm_program.py` | `code/run/estimate_warn_factor.py` |
| `code/analysis/dfm/visualize_state_factor.py` | `code/explore/plot_state_factor.py` |
| `code/explore/sector_pca_supply_chain.py` | `code/explore/estimate_sector_factor.py` |
| `code/build/enhance/results/*.csv` | `output/tables/classification/` |
| `results/analysis/forecasts/*` | `output/tables/forecasts/` |
| `results/analysis/figures/paper/*`, `archive/*` | `output/figures/paper/`, `output/figures/archive/` |
| `results/explore/figures/*` | `output/figures/explore/` (CSVs to `output/tables/explore/`) |
| `results/dfm/figures/*`, `results/dfm/warn_dfm_results.csv` | `output/figures/dfm/`, `output/tables/dfm/` |
| `results/build/aggregate/*.csv` | `data/derived/aggregate/` (now untracked; restore from `c68dfdb`) |
| `paper/*` LaTeX build products | untracked (still on disk) |

Never-tracked data moved with plain `mv`: `data/clean` → `data/derived/clean`, `data/processed` → `data/derived/explore`, `data/factor` → `data/raw/kl_factor`, `attic/KL_JAE_rep_files` → `data/raw/kl_replication`.

## 2026-10-06 — EXP-009 classification replacement

Last committed old code: `8148c46`. Retire `code/build/classify/{tune_model,try_model,test_model}.py` and the entire `prompts/` directory; rewrite `apply_model.py` and `code/lib/llm_classify.py` with the common packet/runner/backends pipeline. Old code used by EXP-001 (retrospective), preserved historical prediction/tuning outputs unchanged. Restore an old path using `git show 8148c46:<path>`. No copy is kept active. Cleaner no longer feeds historical predictions into clean inputs; build runner no longer invokes paid classification implicitly.

## 2026-10-07 rebuilt forecast pathway (EXP-025)

`code/run/run_forecasts.py` prior38-model implementation replaced in-place by rebuilt frozen-panel workflow. Last commit containing old implementation:535d2d0. Used EXP-002/005 historical runs; frozen results remain. Restore with `git show 535d2d0:code/run/run_forecasts.py > code/run/run_forecasts.py`. Existing AR1/VAR helpers retained; no duplicate active forecast entrypoint.

## 2026-11-01 — legacy LayoffData/Gemini pipeline and old paper sources (EXP-037)

Last commit containing the retired files: `123a9b9`. Restore any path with `git show 123a9b9:<path> > <path>`. No copy is kept active; frozen outputs they wrote stay in `output/figures/{explore,dfm,paper,archive}/`, `output/tables/{explore,dfm}/` and `data/derived/{clean,aggregate,explore}/`.

| Path | Used by | Why retired |
|---|---|---|
| `code/build/run_build.py`, `clean_warn_data.py`, `aggregate_state_data.py`, `aggregate_sector_data.py`, `seasonal_adjust_series.py`, `build_national_aggregate.py` | EXP-001, EXP-002, EXP-005 (LayoffData build, CES-weighted sector series, K&L seasonal adjustment) | Superseded by warn-live signal and forecast-source builds (EXP-020, EXP-026, EXP-033/036); no live caller |
| `code/explore/plot_industry_trends.py`, `plot_data_quality.py`, `plot_classification_metrics.py`, `plot_state_factor.py`, `check_correlation.py`, `estimate_sector_factor.py` | EXP-001/002 figures and diagnostics | Read only retired LayoffData/Gemini outputs |
| `code/run/estimate_warn_factor.py` | K&L DFM program on the legacy state panel | Superseded by origin-fitted factors in `lib/warn_factors.py` and `lib/warn_reconstruction.py` |
| `code/lib/seasonal.py` | the retired scripts above | No remaining importer |
| `code/lib/fcast_eval.py` | none (reference port) | Never imported |
| `paper/draft.tex` | earlier referee report and proposal | Not part of the revised paper (DEC-031) |
| `paper/template.tex` | unrelated slide template | Not part of this project's paper |

## 2026-11-01 — legacy forecast plotting library (EXP-037)

`code/lib/forecast_plots.py` (introduced `03aca1a`; last commit containing it `65546e6`) drew the EXP-025–EXP-032 rebuilt-run RMSPE panels for the old `make_paper_figures.py`, which EXP-037 rewrote in place to build the revised paper's figures, tables and checked numbers from saved outputs. No other importer. Restore with `git show 65546e6:code/lib/forecast_plots.py > code/lib/forecast_plots.py` (and the old entry point with `git show 65546e6:code/run/make_paper_figures.py`). Frozen figures it wrote stay under `output/figures/forecasts/`.

## 2026-12-02 — Post-EXP-041 codebase & legacy output cleanup

Last commit containing all retired files below: `409e6a3`. Restore any path with `git show 409e6a3:<path> > <path>`. `fetch_series` moved from `lib/vacancies.py` to `lib/fred_io.py`, and `GROUPS` moved to `lib/sectors.py`.

### Retired code (27 files)

| Path | Used by | Why retired |
|---|---|---|
| `code/build/get_state_macro.py`, `code/lib/warn_breadth.py`, `code/lib/state_panel.py`, `code/run/run_state_panel.py`, `code/run/evaluate_breadth_forecasts.py`, `code/tests/lib/test_warn_breadth.py`, `code/tests/lib/test_state_panel.py`, `code/tests/lib/test_breadth_forecasts.py` | EXP-038 (state-panel breadth) and EXP-039 (national breadth forecasts) | EXP-039 stopped at Gate 2 (`AggHat` strictly encompasses `FirmHat`); user chose to retire breadth code to Git history; compact summaries remain in `output/tables/state_panel/exp038_full/` and `output/tables/forecasts/exp039_core/` |
| `code/build/classify/clear_credit_halt.py`, `code/build/classify/recover_credit_declines.py`, `code/lib/classification_recovery.py`, `code/lib/classification_retry.py`, `code/tests/classify/test_classification_recovery.py`, `code/tests/classify/test_classification_retry.py` | EXP-019 one-shot OpenRouter credit-outage recovery | Production campaign completed and closed (DEC-028); recovery lineage recorded in `output/reports/classification/` |
| `code/build/classify/aggregate_classification.py`, `code/lib/classification_aggregation.py` | EXP-013 standalone monthly allocation prototype | Never fed forecasting pipeline (`warn_signals.py` handles probability allocation) |
| `code/explore/audit_probability_adjustments.py`, `code/lib/probability_sensitivity.py`, `code/tests/classify/test_probability_sensitivity.py` | EXP-015 un-adopted uniform-mixture sensitivity | Not adopted; frozen scores retained in `output/reports/classification/exp015_*.json` |
| `code/build/build_warn_signals.py`, `code/tests/build/test_build_warn_signals.py` | EXP-020 / EXP-026 full-sample rate-factor descriptive builder | Superseded by `plot_hat_components.py` and origin-rebuilt count-hats (EXP-035/036/041) |
| `code/explore/plot_sector_vacancies.py`, `code/lib/vacancies.py`, `code/tests/lib/test_vacancies.py` | EXP-022 / EXP-024 WARN vs. national JOLTS plots | Superseded descriptive diagnostic; `fetch_series` moved to `lib/fred_io.py`, `GROUPS` to `lib/sectors.py` |
| `code/explore/audit_warn_history.py`, `code/explore/verify_warn_history.py`, `code/explore/verify_forecast_run.py` | EXP-023 / EXP-025–032 historical audits | Pre-EXP-036 audits (did not cover EXP-036 components or EXP-040/041 bottom-up payrolls) |

### Pruned legacy non-code artifacts and pre-EXP-033 outputs (restorable from `409e6a3`)

- `paper/llm_warn_forecasting.pdf` (3.7 MB pre-audit Jan 2026 PDF).
- Pre-EXP-033 figure folders: `output/figures/{archive,dfm,explore,vacancies,history,signals,forecasts}`, `output/figures/composition/exp021_decline`, and legacy top-level `output/figures/paper/*` (keeping `output/figures/paper/exp037/`, `output/figures/coverage/exp033/`, `output/figures/composition/exp021_checked/`).
- Pre-EXP-033 table folders: `output/tables/{dfm,explore,vacancies,history}`, `output/tables/coverage/exp023_start_options`, `output/tables/composition/exp021_decline`, `output/tables/signals/exp020_*` & `exp026_*`, `output/tables/forecasts/{2025-12-12_full,2026-10-02_*,exp025_*,exp027_*,exp028_*,exp029_*,exp032_*,exp036_pilot_*}`, and `output/tables/classification/{exp009..exp017_*,exp018_full_dry,test_metrics.csv,test_predictions.csv,tuning_results.csv}` (keeping `exp018_jev_full`, `exp018_naics_strata.csv`, `exp019_jev_full`, `exp034_jev_refresh`).
