# EXP-022 — Sector layoffs and vacancy comparisons

**Status:** planned. **Purpose:** exploratory. **Date:** 2026-10-07.

## Question and plan

User requests plots of sector layoff signals and vacancy signals for the same states. Establish whether public monthly vacancy data exist jointly by state and industry before constructing any comparisons. Do not assign national industry vacancies to states as if observed locally. BLS JOLTS FAQ confirms state/regional data only at total nonfarm. Investigate NLx public aggregates; if unavailable, obtain user preference for clearly labelled industry/national comparison or state/aggregate comparison.

If a fallback is selected, use frozen EXP-020 WARN state masks and employment denominators; document geographic/industry scope. Preserve vacancy downloads as dated immutable sources and hashes. Plot raw normalized rates and standardized comparisons separately, no log1p or causal claims. Monthly calendar or rolling averaging must be explicit; use common overlap for standardization. Check unique dates, missingness, mapping, matched employment, source hashes and plotted rows; retain full monthly output. No paid calls or forecasting refit.

## Source availability

BLS: https://www.bls.gov/jlt/jltfaq.htm (regional/state estimates only total nonfarm). NLx paper: https://arxiv.org/html/2510.01470v1 (aggregate data can be made available upon publication); hub access page requires data request for underlying files. Investigating downloadable aggregates before adopting a fallback.

## Selected implementation

User selected national JOLTS industry plots as the fallback, explicitly labelled geography mismatch. Use10NSA monthly JOLTS openings rates, ten matching CES sectors, both frozen WARN panels. Pool WARN worker counts and matched employment within each month; retain observed state counts. Show unlogged rates for manufacturing and12-month trailing averages standardized on common overlap for all sectors. Full12consecutive months required, missing months unfilled; no shock interpretation or log ratios. FRED metadata verifies title/frequency/rate/NSA; source mappings in code. Industry data are national, never imputed into states.

Planned command: `MPLCONFIGDIR=/private/tmp/warn-mpl .venv/bin/python code/explore/plot_sector_vacancies.py --signals output/tables/signals/exp020_worker_complete --snapshot data/raw/fred/2026-10-07-jolts --output output/tables/vacancies/exp022_national --figures output/figures/vacancies/exp022_national --fetch`. Save code before fetching.

## First run correction

First run at39f4a53 exited0, but subsequent source-title review found JTU5200JOR covers Finance and Insurance rather than all Financial Activities. First outputs exp022_national retained as superseded and must not be used for financial comparisons. Correct series is JTU510099JOR (https://fred.stlouisfed.org/series/JTU510099JOR). Tighten validation to require exact industry titles for every series. Rerun into exp022_checked with new2026-10-07-jolts-checked source directory; other arguments unchanged.

## Completed checked run

At92d49269f439c13221727f266ef1e0cc3f1e9ecb, ran:

```sh
MPLCONFIGDIR=/private/tmp/warn-mpl .venv/bin/python code/explore/plot_sector_vacancies.py --signals output/tables/signals/exp020_worker_complete --snapshot data/raw/fred/2026-10-07-jolts-checked --output output/tables/vacancies/exp022_checked --figures output/figures/vacancies/exp022_checked --fetch
```

Exit0. Log `output/reports/logs/exp022_checked.log`. Ten series,20sector-panel comparisons,3880monthly rows; long248months/237smoothed overlap; modern140months/129overlap. No forecasting origins or horizons; descriptive current-vintage retrieval. Metadata title checks, saved WARN hash, duplicate/month checks pass. Separate arithmetic reproduces worker/employment pooling, source vacancy rows, direct12-month averages, standardization mean0/SD1; all input/output hashes pass (`output/reports/vacancies/exp022_verification.json`). Both industry panels and manufacturing plots inspected. Repository hygiene10tests pass. No independent agent reviewer available at thread limit.

Source manifest records both snapshots including superseded first mapping. Report `output/reports/vacancies/exp022_results.md`; plots and monthly rows under exp022_checked. Findings are visual regime contrasts, not estimated unemployment effects. National geography, changing WARN masks, rolling smoothing, private scope and current-vintage limitations retained. Next: test vacancy interaction using real-time monthly measures, or obtain long state-industry vacancy data for a matched geographic design.
