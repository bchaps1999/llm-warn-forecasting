# EXP-022 — WARN industry layoffs and national vacancies

User selected national industry JOLTS as the fallback to unavailable joint state-industry vacancy data. These plots compare the same industries, with explicitly different geography. WARN rates use the frozen12-state long panel (2006–August2026) and28-state modern panel (2015–August2026). No new factors or paid classification calls.

## Plots and scale

`output/figures/vacancies/exp022_checked/manufacturing_rates.png` shows unlogged WARN workers per10,000 matched employees, national manufacturing job openings as a percentage of employment plus openings, and observed WARN state counts. Faint lines are monthly NSA rates; bold lines are12-month trailing averages. Separate axes preserve distinct units.

`long_sector_overlays.png` and `modern_sector_overlays.png` compare ten CES/JOLTS industries. Both series use12-month trailing averages requiring12consecutive nonmissing months, standardized separately using their common overlap (population SD). Zero is each series’ own overlap mean, not zero layoffs or vacancies. Long overlaps237months; modern129months. Full monthly rows and normalization parameters are saved in the corresponding tables folder. WARN values pool workers and matched employment over the same observed states each month; the active set can change. Missing cells are never filled as zeros by this plotting stage. Rates follow existing archive completeness assumptions.

## Descriptive reading

Manufacturing illustrates the proposed mechanism:2008–2009 features high WARN layoffs and low national vacancies, whereas the2021–2022 hiring boom features high vacancies and relatively low layoffs. Recent information-sector layoffs also coexist with weakening national information-sector vacancies. This is visual descriptive evidence, not a test that vacancies moderate unemployment effects. Twelve-month averaging spreads short-lived spikes across a year and delays turning points. A formal interaction test should use a timely, seasonally treated monthly series and real-time information, not these smoothed/full-overlap standardizations.

Vacancy rates measure a stock at month-end, while WARN uses notification-reference-month displacement counts. Neither is a direct worker reemployment outcome. The national vacancy series cannot establish hiring capacity in the WARN states or within particular commuting zones and occupations. Private industry vacancy/CES scope does not verify private ownership of every WARN establishment.

## Sources and verification

BLS JOLTS via FRED, retrieved2026-10-07, all ten series metadata/observations stored in `data/raw/fred/2026-10-07-jolts-checked/`. Industry titles, rate units, monthly frequency and NSA adjustment validated exactly. Source/plot/table hashes and full code commit are in `output/tables/vacancies/exp022_checked/summary.json`. Separate source-row arithmetic checked all20sector-panel comparisons, pooling, vacancy values, direct12-month averages and standardization; all hashes pass. Repository hygiene10tests pass. No forecasting or classifier code changed. Separate agent review unavailable at the thread limit.

First run `exp022_national` is preserved as superseded: its Financial Activities vacancy column mistakenly used narrower Finance and Insurance. Checked run corrects it to JTU510099JOR and rejects mismatched industry titles.

Sources: [BLS geography FAQ](https://www.bls.gov/jlt/jltfaq.htm), [BLS rate definitions](https://www.bls.gov/news.release/jolts.t08.htm), [FRED financial activities](https://fred.stlouisfed.org/series/JTU510099JOR). All series links are in saved summary.json. An explored alternative, Opportunity Insights/Lightcast, restricts state-by-supersector public history to the latest6months; not used. NLx aggregate research data availability did not supply an immediately downloadable long joint panel; not used.
