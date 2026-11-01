# output/

Generated figures, tables and reports (tracked in Git). Forecast folders are
immutable run artifacts; older paper outputs remain provisional.

| Path | Contents | Written by |
|---|---|---|
| `figures/paper/` | Frozen legacy paper figures and tables at the folder top level (retired code; see `notes/code_retirement.md`) | retired `code/run/make_paper_figures.py` version |
| `figures/paper/<label>/` | Paper figures (PDF and PNG) for one paper revision: classification accuracy, descriptive hat series, forecast ratios vs the macro-only VAR and vs our WARN-hat, admitted states | `code/run/make_paper_figures.py` |
| `tables/paper/<label>/` | Paper tables as CSV and booktabs `.tex` fragments, `admitted_states.csv`, `sample_counts.csv`, `persistence_check.csv` and `paper_numbers.json` (every cited number with source, selector and rounding; self-checked) | `code/run/make_paper_figures.py` |
| `figures/explore/` | Frozen exploratory and Gemini-era classification figures (retired scripts) | retired scripts (see `notes/code_retirement.md`) |
| `figures/dfm/` | Frozen K&L-style state and goods factor figures | retired scripts (see `notes/code_retirement.md`) |
| `figures/archive/` | Frozen figures and tables from superseded analyses | retired scripts (see notes) |
| `tables/forecasts/<run_label>/` | One folder per forecast run: forecast errors, RMSPE metrics, Table 4 replication, run diagnostics, `evaluation.csv`. `2025-12-12_full/` is EXP-002 (its `*_dfm_sectors.csv` came from a retired script) | `code/run/run_forecasts.py`, `code/run/evaluate_forecasts.py` |
| `tables/classification/` | Historical predictions/metrics and new dry-run summaries (request packets stay local) | `code/build/classify/*.py` |
| `tables/explore/` | CSV outputs of exploratory scripts | `code/explore/*.py` (some from retired scripts) |
| `tables/dfm/` | Frozen `warn_dfm_results.csv` from the K&L factor program | retired `run/estimate_warn_factor.py` |
| `reports/` | Classification audits and historical scoring | `code/build/classify/evaluate_classification.py`; recorded offline checks |

EXP-009 offline audit and historical scoring reports are in `reports/classification/`; EXP-010 adds the exploratory live pilot.

EXP-010 live pilot metrics and the reviewed $5 budget ledger summary are in `reports/classification/exp010_*.json`; keyed predictions are retained in `tables/classification/exp010_*/`. Receipts and checkpoints stay local/untracked.

EXP-011 minimal chat protocol results are in `reports/classification/exp011_*.json`. Use `exp011_chat_reviewed.json` and `exp011_summary_reviewed.json` for current file hashes; `exp011_provenance.json` documents the ordering-only CSV correction without replacing the initial reports.

EXP-012 candidate matching summaries are in `reports/classification/exp012_*.json`; full source rows, edges and separate references remain in ignored immutable `data/derived/classification/exp012_match_candidates*/` bundles. These are correspondence diagnostics, not verified classifier validation labels.

EXP-013 mandatory-probability Jev scores, coverage and budget ledger are in `reports/classification/exp013_*.json`. The chat preflight failed and stopped; the synthetic expected/hard totals under `tables/classification/exp013_synthetic_aggregate/` verify arithmetic only. Current scope is Jev; no calibrated-probability or fresh establishment-validation claim.

EXP-014 offline replay and probability/reference audit are in `reports/classification/exp014_*.json`. Use `exp014_jev_scores_numeric.json` for current rounding diagnostics; the first replay is preserved. No additional paid calls.

EXP-015 paired Jev definitions and fixed-mixture sensitivity are in `reports/classification/exp015_*.json`; candidate predictions in `tables/classification/exp015_jev_definitions/`. Definitions did not improve the benchmark; default remains label-only, and mixtures are diagnostic only.

## Complete warn-live rebuild

`reports/classification/exp019_credit_halt_reviewed.json` is the immutable audited funding checkpoint; `exp019_account_preflight.json` records a free provider balance query. The full-source production journal, responses, receipts and rolling prediction/summary exports remain local.

After classification completes, `build_warn_signals.py` writes analysis tables to a NEW `tables/signals/` directory and PNG/PDF plots to a separately specified NEW `figures/signals/` directory. Outputs include TotalWARN and included-sector aggregate, ten sector/TNT intensity and residual composition factors, state decisions, exclusion waterfalls, matched rates, coverage and published-factor diagnostics. The current verified build is `tables/signals/exp020_worker_complete/` with matching PNG/PDFs in `figures/signals/exp020_worker_complete/`: 28 modern states, 12 long-history states and 30 converged fits through August 2026. `reports/signals/exp020_results.md` explains results and limits. The first `exp020_warn_live` attempt retains two documented composition failures and is superseded. Large monthly rate panels stay local with saved hashes/rebuild commands; compact model tables, diagnostics and figures are versioned.

`figures/signals/exp020_historical_composition/` redraws the verified saved factors with modern and long-history composition lines, including a standalone `composition_signals.png`/`.pdf`. `plot_provenance.json` verifies unchanged factor data and records that nothing was re-estimated.

Composition diagnostics: `tables/composition/exp021_checked/` and `figures/composition/exp021_checked/` are the completed EXP-021 checks; `exp021_decline` preserves the first run. `reports/composition/exp021_results.md` interprets the accounting and timing; `exp021_verification.json` records separate arithmetic and hash checks.

Vacancy comparisons: `figures/vacancies/exp022_checked/`, `tables/vacancies/exp022_checked/` and `reports/vacancies/exp022_results.md`. National JOLTS geography explicitly differs from WARN state panels. `exp022_national` preserves the superseded narrower financial mapping.

Four-group historical plots: `figures/vacancies/exp024_checked/` and `tables/vacancies/exp024_checked/`; methods/verification under `reports/vacancies/exp024_*`. Initial exp024_four_groups retained; checked redraw has identical CSVs and readable rate labels.

Rebuilt forecasting: `tables/forecasts/exp025_full/` contains errors, alignment, diagnostics, source/configuration hashes, evaluation and recent-horizon extract. `reports/exp025_results.md` interprets results and K&L fidelity; `exp025_verification.json` checks1131comparisons; `exp025_stability.json` documents early VAR instability. Current PNG/PDFs: `figures/forecasts/exp025_full_checked/`. `figures/forecasts/exp025_full/` preserves the aborted plotting attempt's partial table. Pilot/failure runs frozen; per-origin EM checkpoints/features stay local. Historical inference needs faithful benchmark/stable forecasting follow-up.

EXP-026 historical extension: verified final rates/15factors and compact provenance in `tables/signals/exp026_historical_final/`, historical overview/sector/K&L/coverage plots in `figures/signals/exp026_historical_final/`. Report and raw-row verification: `reports/exp026_results.md`, `reports/exp026_final_verification.json`; diagnostic comparisons: `reports/exp026_extension_diagnostics.json`. Initial limited-refresh fit remains in `exp026_historical_verified/`; `exp026_historical_extension/` and `exp026_historical_complete/` are incomplete pre-fit attempts, not results. Earlier count-support audits remain under `tables/history/`. Large rate exports stay local and are reproducible; descriptive outputs do not constitute a forecast rerun.

EXP-027 historical forecast rerun: `tables/forecasts/exp027_full/` contains configuration/source hashes,159matched core origins,11076forecasts,897comparisons and display extracts;810origin factor fits and features remain local under ignored checkpoints. `reports/exp027_results.md`, `exp027_verification.json`, `exp027_stability.json` and `exp027_source_cutoff_check.json` document results and limits. All VAR roots<1; current plotted PNG/PDFs are in `figures/forecasts/exp027_full/` (macro comparisons including historical K&L and composition versus aggregate). Initial interrupted pilot and completed serial pilot are preserved separately.

EXP-028 count-hat trial: `tables/forecasts/exp028_full/` contains19344forecasts,2301evaluation rows, hat-control/K&L/year display tables and the latest-origin hat series. `reports/exp028_results.md`, `exp028_verification.json`, `exp028_original_model_check.json` and `exp028_diagnostics.json` document arithmetic, original-model equality, stability and gain concentration. Count-factor/hat level/change plots are `figures/forecasts/exp028_full/count_hat_*.{png,pdf}`. Pilot is preserved; original-rate default unchanged.

EXP-029 hat-sector augmentation: `tables/forecasts/exp029_full/` holds27612forecast rows,3237comparisons, key sector contrasts and yearly payroll-gain diagnostics. `figures/forecasts/exp029_full/hat_sectors_*.{png,pdf}` shows composition versus matching hat change/level. Results/checks: `reports/exp029_results.md`, `exp029_verification.json`, `exp029_controls_check.json`; pilot preserved. Recent four-group payroll gain, historical/unemployment nulls; prior forecasts unchanged.

EXP-032 aggregate complementarity: `tables/forecasts/exp032_full/` holds108origins/25272forecasts,3354comparisons, paired key rows and gain concentration; `figures/forecasts/exp032_full/combined_aggregates_{change,level}.{png,pdf}` compares own/both/sector models to archived K&L. Results and checks: `reports/exp032_results.md`, `exp032_verification.json`, `exp032_controls_check.json`; pilot preserved. Combination worsens own-change forecasts; level complementarity modest; historical sectors do not help.
