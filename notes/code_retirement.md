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
