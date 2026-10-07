# WARN sectoral layoff notices and unemployment forecasts

## Question

Do industry-level WARN layoff notices, classified into NAICS sectors by an LLM,
improve pseudo-real-time forecasts of the unemployment rate and private payroll
growth beyond the aggregate WARN factor of Krolikowski & Lunsford (2024, JAE;
"K&L")? WARN notices are classified with an LLM, aggregated to CES-weighted
sector series, seasonally adjusted with the K&L state-space model, and added to
K&L's DFM + VAR forecasting exercise.

## Status

Audit fixes are in progress on branch `audit-fixes`. EXP-005 has test and
subsample outputs and a completed full forecast run; paper claims remain
provisional. Project rules and
open methodological risks are in `AGENTS.md`; the research record is in `notes/`.

## Layout

| Path | Contents |
|---|---|
| `code/` | All code; `code/README.md` lists every file. `lib/` shared libraries, `build/` data build and LLM classification, `explore/` diagnostics, `run/` adopted analysis, `tests/` checks |
| `data/raw/` | Source copies: `warn_raw.csv`, `warn_raw_2025.csv` (LayoffData.com extracts), `ces_monthly_interpolated.csv` (not read by current code), `kl_factor/` (K&L published factor and input data, 2025-11-14), `kl_replication/` (K&L replication package) |
| `data/derived/` | `clean/` (cleaned notices with LLM NAICS predictions, CES employment), `aggregate/` (state, sector and SA series), `explore/` (frozen outputs of retired exploratory scripts) |
| `output/` | `figures/{explore,paper,dfm,archive}`, `tables/{forecasts,classification,explore,dfm}`, `reports/`; see `output/README.md` |
| `paper/` | `final-paper.tex`, `presentation.tex`, `references.bib`, `draft.tex`, `template.tex`; figures come from `output/figures/` via `\graphicspath` |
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

- Data build (no network, no paid calls; about 10 minutes, mostly seasonal adjustment):
  `.venv/bin/python code/build/run_build.py`
  (classification is run separately with explicit packets, model and budget)
- CES employment download (BLS API): `.venv/bin/python code/build/get_ces_data.py --start-year 2025 --end-year 2026 --states AL NY --include-totals --output data/raw/ces/NEW.csv --raw-dir data/raw/ces/NEW-responses`
- National aggregate series and plot: `.venv/bin/python code/build/build_national_aggregate.py`
- Forecasting exercise (FRED, or `--fred_snapshot DATE`; hours in full mode; writes `output/tables/forecasts/<run_label>/`):
  `.venv/bin/python code/run/run_forecasts.py [--test_mode | --subsample] [--n_jobs N] [--run_label NAME]`
- Forecast evaluation (Clark–West/DM tables): `.venv/bin/python code/run/evaluate_forecasts.py --run_label <label>`
- Paper figures and tables (writes `output/figures/paper/`):
  `.venv/bin/python code/run/make_paper_figures.py --run_label <label>`
- K&L factor program on the state panel:
  `.venv/bin/python code/run/estimate_warn_factor.py --input data/derived/aggregate/warn_state_month.csv --output-dir output/tables/dfm`
- Tests: `.venv/bin/python -m unittest discover -s code/tests -v`

Classification preparation and evaluation are offline. Only explicit execution of
`apply_model.py` makes paid OpenRouter calls; dry runs and fixture replays do not.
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
