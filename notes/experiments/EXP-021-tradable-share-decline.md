# EXP-021 — Investigate declining tradable WARN composition

**Status:** planned. **Purpose:** exploratory. **Date:** 2026-10-07. **Owner:** primary agent.

## Question and design

Does the declining composition factor correspond to a decline in actual WARN layoff shares? How much of the observed change can be accounted for by sector employment shares versus layoffs relative to sector employment? Does it survive constant geographic weights, classification/date/scope sensitivities, large-notice exclusion and leaving individual states out?

Use only verified EXP-020 frozen classifications, matched monthly rates, CES employment and saved factors. No new API calls or model fitting. Tradable means mining/logging, manufacturing, information and financial activities; it is not synonymous with goods production. Compare the 12-state long panel in 2006–2010 versus 2022–2025, and the 28-state modern panel in 2015–2019 versus 2022–2025. Annual plots include the pandemic separately and label 2026 as partial; endpoint comparisons use complete calendar years. Windows are fixed before seeing these diagnostics. Unequal window lengths are handled through employment person-month exposure, not comparisons of raw totals.

Compute annual probability-weighted worker shares, matched CES employment shares and relative tradable/nontradable layoff rates. All ten sectors use identical observed state-months. Decompose endpoint share changes exactly with a two-block symmetric Shapley accounting identity: changes in ten-sector employment weights versus changes in worker/employment rates. This describes measured data and is not a causal decomposition.

Compare annual counterfactual shares holding baseline sector employment weights fixed, and a separate sensitivity with fixed baseline geographic employment weights applied to observed state-sector rates. A joint fixed geographic/sector mix is supplementary. Do not renormalize away a state with an unestimable rate; label those years unavailable. These adjustments cannot recover notices missing from archives or undo informative missingness. Inspect state and sector contributions, hard labels versus probabilities, notice-date-only versus reference-date timing, inclusion of ambiguous source-state scopes, leave-one-state-out endpoint changes, and removing the five largest eligible notices in each panel-year. Large notices are ranked by source worker counts, not the industry result.

## Planned verification

Check frozen source/table hashes, unique state/month/sector keys, complete ten-sector masks, worker mass reconciliation, finite positive employment exposure, share bounds, tradable/nontradable odds identity, and Shapley reconstruction. Synthetic tests must show proportional economy growth cancels, pure employment reallocation and pure intensity changes decompose correctly, and missing sectors are rejected rather than filled as zero. Reconstruct notice-level eligible worker totals against saved monthly rows. Independently recompute a reported endpoint share/decomposition directly from saved rows using a separate calculation. Inspect plots and retain all results, including absence of a robust decline.

Subagent architecture/review was attempted, but unavailable: the existing agent cannot be found and spawn/resume hit the tool's thread limit. Proceed with bounded primary implementation and a separate arithmetic recomputation; do not describe this attempt as externally reviewed.

## Inputs and execution

Primary folder: `output/tables/signals/exp020_worker_complete/` (verified EXP-020 summary and factors). Large matched monthly/sensitivity rates remain local. Frozen source: `data/raw/warn_live/2026-10-06-bc03ef628e50.csv.gz`; complete predictions: `data/derived/classification/exp019_credit_recovery/predictions.csv`.

Planned command after code commit:

```sh
MPLCONFIGDIR=/private/tmp/warn-mpl .venv/bin/python code/explore/analyze_warn_composition.py --signals output/tables/signals/exp020_worker_complete --notices data/raw/warn_live/2026-10-06-bc03ef628e50.csv.gz --predictions data/derived/classification/exp019_credit_recovery/predictions.csv --output output/tables/composition/exp021_decline --figure-output output/figures/composition/exp021_decline
```

Exact code revision, input/output hashes, commands, sample/support counts and findings will follow.

## First run and follow-up checks

At 8fceaf0bcb28baa5feab38c0ddddccc655232af2, the planned command exited0 (log exp021_decline.log). First outputs `exp021_decline` are preserved. Long-panel worker share fell53.54%→35.98% (−17.56pp); exact accounting assigns−4.29pp to employment mix and−13.26pp to measured within-sector intensity. Modern share40.13%→38.66% (−1.47pp), with−1.20pp mix/−0.27pp intensity. These are exploratory initial findings, not yet independently recomputed.

Follow-up checks planned after these findings: compare economically defined alternative early windows2006–07 (before financial crisis),2011–14 (after it),2015–19 (before pandemic) against2022–25, without selecting a preferred endpoint by its result. Inspect source activity-text/address availability and worker-weighted classifier probability concentration/entropy over time from frozen packets; conditional activity-text subgroups are diagnostics, not representative estimates. Summarize large-notice removal over endpoint windows. Correct clipped sector-plot labels and fractional year ticks. Rerun current code into NEW `exp021_checked` table/figure folders and preserve the first attempt. No new classifiers or factor fits.

Pre-run schema inspection found packet location is a string, not an address dictionary. Address availability is measured from explicit address source fields instead; corrected before running.

## Completed follow-up and checks

Run at a32d96c; exact full commit and source/output SHA-256 values are saved in `output/tables/composition/exp021_checked/summary.json`. Command exited0:

```sh
MPLCONFIGDIR=/private/tmp/warn-mpl .venv/bin/python code/explore/analyze_warn_composition.py --signals output/tables/signals/exp020_worker_complete --notices data/raw/warn_live/2026-10-06-bc03ef628e50.csv.gz --predictions data/derived/classification/exp019_credit_recovery/predictions.csv --bundle data/derived/classification/exp019_warn_live --output output/tables/composition/exp021_checked --figure-output output/figures/composition/exp021_checked
```

Log: `output/reports/logs/exp021_checked.log`. No FRED pull, forecast origins/horizons, paid calls or refits. Results and caveats: `output/reports/composition/exp021_results.md`. Source counts and full support are in saved summaries and annual tables. Separate direct arithmetic (without diagnostic imports) reproduces endpoint shares and Shapley components; all source/table/figure hashes pass (`exp021_verification.json`). Full unittest discovery passed (see exp021_tests.log). Both figures inspected; corrected axis labels readable. Agent review unavailable due thread limit, so do not represent this as agent-reviewed.

Alternative windows show long decline −19.86pp (2006–07),−8.36pp (2011–14),−2.13pp (2015–19), while modern late share is2.71pp above2017–19. Removing top5 notices/year leaves19.12pp historical decline. Activity-text subgroups both decline. Hence historical composition shifts and cycles both matter; a continuous modern trend is not established. Coverage and time-varying label accuracy remain unresolved. Next: dated establishment-level label/coverage audit before economic attribution or changes to factor detrending.
