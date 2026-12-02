# output/

Generated figures, tables and reports. Compact summary tables, configurations, diagnostics, paper fragments and reports are tracked in Git; large reproducible per-origin checkpoints, raw forecast-error CSVs and placebo prediction arrays stay local (see `.gitignore`; SHA-256 hashes recorded in `notes/experiments/`). Pre-EXP-033 legacy figures and tables were pruned on 2026-12-02 (restorable from commit `409e6a3`; see `notes/code_retirement.md`).

| Path | Contents | Written by |
|---|---|---|
| `figures/coverage/exp033/` | State × year register coverage heatmap (PDF/PNG) | `code/explore/map_warn_coverage.py` |
| `figures/composition/exp021_checked/` | EXP-021 tradable-share decline accounting plots | `code/explore/analyze_warn_composition.py` |
| `figures/paper/<label>/` | Paper figures (PDF/PNG); current revision `exp043/` (previous `exp037/` frozen) | `code/run/make_paper_figures.py` |
| `tables/classification/` | `exp018_jev_full/` (K&L benchmark), `exp018_naics_strata.csv`; local production journals in `exp019_jev_full/` and `exp034_jev_refresh/` (git-ignored) | `code/build/classify/*.py` |
| `tables/coverage/exp033/` | Register coverage audit tables | `code/explore/map_warn_coverage.py` |
| `tables/composition/exp021_checked/` | EXP-021 Shapley & composition tables | `code/explore/analyze_warn_composition.py` |
| `tables/signals/exp035_hat_components*/` | Descriptive full-sample headline, T/NT and closure WARN-hat series | `code/explore/plot_hat_components.py` |
| `tables/state_panel/exp038_full/` | Frozen EXP-038 state-panel breadth vs. scale results (code retired at `409e6a3`) | retired `code/run/run_state_panel.py` |
| `tables/forecasts/exp036_full/` | EXP-036 component-hat forecast errors, evaluation, placebo primary table, alignment and configuration | `code/run/run_forecasts.py`, `evaluate_forecasts.py`, `evaluate_component_forecasts.py` |
| `tables/forecasts/exp039_core/` | Frozen EXP-039 national breadth evaluation summaries (code retired at `409e6a3`) | retired `code/run/evaluate_breadth_forecasts.py` |
| `tables/forecasts/exp040_gate1/` | EXP-040 Gate 1 sector payroll forecast summaries and diagnostics | `code/run/run_sector_forecasts.py` |
| `tables/forecasts/exp041_stage1/`, `exp041_stage2a_bench/` | EXP-041 bottom-up payroll summaries (2-, 4-, 10-way; OLS, BVAR, AR+ICSA, Trailing12m) | `code/run/run_sector_forecasts.py` |
| `tables/forecasts/exp041_stage2b_placebo/` | EXP-041 Stage 2B OSCAR employer-block random-split placebo summaries, accounting, real forecasts and diagnostics | `code/run/run_sector_placebos.py` |
| `tables/forecasts/exp042_placebo_twoway_999/`, `exp042_placebo_fourgroup_999/` | EXP-042 clean 999-draw OSCAR employer-block random-split placebos (2-way primary, 4-group secondary) | `code/run/run_sector_placebos.py` |
| `tables/forecasts/exp042_warnlag1/`, `exp042_alfred/` | EXP-042 uniform $T-2$ WARN publication-lag and origin-dated ALFRED real-time CES payroll robustness summaries | `code/run/run_sector_forecasts.py` |
| `tables/paper/<label>/` | Paper CSVs, booktabs `.tex` fragments, and self-checked `paper_numbers.json` (current `exp043/`, `1,177` numbers; `exp037/` frozen) | `code/run/make_paper_figures.py` |
| `reports/` | Classification benchmark scores (`exp018_full_scores.json`, `exp034_refresh_summary.json`, `exp042_goods_services_scores.json`), supplementary forecast comparisons (`exp036_supplementary_comparisons.csv`), historical verification JSONs/MDs, and git-ignored run logs (`logs/`) | evaluation & audit scripts |
