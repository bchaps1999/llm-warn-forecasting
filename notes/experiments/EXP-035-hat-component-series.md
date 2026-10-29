# EXP-035 — Headline, tradable/nontradable and closure/layoff series in WARN-hat units

**Status:** completed. **Purpose:** exploratory, descriptive (full-sample; never forecast inputs). **Date:** 2026-10-29. **Owner/reviewer:** primary agent; independent recomputation of key numbers.

## Question and plan

User request (2026-10-29): "with the latest data, we can then assemble headline series, T/NT split, and closure/layoff split (if possible). I'd like a chart(s) showing these, preferably in warn hat units." Build full-sample descriptive series from the EXP-033 snapshot and the EXP-034 combined classifications, each as a K&L-style count-scale common component (the EXP-028 construction), and chart them.

Construction (DEC-029):
- Notices: headline notices only (blank `headline_excluded`; drops amendments, rescinded, non-WARN, averted, suspended, successor-hired and no-layoff labels); unresolved worker scope (`workforce_region`, `multi_site`) dropped as in EXP-020. Month: `notification_reference_date`. Window 2006-01 to 2026-09 (last complete month).
- State-month cells: sum of reported workers. A cell is missing if any included notice in it lacks a worker count; for sector components also if any notice lacks a valid classification. Months with no notice are zero. Zeros and missing cells are both missing in the log fit (EXP-028 rule; no log1p).
- Long panel (headline, T/NT): states with headline notices in every calendar year 2006–2026 on the notification-reference axis and no register `known_source_gap` in those years. EXP-033 screen: AL, FL, IA, IL, IN, KS, KY, MD, NJ, NY, OK, OR, TX, VA, WA, WI (16).
- Labelled panel (closure/layoff): long-panel states with at least 90% of headline notices labelled `closure` or `mass_layoff` in every year: AL, IA, IL, MD, WA, WI (6). Cells are missing if any notice in the cell is `unknown` type. Sensitivity: 2010–2026 with the same rules (screen: 9 labelled states adding IN, KY, MS).
- Components: `TotalWARN` (all reported workers; the headline series), `Aggregate` (expected workers in the ten CES private sectors, excluding NAICS 11 and 92 mass), `Tradable` and `Nontradable` (expected probability-weighted workers; EXP-020 sector lists), `Closure` and `MassLayoff` (all reported workers by source label), and `TotalWARN` on the labelled panel as its reference. Sensitivity: hard-argmax `Tradable`/`Nontradable`.
- Hat: for each component separately, `warn_reconstruction.fit_count_index` on that component's state-month panel (log positive counts, full-sample centred log calendar effects, one masked AR(1) factor, sign anchored to the panel's raw monthly total), then `sum_s exp(mean_s + sd_s*loading_s*F_t)`. Units: seasonally adjusted common-component workers per month for the panel's states. Not expected layoffs; no Jensen correction or seasonal restoration; full-sample parameters use future data and are descriptive only.
- Charts (log scale): (1) headline TotalWARN hat with the raw panel total and K&L's published WARN_hat (28 states, 2025-11-14 vintage; different states, so levels differ); (2) Tradable and Nontradable hats with the Aggregate hat and the sum T+NT; (3) Closure and MassLayoff hats with the labelled-panel TotalWARN hat; plus a closure-share line from raw labelled counts.

Planned checks before reading the series:
1. Accounting: T+NT expected mass equals Aggregate mass in every complete cell; Closure+MassLayoff equals TotalWARN in labelled cells. Operational note recorded before results: the hard-argmax T+NT can fall short of Aggregate where the argmax is NAICS 11 or 92, so its gap is reported, not required to be zero.
2. Counts per component: states, positive, zero and missing cells; failed-classification and unknown-type cells reported.
3. Every factor fit converges; report iterations and AR coefficient; the hat is finite and positive.
4. Additivity gap: ratio of T hat + NT hat to the Aggregate hat, and Closure hat + MassLayoff hat to the labelled TotalWARN hat, summarised (median, 5th–95th percentile); the hats are not built to add up.
5. Correlation of hat changes with raw panel total changes for each component; correlation of the headline hat with K&L's published WARN_hat in levels and changes over 2006–2025.
6. Independent recomputation by a separate script of one component's state-month panel and hat from saved parameters.

Not done: forecasting, origin-specific fits, any claim that a component predicts outcomes; any choice among sensitivities by appearance.

## Exact inputs and execution

- Inputs: export `data/raw/warn_live/2026-10-29-7f7df8c/warn_notices.csv.gz` (SHA-256 `e64c1a18…cf22`); predictions `data/derived/classification/exp034_combined/predictions.csv` (SHA-256 `9c932a4b…fa35`); coverage `output/tables/coverage/exp033/`; K&L `data/raw/kl_factor/WARNFactors_20251114.csv`.
- Code: final outputs at `c490db0`. Earlier runs at `a4229406` and `a3310be` produced the same series; they were deleted unrecorded and regenerated only to fix chart titles (Oklahoma listed although uninformative, then a clipped title and an x-axis widened by recession shading). No construction change.
- Commands: `MPLBACKEND=Agg MPLCONFIGDIR=/private/tmp/warn-mpl OPENBLAS_NUM_THREADS=1 .venv/bin/python code/explore/plot_hat_components.py --notices data/raw/warn_live/2026-10-29-7f7df8c/warn_notices.csv.gz --predictions data/derived/classification/exp034_combined/predictions.csv --coverage output/tables/coverage/exp033 --kl-factor data/raw/kl_factor/WARNFactors_20251114.csv --start 2006-01 --end 2026-09 --table-output output/tables/signals/exp035_hat_components --figure-output output/figures/signals/exp035_hat_components`; sensitivity identical with `--start 2010-01` and `_2010` output labels. Logs `output/reports/logs/exp035_hat_components*.log` (local).
- Outputs: `output/tables/signals/exp035_hat_components{,_2010}/` (series, parameters, state-month panels, diagnostics) and `output/figures/signals/exp035_hat_components{,_2010}/hat_components.{png,pdf}`.

## What happened

Notices: 92,678 headline; 76,370 kept after dropping 1,113 unresolved-scope and 15,195 headline notices with no notification-reference date (mostly states that report only effective dates). All 96,456 notices have valid classifications.

Panels matched the pre-registered screen: long 16 states, labelled 6 (2006 start); long 23, labelled 9 (2010 start). Oklahoma is selected but reports no worker counts (DEC-021), so the factor model excludes it as uninformative: the effective long panel is 15 states (22 from 2010). Every fit converged (28–95 EM iterations; AR 0.80–0.92).

Main run (2006-01 to 2026-09), hat levels in workers per month:

| Series | 2009 peak | 2019 mean | 2020 peak | Oct 2025–Sep 2026 mean | Sep 2026 |
|---|---|---|---|---|---|
| Headline TotalWARN (15 states) | 25,851 | 9,785 | 60,834 | 10,013 | 8,350 |
| Tradable (expected) | 11,967 | 2,683 | 8,779 | 2,111 | 1,844 |
| Nontradable (expected) | 10,233 | 5,848 | 44,602 | 6,761 | 5,816 |
| Closure (6 states) | 3,713 | 1,807 | 2,886 | 1,645 | 1,521 |
| Mass layoff (6 states) | 1,995 | 817 | 7,725 | 1,402 | 1,991 |

Readings (descriptive): the tradable hat dominated layoffs through the 2008–09 recession and has drifted down since, reaching new lows in 2026, while the nontradable hat carried the 2020 spike and has risen since 2022. In the labelled states closures were the larger component until about 2021; since 2022 mass layoffs have risen to about the closure level and were above it in late 2025 and September 2026. The 2020 spike is mainly mass layoffs (temporary layoffs), not closures. Raw labelled-panel closure share of workers 2006–2025: 59.5% (55.1% on the 9-state 2010 panel).

Checks:
- Accounting: expected T+NT equals Aggregate in all 3,619 complete long-panel cells (max gap 4e-12); Closure+MassLayoff equals labelled TotalWARN in all 1,432 cells (gap 0). Hard-argmax T+NT falls short of Aggregate by up to 648 workers in a cell, where the argmax is NAICS 11 or 92 (expected, per the operational note).
- Additivity of separately fitted hats (median, 5th–95th percentile): T+NT over Aggregate 0.85 (0.75–0.95); hard-argmax 1.01 (0.90–1.16); Closure+MassLayoff over labelled TotalWARN 1.04 (0.85–1.26). 2010 sensitivity: 0.83, 1.05, 1.10.
- Change correlation of each hat with its raw panel total: 0.71 headline, 0.57 tradable, 0.62 nontradable, 0.39 closure, 0.56 mass layoff (smoothing removes much monthly noise). Expected vs hard-argmax tradable hat changes: 0.92.
- Headline hat vs K&L's published WARN_hat, 2006-01 to 2025-11 (238 months): level correlation 0.959, change correlation 0.886 (2010 run: 0.977, 0.908). Our hat sits below K&L's because the panel has fewer states.

## Verification and interpretation

- Independent recomputation (scratch script without project imports): from the raw export and combined predictions it rebuilt the long-panel Tradable and labelled-panel Closure state-month panels (identical missing patterns; max differences 9e-13 and 0 over 3,619 and 1,432 cells) and every hat from saved parameters and factors (max relative error 7e-16), for both runs.
- These are full-sample descriptive series: calendar effects and factor parameters use the whole window, so they are not pseudo-real-time and must not be used as forecast inputs. The hats are common-component indices in K&L units, not expected layoffs, and separately fitted components do not add up.
- The closure/layoff split covers 6 (or 9) states that label notice types; it is not national. Within those states, unknown-type notices mask their cells (62 and 98 cells).
- Tradable shares rest on LLM probabilities; new archive notices (8,151) were classified in EXP-034 without new accuracy evidence.
- Not done: any forecasting use or significance claim.

Next: if the components are to be tested in forecasts, origin-specific versions with nested benchmarks and a random-split placebo are needed (see the design discussed 2026-10-29).
