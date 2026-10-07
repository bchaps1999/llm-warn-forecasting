# Declining tradable WARN share: EXP-021

The long historical decline is substantial, but it is neither explained entirely by employment shifting into nontradable sectors nor a steady decline continuing throughout recent years. These are descriptive accounting results, not causal estimates.

## Definition and matched sample

Tradable means Mining and Logging, Manufacturing, Information, and Financial Activities. It is not synonymous with goods production. Shares divide probability-weighted tradable workers by workers assigned to the ten included CES sectors, without renormalizing excluded industry probability. Workers and employment use identical observed state-month cells. Long panel: 12 states, 2006–August 2026, 2,351 observed state-months; modern panel: 28 states, 2015–August 2026. Endpoint comparisons exclude partial 2026. Missing observations remain missing. State archive completeness remains an assumption.

## Endpoint accounting

| Panel / early window | Early share | 2022–2025 share | Change, pp | Employment mix, pp | Measured intensity, pp |
|---|---:|---:|---:|---:|---:|
| Long, 2006–2010 | 53.54% | 35.98% | −17.56 | −4.29 | −13.26 |
| Modern, 2015–2019 | 40.13% | 38.66% | −1.47 | −1.20 | −0.27 |

Employment exposure is the sum of matched employment across observed months. Sector layoff intensity divides workers by that exposure, so growing employment and unequal window lengths are accounted for. The symmetric two-block Shapley accounting averages the two orders of changing sector employment weights and sector rates; components sum exactly to the observed change. About one quarter of the long decline is attributable to changing employment weights in this accounting. “Intensity” also reflects reporting, selection and classification; it does not establish a causal change in layoff propensity.

Manufacturing accounts for −15.34pp of the historical worker-share change, financial activities −4.88pp, mining −0.16pp, and information +2.82pp. Private Education and Health Services gains +6.71pp and Professional and Business Services +4.22pp. The private CES denominator does not establish that all WARN establishments have private ownership.

## Timing is central

Long-panel changes versus 2022–2025: −19.86pp from 2006–2007; −8.36pp from 2011–2014; −2.13pp from 2015–2019. The early decline is not solely a Great Recession artifact, but the magnitude depends strongly on the starting period.

Modern-panel changes: −7.59pp from 2015–2016, but **+2.71pp from 2017–2019**. The pandemic produces an exceptional nontradable layoff surge and a subsequent rebound. The data support a historical downward shift more clearly than a continuous contemporary downward trend.

## Measurement and concentration checks

Historical declines persist under hard labels (−19.22pp), notice-date assignment (−15.11pp), and admitting all source-state scopes (−18.27pp). Leaving out one state produces declines between −20.06 and −15.35pp. Fixing geography gives an endpoint decline of about18.28pp; fixing both geography and sector employment composition leaves about13.99pp. These checks do not repair informative missingness or certify coverage.

Removing the five largest notices per year gives historical shares54.23%→35.11%, a decline of19.12pp. Thus a few huge notices do not explain it. Source activity-text subgroups also decline: notices without activity text58.62%→37.66%; with activity text43.03%→30.50%. These conditional groups are not representative validation samples. Classifier confidence weakens somewhat over time; confidence is not measured accuracy, and these checks cannot exclude time-varying misclassification.

These results use unlogged raw worker shares and rates. Therefore the historical decline is not created solely by log1p. The previously plotted composition factor is a standardized, residualized, smoothed latent series rather than a percentage; its apparent trend must be interpreted separately.

## Validation, provenance and outputs

The checked run used code revision a32d96c (full revision in tables/summary.json), frozen source notices and complete EXP-019 predictions, and the EXP-020 worker-complete matched rates. No new model calls, factor estimation, or external data retrieval. All input, table and figure hashes checked. Separate direct pivot/arithmetic recomputation reproduced both endpoint shares and both decomposition components without importing the diagnostic library. Notice-level eligible worker totals reconcile to the saved monthly cells. Full automated suite passed; logs retain execution evidence. Separate agent review was unavailable because the agent thread limit was reached.

Tables: `output/tables/composition/exp021_checked/`; plots: `output/figures/composition/exp021_checked/`; direct recomputation: `output/reports/composition/exp021_verification.json`. The first attempt under exp021_decline is preserved. Annual geography counterfactual gaps are intentional when any required state has no observed rates; no renormalization over surviving states.

## Implication

Use employment-adjusted sector rates and distinguish longer historical composition shifts from cyclical movements. Before treating the shift as economic structure rather than measurement, prioritize a dated, establishment-level audit of manufacturing/education/health/business-service classification and state reporting coverage. Do not detrend the composition signal on the strength of these exploratory results alone.
