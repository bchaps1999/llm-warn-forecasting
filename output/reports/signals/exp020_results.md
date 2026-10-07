# WARN signal rebuild — verified results

All 88,305 frozen warn-live notices now have completed Jev classifications. The cumulative project ledger is **$5.162167566 of $10**, including $0.0385 in retained unknown-cost allowances. Nineteen reviewed manual recoveries preserve the original failed attempts, request identities and costs. The complete prediction export and raw journals remain local.

The main panel contains **28 states, January 2015–August 2026**. A **12-state, January 2006–August 2026** panel provides a longer-history sensitivity. States require annual notification-reference activity and at least one dated finite, nonnegative worker count in the selection window. Zero counts qualify. Oklahoma is excluded because all 202 records lack worker counts. This source-field correction was discovered after the first extraction; both attempts are preserved in EXP-020.

The build produces all-WARN and included-sector aggregates, ten CES sector intensity factors, tradable/nontradable factors and a residual composition factor. All **30 fits converged** in 4–132 iterations. Inputs share explicit coverage, worker, revision, scope and employment-denominator masks. Counts are probability-weighted without renormalizing excluded agriculture/public-administration mass. Rates use matched state/sector employment. Factor estimation uses log intensity, calendar effects, observed standardization and a stationary masked AR(1) model; composition uses unlogged tradable shares after removing calendar effects and aggregate intensity.

| Panel | Eligible notices | Known workers | Monthly intensity states | Positive composition state-months |
|---|---:|---:|---:|---:|
| Modern | 33,493 | 3,215,678 | 20–28 | 2,693 |
| Long history | 21,196 | 2,291,521 | 5–12 | 2,146 |

The aggregate tracks the published K&L factor closely over common months, but modern pre-pandemic agreement is weaker:

| Panel | All common months | Before 2020 | From 2022 |
|---|---:|---:|---:|
| Modern | 0.968 (130 months) | 0.628 (60) | 0.921 (46) |
| Long history | 0.961 (238 months) | 0.895 (168) | 0.928 (46) |

These are descriptive correlations across different source/state/vintage definitions. Sector plots show distinct movements around the common pandemic spike; composition has separate persistent variation. Neither establishes incremental forecasting information. Coverage is a working archive-availability assumption, classification probabilities are operational uncalibrated outputs, and full-sample smoothing uses future information relative to historical dates.

Independent review reproduced monthly worker allocations, denominators, masks, exclusion waterfalls, composition residuals/control orthogonality and correlations, and checked every source/table/figure hash. All 187 automated tests passed. All 5,432 intensity values shared with the first run remain identical; removing Oklahoma corrected pooled denominators and allowed composition estimation.

Current results: `output/tables/signals/exp020_worker_complete/`; PNG/PDF figures: `output/figures/signals/exp020_worker_complete/`. The first attempt, `exp020_warn_live`, retains its two documented composition failures and is not the active specification. Large reproducible monthly rate panels remain local; compact factors, inputs, diagnostics and figures are versioned. Exact commands and provenance are recorded in `notes/experiments/EXP-020-warn-live-signals.md`.

Next research step: freeze these definitions and build pseudo-real-time vintages before testing whether sector or composition signals improve forecasts over aggregate WARN. The present figures do not answer that question.
