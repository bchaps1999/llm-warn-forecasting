# EXP-024 — Four fixed industry groups and national JOLTS

Historical12-state panel, January2006–August2026, same source notice/classification and monthly availability masks as EXP-020. No state expansion or model refit. Groups follow the proposed NAICS partition exactly (agriculture11/public administration92 excluded): production/distribution21,22,23,31–33,42,48–49; information/business51–56; consumer44–45,71,72,81; education/health61–62.

## Construction

Reconstruct eligible source notice allocations from frozen20-class probabilities. Transfer retail worker mass out of Trade/Transportation/Utilities into Consumer. Download national industry job-opening counts and CES employment, plus retail employment for12selected states. National group vacancies are100*sum(openings)/(sum(employment)+sum(openings)), not an average of component rates. Four groups conserve the existing ten-sector worker and employment totals exactly.

State retail employment uses current FRED CES data nested within frozen EXP-020 TTU employment; production’s nonretail TTU employment is the residual. This mixes vintages and should be refreshed jointly for adopted inference. All residuals positive, no missing retail state-months; all2351observed cells retained. National employment and openings use current NSA snapshots. CES and JOLTS industry definitions follow the matching broad sectors; excluded agriculture means the small logging component of the Mining/Logging employment denominator is not separately identified in WARN. Private CES/JOLTS scope does not certify every WARN establishment’s ownership.

WARN pooled rates sum workers over the same observed states as the employment denominator each month, then divide by employment and multiply by10,000. State masks vary over time. Vacancy geography remains national. Both source rates are NSA. Plot12-month trailing arithmetic averages with12consecutive nonmissing months required; no interpolation/log transform. Standardized overlays use each series’ own mean and population SD over common overlap237months, December2006–August2026. These are smoothed rates, not fitted latent factors or real-time forecast regressors.

## Figures and interpretation

`four_group_overlays.png/pdf`: four standardized panels with identical axes. Production/distribution and information/business have noticeable recession layoff increases alongside low national vacancies; consumer services show an exceptional pandemic displacement spike. Education/health have distinct timing. These visual contrasts do not identify reemployment effects. Pandemic spikes materially influence full-overlap standardization and smoothing spreads short-lived events over a year.

`four_group_rates.png/pdf`: original units, monthly faint lines and trailing means bold; WARN workers/10,000employees on left, national vacancypercent on right. Compare original magnitudes here rather than equating one standard deviation across groups.

## Evidence and provenance

Code commit and every input/output SHA-256 saved in `output/tables/vacancies/exp024_checked/summary.json`. Snapshot `data/raw/fred/2026-10-07-four-groups/` retrieved2026-10-07:34series, metadata and observations for each. Exact industry titles, monthly frequency, NSA adjustment and level units checked. Saved992monthlygroup rows and9404state-group cells. Separate raw source-probability arithmetic reproduces all4worker groups; separate FRED source-level arithmetic reproduces all4national group totals/rates. Worker/denominator conservation, pooled rates, direct rolling averages, standardized mean0/SD1 and every source/output hash pass. Evidence in `exp024_verification.json`. Full197tests pass (exp024_tests.log); final hygiene10tests pass. Separate agent review unavailable at thread limit.

First outputs exp024_four_groups retained; numerical rows match checked redraw. Initial README-table hygiene failure and label overlap corrected and recorded. Checked output exp024_checked is active. No paid calls, forecast runs or new classifiers.

[BLS vacancy rate definition](https://www.bls.gov/news.release/jolts.t08.htm); [BLS geographic scope](https://www.bls.gov/jlt/jltfaq.htm); [FRED retail employment example](https://fred.stlouisfed.org/series/SMU01000004200000001).
