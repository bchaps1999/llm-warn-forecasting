# WARN sectoral layoff notices and labor market forecasts

## Question

Do industry-level WARN layoff notices, classified into NAICS sectors by an LLM,
improve pseudo-real-time forecasts of the unemployment rate and private payroll
growth beyond the aggregate WARN factor of Krolikowski & Lunsford (2024, JAE;
"K&L")? Notices come from frozen `warn-live` snapshots and are classified into
20-sector probability vectors with TypeSafe Jev 1.13; K&L-style count-scale
WARN-hats are rebuilt strictly from data through $T-1$ at each forecast origin
and evaluated in rolling VAR(2) / Minnesota-BVAR(2) forecasting exercises.

## Status

Work is consolidated on branch `main`.

- **Classification (EXP-018, EXP-019, EXP-033, EXP-034, EXP-042 Check A):** All
  96,456 notices in the frozen `2026-10-29` `warn-live` snapshot are classified
  with Jev 1.13 (`$5.73` cumulative spend of `$10` budget). On matched K&L
  hand-coded notices, hard accuracy is 69.4% (NAICS), 72.1% (CES), 78.6%
  (4-group private), 83.9% (tradable/nontradable), and **87.6% notice / 89.4%
  worker** (Goods/Services private CES, `n = 1,141`).
- **Direct aggregate & component VARs (EXP-036, EXP-037):** Origin-rebuilt
  aggregate `AggHat` cuts 2009–17 unemployment RMSPE by 11–21% vs. macro-only
  VAR, while adding `TradHat` or `CloseHat` directly to the aggregate VAR adds
  no more than 999 random splits of the same notices ($p = 0.16\text{–}0.61$).
- **Bottom-up sector payrolls & confirmatory checks (EXP-040, EXP-041, EXP-042 — PASS):**
  Forecasting Goods and Services monthly job changes (`d_emp_j`, thousands)
  separately with own-sector WARN-hats (`two_way_Own`) and aggregating bottom-up
  cuts 2009–17 payroll RMSPE by 8.0–9.2% vs. `direct_Agg`, beats Minnesota BVAR,
  `AR+ICSA`, and `Trailing12m`, and passes all four EXP-042 confirmatory checks:
  clean 999-draw OSCAR employer-block placebos (`0` failures; 2009–17 OLS
  $p = 0.004 / 0.035$, BVAR $p = 0.002 / 0.016$; 2011–17 BVAR $p = 0.001$ at
  $h = 3$; 2022+ neutral), uniform $T-2$ WARN publication lag (`0.894`,
  $p = 0.048$ at $h = 3$), and origin-dated ALFRED real-time CES vintages
  (`0.922`, $p = 0.030$ / `0.902`, $p = 0.0024$ in 2009–17; `0.867` / `0.848` in
  2011–17; holds on 3rd-print ALFRED realizations).

Project rules and methodological limits are in `AGENTS.md`; the full research
record is in `notes/`.

## Layout

| Path | Contents |
|---|---|
| `code/` | All code; `code/README.md` lists every file. `lib/` shared libraries, `build/` source retrieval, manifests & LLM classification, `explore/` coverage/hat/composition diagnostics, `run/` adopted analysis & OSCAR Slurm templates, `tests/` checks |
| `data/raw/` | Frozen source copies: `warn_live/` (current `2026-10-29-7f7df8c`), `ces/`, `fred/` (`2026-10-07-exp027`, `2026-12-01-sector-ces`, `2026-12-02-alfred-sector-ces`), `kl_factor/` and `kl_replication/`, `openrouter/` |
| `data/derived/` | `classification/` (`exp016_benchmark`, `exp034_combined/predictions.csv`), `forecast_sources/exp036/` (hashed manifests and coverage limits), `ces/` |
| `output/` | `figures/`, `tables/` and `reports/` for active results (EXP-018, EXP-021, EXP-033–043); see `output/README.md` |
| `paper/` | `final-paper.tex`, `final-paper.pdf`, `presentation.tex`, `presentation.pdf`, `references.bib` (EXP-043 bottom-up Goods/Services revision); figures come from `output/figures/` via `\graphicspath` |
| `literature/` | Reference papers (git-ignored) |
| `notes/` | Research record (Markdown only) |

`data/` and `literature/` are git-ignored except `data/source_manifest.csv`,
which lists each raw file with origin, date and SHA-256; see
`notes/data_inventory.md`.

## Environment

- Python 3.13 in `.venv/` (the system/anaconda Python has a broken scipy):
  `python3.13 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt`.
- `.env` at the repository root (never commit it) holds API keys:
  `FRED_API_KEY` (FRED/ALFRED snapshots), `OPENROUTER_API_KEY` (paid LLM
  classification), and optionally `BLS_API_KEY` (CES download).

## Commands

Run from the repository root. None make paid model calls unless marked.

- **Tests (unit + repo hygiene):**
  `.venv/bin/python -m unittest discover -s code/tests -v`
- **Source pulls (network, no paid calls):**
  - National SA sector CES (FRED): `.venv/bin/python code/build/get_sector_ces.py --snapshot NEW_LABEL`
  - Real-time ALFRED sector CES vintages (FRED/ALFRED): `.venv/bin/python code/build/get_alfred_sector_ces.py --snapshot NEW_LABEL`
  - Pre-2000 macro history (FRED): `.venv/bin/python code/build/get_macro_history.py --snapshot NEW_LABEL`
  - State CES (BLS/FRED): `.venv/bin/python code/build/get_ces_data.py --start-year 2025 --end-year 2026 --states AL NY --include-totals --output data/raw/ces/NEW.csv --raw-dir data/raw/ces/NEW-responses`
  - Historical forecast source manifest: `.venv/bin/python code/build/build_forecast_sources.py --snapshot data/raw/warn_live/2026-10-29-7f7df8c --predictions data/derived/classification/exp034_combined/predictions.csv --ces-early data/raw/ces/2026-10-07-historical-extension.csv --ces-history data/raw/ces/2026-10-07-existing-history.csv --ces-refresh data/raw/ces/2026-10-07-refresh.csv --ces-supplement data/derived/ces/exp026_ragged_refresh.csv --old-limits data/raw/warn_live/2026-10-07-coverage/coverage_limits.json --output data/derived/forecast_sources/NEW`
- **Classification workflow:** See `code/build/classify/README.md`. Preparation and evaluation are offline; only explicit `apply_production.py --execute` or `apply_model.py --execute` makes paid OpenRouter calls.
- **Descriptive coverage, hats & composition (offline):**
  - Coverage map: `.venv/bin/python code/explore/map_warn_coverage.py --snapshot 2026-10-29-7f7df8c --table-output output/tables/coverage/NEW --figure-output output/figures/coverage/NEW`
  - Component WARN-hats: `.venv/bin/python code/explore/plot_hat_components.py --notices data/raw/warn_live/2026-10-29-7f7df8c/warn_notices.csv.gz --predictions data/derived/classification/exp034_combined/predictions.csv --coverage output/tables/coverage/exp033 --kl-factor data/raw/kl_factor/WARNFactors_20251114.csv --start 2006-01 --end 2026-09 --table-output output/tables/signals/NEW --figure-output output/figures/signals/NEW`
  - Composition decomposition (EXP-021): `.venv/bin/python code/explore/analyze_warn_composition.py` (see script docstring for arguments)
- **Aggregate & component WARN-hat forecasting (EXP-036; OSCAR templates in `code/run/oscar/`):**
  - `.venv/bin/python code/run/run_forecasts.py --run_label LABEL --historical --with-hat --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --universe non_warn --component-hats --placebo-draws 999 [--origin-shard i/N | --test_mode | --resume]`
  - `.venv/bin/python code/run/evaluate_forecasts.py --run_label LABEL`
  - `.venv/bin/python code/run/evaluate_component_forecasts.py --run_label LABEL`
- **Bottom-up sector payroll forecasting & placebos (EXP-040/041/042):**
  - `.venv/bin/python code/run/run_sector_forecasts.py --run_label LABEL --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --sector-ces-snapshot 2026-12-01-sector-ces --partitions two_way,four_group --target d_emp --include-direct --no-agg-own --benchmarks --universe non_warn [--warn-lag 1] [--alfred-sector-ces-snapshot 2026-12-02-alfred-sector-ces] [--test_mode | --resume]`
  - `.venv/bin/python code/run/run_sector_placebos.py --run_label LABEL --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --sector-ces-snapshot 2026-12-01-sector-ces --partition two_way --placebo-draws 999 [--origin-shard i/N | --test_mode | --resume]`
- **Paper figures, LaTeX tables & self-checked numbers (saved outputs only):**
  - `.venv/bin/python code/run/make_paper_figures.py --forecast-run exp036_full --scores output/reports/classification/exp018_full_scores.json --hat-series output/tables/signals/exp035_hat_components/series.csv --supplementary output/reports/exp036_supplementary_comparisons.csv --admitted-states output/tables/paper/exp037/admitted_states.csv --gs-scores output/reports/classification/exp042_goods_services_scores.json --bu-bench exp041_stage2a_bench --bu-stage1 exp041_stage1 --bu-twoway-placebo exp042_placebo_twoway_999 --bu-fourgroup-placebo exp042_placebo_fourgroup_999 --bu-warnlag exp042_warnlag1 --bu-alfred exp042_alfred --sector-ces-snapshot 2026-12-01-sector-ces --label exp043`
