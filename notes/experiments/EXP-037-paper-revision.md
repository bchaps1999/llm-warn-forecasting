# EXP-037 — Revise the paper around the tradable WARN-hat and clean up the codebase

**Status:** planned. **Purpose:** reporting (no new inference; every number comes from saved outputs of EXP-018, EXP-033, EXP-035 and EXP-036). **Date:** 2026-11-01. **Owner/reviewer:** primary agent; architect design memo before implementation; independent reviewer recomputation before the paper is reported.

## Question and plan

User requests (2026-11-01):

- "for now I'm inclined to preserve the structure and spirit of the original paper but use these updated notices and the warn hat version of the series"
- "let's skip it then for this version, and focus on building around the tradable hat series. Let's leave out the closures/mass layoffs stuff for now. and let's have two versions of the benchmark for intuitivion: one relative to the macro only, and one relative to our aggregate hat series. let's remove any stuff that isn't relevant for this version of the paper. have the architect agent brainstorm about how all the pieces should fit together in the updated paper and if we're missing anything. (including how we're thinking about data leakage)"
- "let's incorporate code clean up here as well. and don't forget to include the T/NT classification split accuracy as well."

Scope decisions are in DEC-031. Revise `paper/final-paper.tex` keeping its five-section structure, replacing the LayoffData/Gemini pipeline, the CES-weighted and DFM sector series and the EXP-002 results with: the 2026-10-29 warn-live snapshot (EXP-033), the Jev probability classification (EXP-019/EXP-034) and its K&L-labelled benchmark accuracy at NAICS, CES and T/NT level (EXP-018), the count-scale WARN-hat and its tradable/nontradable components (EXP-028, EXP-035), and the EXP-036 forecast comparison restricted to the tradable contrast. The closure/mass-layoff contrast, the tradable-share series, the four-group composition and the K&L combination are left out of the paper (one appendix sentence at most).

### Architect design memo (2026-11-01, before implementation)

Main points adopted (full memo in the session transcript; key checks reproduced by the primary agent from `output/tables/forecasts/exp036_full/{absolute_rmspe.csv, forecast_errors.csv}` and `output/reports/exp036_supplementary_comparisons.csv`):

1. The K&L archive ends in 2021-12; K&L comparisons are historical (2009–2017) only.
2. Our hat uses a 2026 snapshot that includes archives added in 2026; K&L's archive is real time. The margin over K&L is partly a data-vintage effect and must be stated with it.
3. At h = 12 the macro baseline (unemployment RMSPE 1.202) is worse than persistence (0.876); our hat (0.856) is close to persistence. Show persistence in the main baseline-relative figure and confine headline statements to h ≤ 9.
4. The tradable split's small unemployment gain comes from 2011–2015 origins (h = 3 squared-error reductions by origin year: 2009 −0.04, 2010 +0.03, 2011 +0.20, 2012 +0.10, 2013 +0.05, 2014 +0.13, 2015 +0.06, 2016 −0.01, 2017 −0.03), not from the recession.
5. Agg + NT is only approximately a reparameterisation of Agg + T (separately fitted nonlinear hats); an NT row is not a test of tradable specificity. One sentence at most.
6. Leakage inventory (12 channels): every estimated object (state admission, calendar effects, factor and hat fits, VAR) uses data dated before each origin; residual limits are pseudo-real-time (2026 notice snapshot and archive additions, one 2026 classifier, current-vintage macro and CES data, specification chosen on the evaluation sample before EXP-036). No genuine leak found. Optional tests (dates-masked benchmark reclassification, ALFRED macro vintages) deferred unless the user asks.

### Planned work

A. **Working-tree housekeeping** (before any paper work):
   - EXP-008 leftovers (never committed: `code/explore/inventory_state_coverage.py`, `code/tests/explore/`, README hunks): preserve on a side branch `exp008-leftovers` and remove from this branch; mark EXP-008 abandoned (superseded by EXP-023 and EXP-033). Keep the `data/source_manifest.csv` rows for the `data/raw/warn_live/2026-10-02/` files that exist on disk.
   - Untracked recorded outputs: commit the small EXP-026 audit outputs; Git-ignore the large superseded `exp026_historical_verified` tables and the EXP-036 pilot forecast-error files (their configurations are already committed).
B. **Code retirement** (`git rm`, logged in `notes/code_retirement.md`, READMEs and `AGENTS.md` updated in the same commit): the legacy LayoffData/Gemini build (`build/run_build.py`, `clean_warn_data.py`, `aggregate_state_data.py`, `aggregate_sector_data.py`, `seasonal_adjust_series.py`, `build_national_aggregate.py`), its explore scripts (`plot_industry_trends.py`, `plot_data_quality.py`, `plot_classification_metrics.py`, `plot_state_factor.py`, `check_correlation.py`, `estimate_sector_factor.py`), `run/estimate_warn_factor.py`, and the libraries only they use (`lib/seasonal.py`, `lib/fcast_eval.py`), after an import check shows no live caller. `paper/draft.tex` (the earlier proposal) and `paper/template.tex` (unrelated template) are retired the same way. Code used by recorded experiments that is still live (closure components, four-group composition, vacancies, verification scripts) stays. Frozen outputs are not deleted.
C. **Pull EXP-036 per-origin files** from OSCAR (`~/warn/output/tables/forecasts/exp036_full/origins/`, Git-ignored) for the admitted-states table; no rerun.
D. **Figures and tables**: rewrite `code/run/make_paper_figures.py` in place to read only saved outputs and write `output/figures/paper/exp037/` and `output/tables/paper/exp037/` (new folders), plus a `paper_numbers.json` with every number cited in the text:
   - coverage figure (from EXP-033);
   - classification accuracy table at NAICS, CES and T/NT level, notice- and worker-weighted, with employer-group bootstrap intervals, and the T/NT confusion matrix with class balance (from `output/reports/classification/exp018_full_scores.json`);
   - full-sample T/NT WARN-hat figure without closure panel (from `output/tables/signals/exp035_hat_components/series.csv`, labelled descriptive);
   - forecast figure A: RMSPE relative to the macro-only VAR by horizon (historical; also recent), with persistence, K&L archive, own hat, own hat + tradable;
   - forecast figure B: own hat + tradable relative to own hat by horizon, with the placebo 5th-percentile/median band;
   - tables at h = 3, 6, 12 under both benchmarks with n and test p-values; the four primary tradable rows of `component_primary.csv`; admitted states per origin; notice waterfall.
E. **Paper text** (`paper/final-paper.tex`), following the scholarly-paper-revision skill: rewrite abstract, introduction contribution, data, classification, series construction, forecasting framework (adding evaluation and pseudo-real-time/leakage paragraphs), results and conclusion; replace the Gemini appendix. Retract the superseded claims listed in the memo (76.4% Gemini accuracy, ~80,000 LayoffData notices, 28 states, the 4.7 pp T/NT gain, DFM sector results). Build with the existing LaTeX toolchain.
F. **Review**: an independent reviewer checks every number in the paper against `paper_numbers.json` and the saved outputs, recomputes at least the main forecast ratios and the T/NT accuracy from saved rows, and checks that the paper's configuration matches the code.

### Planned checks

- Import check before retirement; full test suite and hygiene test after each phase.
- Every figure/table value equals the corresponding saved-output value (scripted comparison in the figure script and independently by the reviewer).
- No new forecast, classification or paid call. Only `exp036_full` forecasts are cited.

## Exact inputs and execution

To be filled in.

## What happened

To be filled in.

## Verification and interpretation

To be filled in.
