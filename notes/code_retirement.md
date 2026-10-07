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
