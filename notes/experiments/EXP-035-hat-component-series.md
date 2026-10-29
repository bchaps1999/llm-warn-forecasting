# EXP-035 — Headline, tradable/nontradable and closure/layoff series in WARN-hat units

**Status:** planned. **Purpose:** exploratory, descriptive (full-sample; never forecast inputs). **Date:** 2026-10-29. **Owner/reviewer:** primary agent; independent recomputation of key numbers.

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

Pending (after EXP-034 completes).

## What happened

Pending.

## Verification and interpretation

Pending.
