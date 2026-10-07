# EXP-029 — Sector composition beyond WARN-hat

Completed exploratory trial, 2026-10-07. Four-group composition adds information for recent payroll forecasts beyond the stronger count-hat aggregate. It does not deliver a general improvement in unemployment forecasting or in the historical sample. T/NT is weaker.

## Design

Primary benchmark: CountHat_Change; CountHat_Level is a prespecified sensitivity. Each benchmark is augmented with the existing origin-fitted T/NT factor or three four-group share factors (education/health reference). These are share factors, not separately backtransformed sector count hats. Their original partialling against the rate aggregate is preserved; orthogonality to the new benchmark is not needed for nesting. Macro variables, VAR(2), 137-calendar-month windows, frozen sources, COVID exclusions and forecast horizons match EXP-028. Exact same training rows within each nested contrast. No paid calls or source refresh.

162 requested origins, 159 complete across all 12 core models. 108 historical origins (2009–2017) and 51 recent origins (April2022–September2026). November2025–January2026 fail equally due to missing October2025 macro values in the frozen source. Outcomes have fewer realized targets by horizon. K&L controls remain historical only, with no substituted modern vintage.

## Primary results

Ratios are sector-model RMSPE divided by matching CountHat_Change RMSPE; below1 is better. P-values are one-sided, calendar-HAC, exploratory and unadjusted across all searched specifications/outcomes/horizons.

| Period | Outcome | Horizon | Split | n | Ratio | CW p | DM p |
|---|---|---:|---|---:|---:|---:|---:|
| 2009–2017 | ur_ssur | 3 | TNT | 108 | 1.0054 | 0.3624 | 0.6344 |
| 2009–2017 | ur_ssur | 3 | Four | 108 | 1.0612 | 0.9955 | 0.9967 |
| 2009–2017 | ur_var | 3 | TNT | 108 | 1.0020 | 0.2915 | 0.5495 |
| 2009–2017 | ur_var | 3 | Four | 108 | 1.0721 | 0.984 | 0.9868 |
| 2009–2017 | d_uspriv | 3 | TNT | 108 | 1.0381 | 0.9406 | 0.9726 |
| 2009–2017 | d_uspriv | 3 | Four | 108 | 1.0256 | 0.5419 | 0.8368 |
| 2009–2017 | ur_ssur | 6 | TNT | 108 | 1.0112 | 0.4222 | 0.8565 |
| 2009–2017 | ur_ssur | 6 | Four | 108 | 1.0503 | 0.9381 | 0.9976 |
| 2009–2017 | ur_var | 6 | TNT | 108 | 1.0115 | 0.4325 | 0.7848 |
| 2009–2017 | ur_var | 6 | Four | 108 | 1.0498 | 0.7707 | 0.9658 |
| 2009–2017 | d_uspriv | 6 | TNT | 108 | 1.0267 | 0.7901 | 0.8804 |
| 2009–2017 | d_uspriv | 6 | Four | 108 | 1.0130 | 0.3816 | 0.8212 |
| 2009–2017 | ur_ssur | 12 | TNT | 108 | 0.9971 | 0.1602 | 0.4263 |
| 2009–2017 | ur_ssur | 12 | Four | 108 | 1.0313 | 0.6435 | 0.9725 |
| 2009–2017 | ur_var | 12 | TNT | 108 | 0.9906 | 0.1286 | 0.2796 |
| 2009–2017 | ur_var | 12 | Four | 108 | 1.0266 | 0.4336 | 0.9625 |
| 2009–2017 | d_uspriv | 12 | TNT | 108 | 1.0142 | 0.6251 | 0.8571 |
| 2009–2017 | d_uspriv | 12 | Four | 108 | 1.0062 | 0.3603 | 0.6012 |
| 2022+ | ur_ssur | 3 | TNT | 47 | 1.0053 | 0.3169 | 0.5329 |
| 2022+ | ur_ssur | 3 | Four | 47 | 1.0340 | 0.707 | 0.8857 |
| 2022+ | ur_var | 3 | TNT | 47 | 0.9941 | 0.2098 | 0.4583 |
| 2022+ | ur_var | 3 | Four | 47 | 1.0410 | 0.8599 | 0.943 |
| 2022+ | d_uspriv | 3 | TNT | 48 | 1.0283 | 0.7283 | 0.8442 |
| 2022+ | d_uspriv | 3 | Four | 48 | 0.9775 | 0.03338 | 0.1238 |
| 2022+ | ur_ssur | 6 | TNT | 44 | 1.0076 | 0.3089 | 0.5435 |
| 2022+ | ur_ssur | 6 | Four | 44 | 0.9930 | 0.1801 | 0.3554 |
| 2022+ | ur_var | 6 | TNT | 44 | 1.0016 | 0.2979 | 0.5103 |
| 2022+ | ur_var | 6 | Four | 44 | 1.0101 | 0.615 | 0.7172 |
| 2022+ | d_uspriv | 6 | TNT | 45 | 1.0243 | 0.6046 | 0.7763 |
| 2022+ | d_uspriv | 6 | Four | 45 | 0.9649 | 0.0005372 | 0.007007 |
| 2022+ | ur_ssur | 12 | TNT | 41 | 0.9877 | 0.06715 | 0.3534 |
| 2022+ | ur_ssur | 12 | Four | 41 | 0.9856 | 0.09812 | 0.2018 |
| 2022+ | ur_var | 12 | TNT | 41 | 0.9945 | 0.2265 | 0.4097 |
| 2022+ | ur_var | 12 | Four | 41 | 1.0045 | 0.5675 | 0.6017 |
| 2022+ | d_uspriv | 12 | TNT | 42 | 1.0119 | 0.4926 | 0.5954 |
| 2022+ | d_uspriv | 12 | Four | 42 | 0.9897 | 3.855e-08 | 0.0002497 |

At six months, four groups reduce recent payroll error by3.51% (n45; CW p0.000537, DM p0.00701). At three months the reduction is2.25%; at twelve months1.03%. The gain is not solely a2022 artifact:33of45 six-month payroll targets improve; excluding2022 gives a ratio0.9600. Gains by origin year:2022 3.0%,2023 20.6%,2024 27.0%,2025 46.0%,2026 3.4% of net SSE reduction. The recent sample remains small and overlapping.

Historical six-month four-group ratios are1.0503 for flow unemployment,1.0498 for direct unemployment and1.0130 for payroll: worse than hat alone. T/NT is near neutral for unemployment and worse for payroll at that horizon. Recent unemployment improvements are small, inconsistent across flow/direct methods and horizons; no broad unemployment claim.

## Level sensitivity

Four-group recent payroll reductions persist with CountHat_Level:4.16% at three months,4.29% at six and1.42% at twelve. Historical six-month four-group ratios are1.0371 flow unemployment,1.0349 direct unemployment and1.0229 payroll. Level T/NT has some longer-horizon historical unemployment reductions but weak tests, and worsens recent forecasts. Do not switch the aggregate representation by period or outcome to select winners.

## Checks and interpretation

Code revision: c33edcb93409d5cd4055071877c63c42a2d26dd1. Full unittest suite221passed; hygiene10passed. Pilot:4origins,24factorfits,676forecasts,3237evaluation rows checked independently. Full run:27612forecasts,972converged factorfits,3237evaluation rows independently recomputed (RMSPE/CW/DM, hashes, source cutoffs, actuals, error identities, hat reconstruction and differencing). Maximum ratio discrepancy6.7e-16. 19344 original EXP-028 forecast rows are exactly unchanged, as are162 saved feature frames;324 nested mode-origin training samples match. All2160 reported VAR fits have roots below1 (maximum0.998531). No new fit failure beyond the known macro gap and unavailable modern K&L vintages.

Separate expert-agent review could not run because the session agent-thread limit was reached. Independent numerical verification ran without importing production fitting/evaluation functions; it verifies arithmetic and provenance, not archive completeness or model identification. Current-vintage WARN/CES/macro data and conditional quiet-month coverage prevent an authentic historical-release claim. Earlier and current specification searches require caution with significance. Classification uncertainty is not propagated into forecast intervals.

The defensible result is narrowly sector composition improving recent payroll forecasts beyond aggregate WARN-hat, with a historical/unemployment null. Keep both benchmark families in the research record; no default change. A future prespecified robustness step could compare a parsimonious/shrunk four-group VAR and extend the realized recent evaluation sample, without choosing settings from this test sample.

Figures: output/figures/forecasts/exp029_full/hat_sectors_{change,level}_{2008-2017,2022+}.{png,pdf}. Primary key rows and yearly SSE accounting are in the run folder. Full source paths/SHA256, origins and parameters: configuration.json. Independent evidence: output/reports/exp029_verification.json and exp029_controls_check.json. Execution commands are in notes/experiments/EXP-029-hat-sector-forecasts.md.
