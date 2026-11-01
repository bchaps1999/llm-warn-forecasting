# WARN sectoral layoff notices and unemployment forecasts

## Question

Do industry-level WARN layoff notices, classified into NAICS sectors by an LLM,
improve pseudo-real-time forecasts of the unemployment rate and private payroll
growth beyond the aggregate WARN factor of Krolikowski & Lunsford (2024, JAE;
"K&L")? Notices come from frozen warn-live snapshots and are classified with a
20-sector probability model; K&L-style count-scale WARN-hats (aggregate and
tradable/nontradable) are rebuilt at each forecast origin and added to a
rolling VAR forecasting exercise.

## Status

Work is on branch `audit-fixes`. EXP-036 (2026-10-29 snapshot, 999 placebo
draws on OSCAR) found that our aggregate WARN-hat improves historical
unemployment forecasts, while tradable and closure WARN-hats add no more than
random splits of the same notices. EXP-037 revises the paper around the
tradable WARN-hat (DEC-031) and retires the legacy LayoffData/Gemini code.
Project rules and open methodological risks are in `AGENTS.md`; the research
record is in `notes/`.

## Layout

| Path | Contents |
|---|---|
| `code/` | All code; `code/README.md` lists every file. `lib/` shared libraries, `build/` data build and LLM classification, `explore/` diagnostics, `run/` adopted analysis, `tests/` checks |
| `data/raw/` | Source copies: `warn_live/` (dated warn-live snapshots; current 2026-10-29), `ces/` and `fred/` (dated CES and FRED snapshots), `kl_factor/` and `kl_replication/` (K&L factor, archived real-time series and replication package), `openrouter/` (model metadata), and the legacy LayoffData extracts `warn_raw*.csv` used only by EXP-001/002 |
| `data/derived/` | `classification/` (packets and complete prediction tables), `forecast_sources/` (hashed source manifests and coverage limits), `ces/`; `clean/`, `aggregate/` and `explore/` hold frozen outputs of the retired LayoffData pipeline |
| `output/` | `figures/` and `tables/` by topic (`forecasts`, `signals`, `coverage`, `classification`, `paper`, …), `reports/`; see `output/README.md` |
| `paper/` | `final-paper.tex` (revised in EXP-037), `presentation.tex` (original version), `references.bib`, `llm_warn_forecasting.pdf` (original version); figures come from `output/figures/` via `\graphicspath` |
| `literature/` | Reference papers (git-ignored) |
| `notes/` | Research record (Markdown only) |

Deviations from the shared research template: `paper/` and `literature/` sit at
the top level. `data/` and `literature/` are git-ignored except `data/source_manifest.csv`,
which lists each raw file with origin, date and SHA-256; see `notes/data_inventory.md`.

## Environment

- Python 3.13 in `.venv/` (the system/anaconda Python has a broken scipy):
  `python3.13 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt`.
- `.env` at the repository root (never commit it) holds the API keys:
  `FRED_API_KEY` (forecasting exercise, macro data from FRED),
  `OPENROUTER_API_KEY` (LLM classification; paid calls), and optionally
  `BLS_API_KEY` (CES download).
- FRED returns the current data vintage, so forecast reruns can differ from the
  stored outputs.

## Commands

Run from the repository root.

- CES employment download (BLS API): `.venv/bin/python code/build/get_ces_data.py --start-year 2025 --end-year 2026 --states AL NY --include-totals --output data/raw/ces/NEW.csv --raw-dir data/raw/ces/NEW-responses`
- Rebuilt forecasting comparisons (offline frozen FRED snapshot; sequential origin fits; writes `output/tables/forecasts/<run_label>/`):
  `.venv/bin/python code/run/run_forecasts.py --run_label NAME [--test_mode | --subsample] [--resume]`
  Models compare the macro baseline, rebuilt aggregate, aggregate plus T/NT or four-group composition, and both archived K&L series. K&L comparisons end with the archive; reconstructed inputs and fixed state selection imply conditional pseudo-real-time evaluation.
- Forecast evaluation (Clark–West/DM tables): `.venv/bin/python code/run/evaluate_forecasts.py --run_label <label>`
- Paper figures, LaTeX tables and self-checked cited numbers from saved outputs only (writes NEW `output/figures/paper/<label>/` and `output/tables/paper/<label>/`):
  `.venv/bin/python code/run/make_paper_figures.py --forecast-run exp036_full --scores output/reports/classification/exp018_full_scores.json --hat-series output/tables/signals/exp035_hat_components/series.csv --supplementary output/reports/exp036_supplementary_comparisons.csv --label exp037`
- Historical WARN reconstruction audit (offline, no paid calls): `.venv/bin/python code/explore/audit_warn_history.py --output output/tables/history/NEW --figure-output output/figures/history/NEW`
- Tests: `.venv/bin/python -m unittest discover -s code/tests -v`

Classification preparation and evaluation are offline. Only explicit execution of
`apply_model.py` or `apply_production.py` makes paid OpenRouter calls; dry runs and fixture replays do not.
See `code/build/classify/README.md` for the prepare/classify/evaluate workflow.
The original K&L predictions remain an exposed historical benchmark; the new
pipeline has exploratory protocol pilots recorded in EXP-010/011. EXP-012 builds a separate offline candidate matching audit; fresh establishment-level validation remains pending.

## Offline notice matching audit

`code/build/classify/build_match_candidates.py` builds a separate immutable K&L/LayoffData candidate bundle with configurable full-day date bounds. See `code/build/classify/README.md` for its command. Candidate row IDs identify source snapshot rows; date roles, notice identity and reference units still require verification before classification evaluation. This command makes no model calls.

## Probability classification

Current probability work uses Jev only (user, 2026-10-07). New classifier runs require 20-sector probabilities without abstention. Evaluation includes log loss, Brier, worker weighting and coverage. `aggregate_classification.py` writes separate hard/expected monthly sector totals with unallocated-worker accounting; select the date role explicitly. See `code/build/classify/README.md`. Old classifications and forecasting inputs remain preserved.

Jev operational labels derive from valid probability vectors; provider choices remain diagnostics. Scoring also reports log-loss bounds under an explicit hundredth-rounding assumption, alongside unchanged exact scores (EXP-014).

Optional Jev `--prompt-profile definitions` and offline fixed-mixture sensitivity are exploratory tools recorded in EXP-015. K&L labels are benchmark ground truth; default requests and production probabilities remain unchanged pending adoption.

Realistic K&L/warn-live validation uses the corroborated `--warn-live --full-history` matching route and paired rich/sparse preparation. Original source evidence is version aligned and derived labels are masked; see `code/build/classify/README.md`.

EXP-016 provides realistic source-evidence validation matched to K&L labels. The full labeled benchmark retains all valid matches and flags prior employer exposure; `--sampling-policy all-labelled` draws an employer-grouped pilot across partitions. See `notes/experiments/EXP-016-realistic-notice-validation.md`.

EXP-017 runs the broader 100-employer rich-input benchmark; results and exposure-stratified checks are recorded in `notes/experiments/EXP-017-broader-rich-benchmark.md`.

Full matched benchmark: `data/derived/classification/exp016_benchmark/labelled` contains 1,152 labeled notices and 831 employer groups. EXP-018 freezes the classifier and evaluates all rows as a public K&L benchmark, with employer-group bootstrap stability intervals and state/evidence/prior-exposure breakdowns. These are benchmark results, not untouched holdout accuracy. See `notes/experiments/EXP-018-full-rich-benchmark.md`.

## Full warn-live classification and descriptive signals

All 88,305 frozen notices are classified with Jev. Cumulative project accounting is USD5.162 of USD10, including retained unknown-cost reservations and 19 reviewed manual recoveries. Complete predictions and recovery lineage are local immutable artifacts; original failed attempts remain intact. Independent final receipt, probability, lineage and cost checks passed.

The complete frozen warn-live source is prepared with the same rich evidence construction used for the K&L benchmark. `apply_production.py` classifies every unique notice with unchanged Jev probabilities, an exclusive project-wide budget registration and a durable SQLite journal. Start with100newrequests and increase the pacing limit on the same run after review. Paid execution is authorized up to a cumulative USD10; accounting includes prior attempts and unknown-usage reservations. See `code/build/classify/README.md` for the frozen settings and exact prior-response reuse rules.

`build_warn_signals.py` constructs matched employment-normalized all-WARN and included-sector aggregate, ten CES sector, T/NT intensity and residual composition signals. It compares a 28-state 2015+ working archive panel with a 12-state 2006+ sensitivity panel. States require annual reference-date activity and at least one dated finite nonnegative worker count; Oklahoma has none and is excluded. Source coverage is not certified; conservative gap, amendment, geographic-scope, worker and denominator masks are explicit and plotted. All 30 fits converged and independent accounting/numerical checks passed; plots end in August 2026. See `output/reports/signals/exp020_results.md`. These full-sample smoothed descriptive factors do not feed a new forecast evaluation automatically. Historical factor/forecast entry points remain for the prior inputs.

```sh
.venv/bin/python code/build/build_warn_signals.py --notices data/raw/warn_live/2026-10-06-bc03ef628e50.csv.gz --predictions data/derived/classification/exp019_credit_recovery/predictions.csv --ces-history data/raw/ces/2026-10-07-existing-history.csv --ces-refresh data/raw/ces/2026-10-07-refresh.csv --coverage-limits data/raw/warn_live/2026-10-07-coverage/coverage_limits.json --kl-factor data/raw/kl_factor/WARNFactors_20251114.csv --modern-start-year 2015 --long-start-year 2006 --selection-end-year 2025 --last-month 2026-09 --output output/tables/signals/NEW_RUN --figure-output output/figures/signals/NEW_RUN
```

The new directory contains source hashes, state decisions, an exclusion waterfall, rates, factors/loadings, CES vintage diagnostics and a separately specified figure directory with PNG/PDF signal and coverage plots.

To redraw the saved aggregate/sector plots with both modern and historical composition factors, use `build_warn_signals.py --saved-signals output/tables/signals/exp020_worker_complete --figure-output output/figures/signals/NEW_PLOTS`. This verifies the saved factor hash and makes no new estimates or model calls.

`code/explore/analyze_warn_composition.py` diagnoses actual tradable WARN shares against sector employment structure, fixed geographic weights and notice/classifier/date sensitivities from verified saved inputs. It writes new descriptive diagnostics and makes no model calls. EXP-021 records the exploratory design and results.

Tradable-share diagnostics and interpretation: [EXP-021 report](output/reports/composition/exp021_results.md); checked annual plots and accounting tables are under `output/figures/composition/exp021_checked/` and `output/tables/composition/exp021_checked/`.

Industry vacancy comparisons: [EXP-022 report](output/reports/vacancies/exp022_results.md). `code/explore/plot_sector_vacancies.py` compares selected-state WARN rates with explicitly national JOLTS; checked plots under `output/figures/vacancies/exp022_checked/`.

Four-group historical comparisons: run `code/explore/plot_sector_vacancies.py` with `--four-groups`, the frozen signals and FRED snapshot. Checked [plots and method](output/reports/vacancies/exp024_results.md) are under `output/figures/vacancies/exp024_checked/`; vacancies remain national.

Historical warn-live extension: the descriptive builder accepts `--panels ragged --ragged-start 1996-07 --ces-early data/raw/ces/2026-10-07-historical-extension.csv` alongside the frozen notice/probability, CES history/refresh and coverage arguments. It writes to new table/figure directories; no paid calls. Ragged admission requires24 source-activity months; pre-entry, absent-year and flagged coverage cells are missing. Early CES missing sectors also mask the entire sector comparison. Full-sample factors and changing state support are descriptive, not real-time forecast inputs.

The CES downloader also supports `--provider fred --private-only --include-totals` with an explicit `--max-api-requests` bound (two requests per series). It verifies monthly NSA CES metadata and saves immutable FRED mirror responses using `FRED_API_KEY`. Historical verification: `.venv/bin/python code/explore/verify_warn_history.py --signals output/tables/signals/NEW --balanced-signals output/tables/signals/exp020_worker_complete --output output/reports/NEW_verification.json`.

Verified historical extension: `output/tables/signals/exp026_historical_final/` and `output/figures/signals/exp026_historical_final/` cover1996July–2026August using40warn-live archives as available. Results, input hashes and exact commands: `output/reports/exp026_results.md`. The full-sample extension is descriptive; historical forecasts rebuild its source support separately at every origin. Early coverage remains thin.

Historical forecast rerun: `.venv/bin/python code/run/run_forecasts.py --run_label LABEL --historical --signals output/tables/signals/exp026_historical_final --fred_snapshot 2026-10-07-exp027`. It rebuilds source support at every origin and uses137 calendar months of VAR inputs, with exact continuous-time separation and archived K&L benchmarks. See [EXP-027](notes/experiments/EXP-027-historical-forecast-rerun.md).

Completed historical forecasting comparisons: [results and limitations](output/reports/exp027_results.md); [recent composition plot](output/figures/forecasts/exp027_full/composition_2022+.png); [historical K&L comparison](output/figures/forecasts/exp027_full/ragged_2008-2017.png).159matched origins,810converged factors and897independently checked comparisons;215tests pass. Recent four-group payroll gains are exploratory; historical/unemployment composition gains are limited. All VAR roots are below1.

WARN-hat sensitivity: add `--with-hat` to the historical forecast command. It fits logged positive state worker counts and sums backtransformed common components using fixed within-origin state membership. Factor and hat levels/changes are compared separately. See [EXP-028](notes/experiments/EXP-028-warn-hat-reconstruction.md).

Count-scale reconstruction trial completed: [EXP-028 results](output/reports/exp028_results.md) and [historical hat comparison](output/figures/forecasts/exp028_full/count_hat_2008-2017.png). The nonlinear hat in changes improves historical unemployment forecasts substantially; recent results are mixed.972fits/2301comparisons verified,220tests pass; all original forecasts unchanged. The rate-factor default is retained.

Sector augmentation of count-hat benchmarks: add `--hat-sectors --with-hat` to the historical forecasting command. EXP-029 compares T/NT and four-group composition against matching hat changes (primary) and levels (sensitivity), keeping prior controls.

Historical aggregate complementarity: add `--kl-combination --historical --with-hat` to compare exact archived K&L and own count-hat separately, together, and with four-group composition over2009–2017 (EXP-032).

## Refreshed register and component hats (2026-10-29)

EXP-033 freezes the 2026-10-29 warn-live export (96,456 notices) in `data/raw/warn_live/2026-10-29-7f7df8c/`; EXP-034 classifies its 10,544 new or evidence-changed notices and combines them with EXP-019 into `data/derived/classification/exp034_combined/predictions.csv` (DEC-028); EXP-035 charts headline, tradable/nontradable and closure/mass-layoff series as separate descriptive WARN-hats (DEC-029; not forecast inputs). Commands, run from the repository root (none make paid calls except the marked one):

- Coverage map: `.venv/bin/python code/explore/map_warn_coverage.py --snapshot 2026-10-29-7f7df8c --table-output output/tables/coverage/NEW --figure-output output/figures/coverage/NEW`
- Select notices to classify after a refresh: `.venv/bin/python code/build/classify/select_refresh_notices.py --old-bundle OLD --new-bundle NEW --notices EXPORT.csv.gz --output NEW_DIR`
- Close a finished paid campaign before registering the next: `.venv/bin/python code/build/classify/close_production_campaign.py --identity ID --cumulative-usd TOTAL --evidence PATH`
- Classify (PAID OpenRouter calls with `--execute`): see `code/build/classify/README.md` and the EXP-034 note for the exact command.
- Combine predictions: `.venv/bin/python code/build/classify/combine_predictions.py --base PRED.csv --refresh PRED.csv --selection DIR --bundle BUNDLE --output NEW_DIR`
- Component hats and chart: `.venv/bin/python code/explore/plot_hat_components.py --notices data/raw/warn_live/2026-10-29-7f7df8c/warn_notices.csv.gz --predictions data/derived/classification/exp034_combined/predictions.csv --coverage output/tables/coverage/exp033 --kl-factor data/raw/kl_factor/WARNFactors_20251114.csv --start 2006-01 --end 2026-09 --table-output output/tables/signals/NEW --figure-output output/figures/signals/NEW`
- Component-hat forecast evaluation (EXP-036; run on OSCAR, see `code/run/oscar/README.md`): `.venv/bin/python code/build/build_forecast_sources.py ...` (source manifest), then `run_forecasts.py --historical --with-hat --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --universe non_warn --component-hats --placebo-draws 999 [--origin-shard i/N]`, and `.venv/bin/python code/run/evaluate_component_forecasts.py --run_label <label>`. Result: no tradable or closure gain beyond random splits (EXP-036).
