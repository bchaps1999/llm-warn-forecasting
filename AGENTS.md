# Research operating instructions

These instructions apply to this project. The research record starts at [notes/README.md](notes/README.md). The user decides the research question; agents implement, check and document the work. Conventions follow the sibling project `warn-compliance`, adapted to a Python forecasting study.

## Question

Do industry-level WARN layoff notices, classified into NAICS sectors by an LLM, improve pseudo-real-time forecasts of the unemployment rate and private payroll growth beyond the aggregate WARN factor of Krolikowski & Lunsford (2024, JAE; "K&L")? This is a forecasting study, not a causal one.

## Project organization

- Top level holds only entry points and configuration: this file, `README.md`, `.gitignore`, `requirements.txt`. Two documented exceptions: `paper/` (LaTeX sources) and `literature/` (Git-ignored reference PDFs). The README describes the current layout, state and runnable commands only, not history; update it in the same commit as any change to files or workflow.
- `code/`: all executable code (see **Code organization**).
- `data/raw/`: source copies (LayoffData WARN exports, CES, K&L factor and replication package, dated FRED snapshots). `data/derived/`: cleaned, classified and aggregated datasets. `data/` is Git-ignored except `data/source_manifest.csv`, which lists every raw file with provenance, retrieval date, SHA-256 and line count.
- `output/`: every project-produced result: `output/tables/`, `output/figures/`, `output/reports/`.
- `notes/`: research record, Markdown only. Working CSVs belong in `data/derived/`.
- `attic/`: only for superseded non-code documents worth keeping at hand; explain why each is kept. Superseded code is deleted and restored from Git.
- No duplicate active copies after a move. Update links, commands, manifests, ignore rules, paper paths and README in the same commit.

## Code organization

- `code/` holds only `README.md` and these folders:
  - `lib/`: shared helpers. `project.py` is the single way to locate the repo root and data/output paths; scripts load it with the bootstrap block in its header. `geography.py`, `sectors.py` hold state and canonical private-CES sector definitions; `fred_io.py` handles FRED/ALFRED retrieval; `dfm_em.py` is the K&L Kalman/EM module (ported), used by `warn_factors.py` and `warn_reconstruction.py`; `sector_payroll.py` and `sector_placebo.py` implement bottom-up sector payroll forecasting and employer-block random-split placebos.
  - `build/`: source retrieval (CES, macro history, national sector CES), forecast source manifests; `build/classify/` holds the LLM classification (paid calls). There is no single build runner; each entry point is run with recorded arguments.
  - `explore/`: coverage maps, descriptive WARN-hat series and composition diagnostics.
  - `run/`: adopted main analysis: `run_forecasts.py`, `evaluate_forecasts.py`, `evaluate_component_forecasts.py`, `run_sector_forecasts.py`, `run_sector_placebos.py`, `make_paper_figures.py`, and `oscar/` Slurm templates.
  - `tests/`: `tests/repo/` for repository hygiene; other test folders mirror the code areas.
  Dependencies point one way: `lib` ← `build` ← `run`/`explore`.
- **Folder index.** Every folder under `code/` has a `README.md` with a one-sentence purpose and a table of every file: name, kind (entry point, library, test, fixture), purpose, called by. Update it in the same commit that adds, removes, renames or repurposes a file.
- **Names.** Entry points are `verb_object`; libraries are nouns. No experiment IDs, stage numbers or version suffixes. Basenames unique across `code/`. Tests are `code/tests/<area>/test_<target>.py`.
- **Headers.** Every code file opens with a docstring stating what it does now, its inputs and outputs, a `Usage:` line for entry points, and any network access (FRED), paid model calls (OpenRouter) or API keys. Keep it current.
- **Entry points and libraries.** Entry points run only under `if __name__ == "__main__":`. Libraries only define functions and constants and never parse arguments. Shared logic goes in a library, not in one script imported by another.
- **Paths.** Only through `code/lib/project.py`; no `../..` arithmetic, no literal `code/...` or `results/...` paths, no `sys.path` hacks beyond the bootstrap block.
- **Size.** Split files over about 800 lines unless the header carries `# hygiene: long-file <reason>`.

## Codebase reflects current work

- Experiments are a record-keeping structure in `notes/`, not a code structure. An experiment is a run of current code with recorded arguments and commit; experiment-specific settings go in arguments or a config file, never a new script.
- **Replace, don't accumulate.** When code is superseded, `git rm` it in the commit that introduces its replacement, with its tests and README commands, and log it in `notes/code_retirement.md`: path, last commit containing it, experiments that used it, restore command (`git show <commit>:<path>`).
- Moves and renames go in their own commit, after any run that needs them is committed, with a byte-identical regression check of rebuilt outputs.
- **Hygiene check.** `code/tests/repo/test_repo_hygiene.py` enforces these rules and must pass before every commit.

## Language choice

- Existing code is Python; keep it working and don't rewrite it for consistency. Use R for new analysis code where suitable R tools exist; Python is preferred when extending the existing forecasting and Kalman/EM code (ported from K&L's Python replication package) or the LLM classification. Record the reason in the code header when choosing Python for new work.
- Use `.venv/bin/python`, built with `python3.13 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt`. The system/anaconda Python has a broken scipy. The original environment was lost on 2026-10-02; pins are a fresh resolution (EXP-004).

## Record every substantive attempt

- Before a new data build, classification change, specification or substantive run, open an entry in `notes/experiments.md` and a note from `notes/templates/experiment.md`: question, design, planned checks, exploratory or confirmatory.
- Afterwards record what actually ran, including failures: exact command, **code commit** (commit first if the tree is dirty), source paths and SHA-256, FRED retrieval date, origins and horizons, sample counts, results including null ones, output paths, checks and outcomes, open problems, next action. Preserve superseded results with a correction note; never silently rewrite history.
- Record empirical choices in `notes/decisions.md` (template `notes/templates/decision.md`) with status `proposed`, `working`, `adopted` or `superseded`. A convenience rule is not a settled design choice.
- Update `notes/data_inventory.md` and `data/source_manifest.csv` when a source changes. Use dated, immutable source snapshots. FRED data are fetched live; each forecast run should save its FRED pull to `data/raw/fred/<date>/` and record it.
- Treat frozen outputs as immutable; write reruns to new paths and record both.
- EXP-001 and EXP-002 are retrospective backfills; label them so until rerun or checked.

## Checks at each stage

Write down the planned verification before running, and the actual result before reporting numbers. Choose checks that test the research claim.

1. **Ingest:** source hash and row count; required columns; valid dates; duplicates and update notices; failed retrievals kept separate from true zeros.
2. **Classification:** accuracy, log loss and unhalved Brier at NAICS, CES and T/NT level on held-out labels, with notice/worker weighting and valid-probability coverage; class balance of predictions vs labels; provenance of any prompt priors (no test-set information in prompts).
3. **Aggregation:** active states by month; numerator and denominator cover the same states and sectors; CES weights' vintage; rebuilt K&L WARN_hat vs the published factor.
4. **Forecasting:** information set strictly before each origin (including seasonal adjustment, DFM, state windows and weights); no lags spanning excluded periods; identical origin sets across compared models; sample sizes per horizon.
5. **Evaluation:** nested-model tests (Clark–West) one-sided, with HAC lags matched to the horizon; separate p-values per outcome; results by subperiod (2008–17, 2022+); note how many specifications were searched; independent recomputation of reported numbers from saved errors.
6. **Paper:** every number in the abstract, text, tables and appendix matches a saved output or log; the paper's configuration matches the code.

Automated checks live in `code/tests/` (`.venv/bin/python -m unittest discover -s code/tests -v`); execution evidence goes in `notes/validation.md`. Don't call a result verified if a required check failed or never ran.

## Machine resources

The project runs on the user's laptop (16 GB RAM). `run_forecasts.py` fits masked AR1 factors at each origin (up to5,000iterations per fit), sequentially with durable checkpoints.
- Run at most one heavy job at a time, and don't give parallel subagents overlapping heavy runs.
- Check `memory_pressure` before a full forecast run; pause and tell the user if free memory is below about 25%.
- Run long jobs in the background with output to a log file under `output/reports/logs/` so a session exit loses no state; use `--subsample` or `--test_mode` for quick checks.

## Subagents and review

- This section is standing authorization to delegate when a subagent improves accuracy or saves work, using the global roles (`scout`, `utility`, `implementer`, `architect`, `reviewer`). Give each subagent the experiment ID, input paths, applicable constraints, deliverable and files it owns.
- Route by specification: `utility` for tests, READMEs, headers, hygiene and pre-specified runs; `implementer` for coding that needs judgment; `architect` for consequential design (estimand, sample, evaluation); `reviewer` for final checks of high-value results. Keep briefs bounded, with a checkpoint report per step.
- Subagents make no paid model calls and no moves unless the brief names them. The primary agent owns the notes and Git: subagents report what ran (command, commit, paths, hashes, counts, check results) and leave changes staged by named path.
- For a result about to be reported, arrange an independent review that recomputes at least one key number from saved rows and checks provenance, not just prose.

## Git milestones and identity

- Commit locally after a coherent milestone, not every command. Stage named paths, inspect the staged diff, run the hygiene test and relevant checks.
- `audit-fixes` was reconsolidated into `main` on 2026-12-14; the current branch is `main` (use feature branches off `main` for new substantive workstreams).
- Author and committer are `bchaps1999` with the user's configured email. Before every commit check effective `user.name`, `user.email` and any `GIT_AUTHOR_*`/`GIT_COMMITTER_*` overrides; stop rather than commit under another identity. Do not add agent co-author or tool-attribution trailers (such as `Co-Authored-By`). Verify author and committer on the resulting commit.
- Don't force-push or publish a remote without the user's authorization. Don't commit raw data, `.env` or large caches.

## Data sharing and external services

- Secrets live in `.env` (`FRED_API_KEY`, `OPENROUTER_API_KEY`, `GOOGLE_API_KEY`); never print or commit it.
- LLM classification sends WARN notice fields (company, location, industry text, workers) to OpenRouter. Paid calls need the user's approval with a budget; reference labels are never sent to a model scored against them.

## Keeping these instructions current

- These instructions and the README describe how the project works now. When a change makes a statement here out of date, update this file in the same commit.
- When the user gives standing guidance, record it here with its date and tell the user it was recorded.
- At each milestone commit, reread the README entry points and this file against the staged diff and fix any drift.

## Classification rebuild (user, 2026-10-06; DEC-009)

Classify affected establishment activity, not the parent enterprise by default. No empirical industry-share priors or manufacturing defaults. Model selection is a bounded comparison on identical evidence packets, not sequential prompt/batch/temperature/top-p tuning. K&L is an exposed continuity benchmark; source-supported warn-live establishment labels are a separate diagnostic. Keep reference labels outside model inputs; initially omit all industry fields and free text. Group evaluation splits by employer/family. Preserve unknown mass and raw model probabilities without calling them calibrated. Classification execution is a separate explicit-budget workflow; the build runner makes no model calls. Never overwrite historical enhanced data during the rebuild.

## Project model-call budget (user, 2026-10-06)

The user initially approved $5 total and raised the cumulative ceiling to $10 on 2026-10-07, not $10 per run. Record allocations, durable reservations and reported costs in `notes/budget.md`; include retries, failures and unknown usage. Do not reset the budget for a new experiment or backend. Subagents make no paid calls. Further calls within the remaining budget need no repeated approval; increasing the total requires the user.

## Probability classification (user, 2026-10-07)

New classifications require a 20-sector probability vector and hard argmax without abstention. Weak evidence remains probabilistic uncertainty; supporting evidence may be absent. Preserve model responses, raw probabilities and any explicit numerical transform. No empirical industry priors or 2019-share calibration. Transport/schema failures stay failures, with unallocated worker mass visible. Proper scores use valid predictions with explicit denominators; exact zero log loss is infinite, with a separately named clipped companion. Fitted calibration needs a separate employer-group calibration set and design; fixed-bin diagnostics alone do not establish calibration. Historical replay stays explicit.

Current probability backend (user, 2026-10-07): keep Jev only for now. No automatic chat/model sweep; generic chat code is retained for explicitly specified future comparisons.

K&L benchmark interpretation (user, 2026-10-07): treat K&L industry labels as ground truth for benchmark accuracy and proper scores. Verify row correspondence where needed; independent establishment-label adjudication is not a prerequisite for iterating this benchmark. Keep exposed-sample limitations explicit.

Realistic validation inputs (user, 2026-10-07; EXP-016): match original K&L labeled notices to warn-live where corroborated, then use available notice context in the classifier. K&L codes remain scoring references, never matching inputs or model evidence. Source-provided activity text needs field provenance; derived industry/code/enterprise enrichments remain excluded. Preserve unmatched/ambiguous notices and paired sparse inputs for evaluation.

### Matched classification benchmark (user, 2026-10-07)

Retain all valid K&L-labeled warn-live matches as a public-reference validation benchmark. Prior employer exposure is a reporting flag rather than a blanket exclusion; dev/test partitions need not restrict an unfitted benchmark trial. Use employer groups when sampling to avoid duplicate employers dominating. Preserve the earlier new-test policy for reproducing its initial diagnostic. Exposure flags and labels never enter classifier evidence.

Budget reconciliation (user-approved, 2026-10-07): completed attempts with confirmed usage costs finalize at those costs; keep full conservative allowance for unknown billing and reserve caps before in-flight sends. Preserve historical allocation records; cumulative finalized costs plus unknown and active reservations must remain within the current cumulative authorization ($10 as of 2026-10-07).

Full rebuild (user, 2026-10-07): classify the complete frozen warn-live notice set after reviewing production infrastructure, reassess state inclusion using K&L choices and warn-live source coverage, adapt factor construction as needed, and produce aggregate/sector signal plots. Continue autonomously through these phases; pause only for consequential unresolved design concerns. No new forecast-performance claim is required from these descriptive plots.

Forecast rebuild (user,2026-10-07; EXP-025): compare rebuilt aggregate/sector information with macro baseline and archived K&L vintages where available. Never substitute full-sample plotted factors into forecast inputs. Historical forecasting (EXP-027) reconstructs admission, archive spans, annual activity and matched CES support from source rows through T-1; uses137-calendar-month VAR inputs and exact continuous-time separation. Current source vintages and retrospective coverage assertions still prevent authentic release replay; describe these limits. Balanced-panel sensitivities retain fixed retrospective selection. Default intensity is unlogged employment-normalized rate with calendar effects; explicit log1p sensitivity only. Group composition uses3coordinates, education/health reference.

## Historical extension guidance (user, 2026-10-07)

Prioritize warn-live when extending our own historical series. Exact K&L reconstruction is not required: use K&L as a reference for historical span and comparison, without merging its notice counts or legacy sources automatically. A ragged state panel is acceptable with explicit coverage gaps and matched denominators. Keep descriptive full-sample extensions separate from origin-specific forecasting inputs.

Count-scale hat trial (user,2026-10-07; EXP-028): test a K&L-like backtransformed common component from logged positive state worker counts on the same origin support. Compare factor and hat levels/changes, with fixed informative states within each origin. It is a common-component index, not expected layoffs; no Jensen correction or seasonality restoration. Retain the rate-factor default until an explicit adoption decision; aggregate-versus-count and alternative count predictor comparisons are nonnested.

Hat-sector trial (user, 2026-10-07; EXP-029): test existing T/NT and four-group composition beyond count-hat changes (primary), retaining hat levels as a prespecified sensitivity. Preserve prior controls and origin-specific sector fits; nested comparisons use matching hat benchmarks. No default adoption or period-specific winner selection.
