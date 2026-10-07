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
