# EXP-037 — Revise the paper around the tradable WARN-hat and clean up the codebase

**Status:** completed. **Purpose:** reporting (no new inference; every number comes from saved outputs of EXP-018, EXP-033, EXP-035 and EXP-036). **Date:** 2026-11-01. **Owner/reviewer:** primary agent; architect design memo before implementation; independent reviewer recomputation before the paper is reported.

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

- Inputs (saved outputs only; hashes in `output/tables/paper/exp037/paper_numbers.json`): `output/tables/forecasts/exp036_full/` (forecast code commit `715b277`), `output/reports/exp036_supplementary_comparisons.csv`, `output/reports/classification/exp018_full_scores.json`, `output/tables/signals/exp035_hat_components/`, the EXP-033 coverage figure, and the 162 per-origin JSON summaries pulled from OSCAR (`~/warn/output/tables/forecasts/exp036_full/origins/*.json`, 16 MB; Git-ignored; the 1.3 GB feature checkpoints were not pulled).
- Figure/table code: `code/run/make_paper_figures.py` at `a11be84` (rewritten in place by an implementer subagent; table headings revised by the primary agent). Command: `.venv/bin/python code/run/make_paper_figures.py --forecast-run exp036_full --scores output/reports/classification/exp018_full_scores.json --hat-series output/tables/signals/exp035_hat_components/series.csv --supplementary output/reports/exp036_supplementary_comparisons.csv --label exp037` (laptop, 16 s). A first run from the uncommitted script was moved aside; the rerun from `a11be84` produced byte-identical tables.
- Paper: `paper/final-paper.tex` built with `latexmk -pdf` (pdfLaTeX, biblatex with BibTeX backend); 14 pages, no errors, warnings, undefined references or overfull boxes. Two references added (Clark and West 2007; the WARN Notice Register).

## What happened

- Housekeeping (`123a9b9`): EXP-008 closed as abandoned with its uncommitted code preserved on branch `exp008-leftovers` (`af0c579`); recorded EXP-026 audit outputs committed; superseded large intermediates and pilot error files Git-ignored.
- Code retirement (`65546e6`, `a11be84`): legacy LayoffData/Gemini build and explore scripts, `run/estimate_warn_factor.py`, `lib/seasonal.py`, `lib/fcast_eval.py`, `lib/forecast_plots.py`, `paper/draft.tex`, `paper/template.tex`; logged in `notes/code_retirement.md`. Full suite 240 tests OK after the rewrite.
- Outputs: `output/figures/paper/exp037/` (classification accuracy, hat series, forecasts vs macro-only VAR for 2009–2017 and 2022+, own-hat comparison with placebo band, admitted states) and `output/tables/paper/exp037/` (8 LaTeX tables, CSVs, `sample_counts.csv`, `persistence_check.csv`, `paper_numbers.json` with 377 self-checked numbers).
- The implementer found that the `n` column of `exp036_full/absolute_rmspe.csv` counts forecast rows including unobserved targets (51 at every 2022+ horizon); its RMSPE values are correct on the matched target set. The paper cites `n` from `evaluation.csv`. Period labels differ between files (`2008-2017` vs `historical`) with identical contents.
- Paper revised per DEC-031: abstract, introduction, data and classification (T/NT accuracy 83.9% notices, 86.4% workers; confusion 377/98/88/589; predicted tradable share 40.4% vs 41.2%), WARN-hat construction, forecasting framework with pseudo-real-time limits and evaluation (Clark–West, Diebold–Mariano/HLN, 999-draw placebo rank, Holm), results against both benchmarks, 2022+ results, robustness (direct VAR, levels), conclusion and a new appendix replacing the Gemini tuning appendix. Superseded claims (76.4% Gemini, ~80,000 LayoffData notices, 28 states, 4.7 pp T/NT gain, DFM sector results, prompt priors) removed.

## Verification and interpretation

- Primary agent checked rendered pages and corrected four sentences before review (persistence horizon, tradable low point, and two descriptive statements).
- Independent reviewer (read-only) verified every number in the text and tables against `paper_numbers.json` and saved outputs, and recomputed from saved rows: RMSPE ratios (own hat/VAR, own+T/own, own/K&L at h 3, 6, 12; differences < 5e-5), T/NT accuracy and confusion from `per_row_scores` (exact), and the four primary placebo p-values from `placebo_forecast_errors.csv.gz` (0.164, 0.342, 0.614, 0.453; exact). No superseded claim survives.
- Reviewer findings fixed before commit: (W1) 2022+ persistence beats every model for unemployment only, not payrolls; (W2) at 18–24 months persistence is about as accurate as the best WARN-hat models rather than better than all; (W3) the tradable hat exceeded the nontradable hat in nearly every month through 2009 and never after 2009 except one month in 2013, not "briefly"; (W4) K&L hand-coded 2,954 notices (2019), not about 2,500; (M1) prespecification stated as DEC-030 dating with the earlier exploratory EXP-029 null disclosed; (M2) footnote on scoring NAICS 11/92 at CES and T/NT level (11 K&L labels of 11, none of 92; 12 predictions of 11 or 92), not rescored; (M3) tradable gain located in 2010–2015 origins with subperiod ratios; (M4) hat-figure caption 16 selected / 15 with worker counts, headline universe; (M5) rank-based placebo p formula; (M6) unresolved-scope exclusion (1,113 notices) stated; (M7) evidence-field list and allowlist behaviour corrected; cost stated as $5.73; credit-decline recovery described.
- Interpretation unchanged from EXP-036: the aggregate WARN-hat improves historical unemployment forecasts; the tradable WARN-hat adds no more than random splits; no material WARN gain after 2022.
- Open: `paper/presentation.tex` still describes the original results; optional leakage checks (dates-masked benchmark reclassification, real-time macro vintages) not run.
- Follow-up (2026-11-01, after review): `paper/presentation.tex` rewritten to the revised paper with the EXP-037 figures and tables (`17132e9`). A writing pass with the scholarly-paper-revision skill removed a generic opening, staged questions, an announcement sentence, a forward-pointing transition and a counted list, changed first-person plural to the paper's singular voice, and softened two statements to match the evidence (misclassification "barely changes" the tradable share; the 2022+ conclusion sentence no longer asserts slower hiring as the cause). The set of numbers in the text is unchanged (checked by diff). Figure legends still say "Our WARN-hat" for the aggregate WARN-hat.
