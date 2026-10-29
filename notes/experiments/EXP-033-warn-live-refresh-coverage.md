# EXP-033 — Refreshed warn-live snapshot and coverage map

**Status:** completed. **Purpose:** exploratory (ingest and descriptive coverage). **Date:** 2026-10-29. **Owner/reviewer:** primary agent; recount checked against the register's own coverage record.

## Question and plan

User request (2026-10-29): "pull in the latest warn-live data first and take a look at the coverage map. Then re-run the industry classification as needed. with the latest data, we can then assemble headline series, T/NT split, and closure/layoff split (if possible)." This note covers the first step only: freeze the newest warn-live export, compare it with the 2026-10-06 classification input, and map coverage by state and year. Classification (EXP-034) and series (EXP-035) have their own notes.

Source: remote `origin/main` of the user's warn-live project (`git@github.com:bchaps1999/warn-notice-register.git`), commit `7f7df8c` "Daily scrape 2026-10-29" (v1.9.1 release of 2026-10-22 plus daily collections through 2026-10-29). The local warn-live checkout has diverged (2 local commits ahead, 7 behind), so files were read with `git show origin/main:<path>` without changing that checkout.

Coverage map (descriptive, no forecasting use):
- Unit: state × calendar year, dated by `notification_reference_date` (first present of notice, letter and agency dates; the register's own convention), with an effective-date sensitivity.
- Panels: headline notices (blank `headline_excluded`) and their reported workers; the register's `known_source_gap` flag; share of notices with a closure/mass-layoff label (`layoff_type` not `unknown`), which gates the closure/layoff split in EXP-035.
- Figure: state × year heatmaps (notices; type-flag share), with known source gaps marked; table of the same cells.

Planned checks before looking at the map:
1. SHA-256 and row counts of every frozen file; required columns present; `dedupe_key` unique.
2. Every 2026-10-06 key still present; counts of new keys by state and year; field-level change counts for retained keys (identifies notices whose classifier evidence may have changed).
3. Dates parse; undated and future-dated counts kept separate; missing worker counts kept separate from zeros.
4. State-year notice counts recomputed independently from the raw export and compared with the register's `coverage/state_year.csv` `observed_notices` and `headline_entries` on the matching date axis (exact agreement expected; any difference reported, not fixed).
5. An empty cell means no admitted notice, not a verified zero; the map says so.

## Exact inputs and execution

- Source snapshot: `data/raw/warn_live/2026-10-29-7f7df8c/` (export, source observations, notice links, coverage record, states registry, v1.9.1 release manifest and notes, admission policy, README; `SHA256SUMS`). Export SHA-256 `e64c1a18c568201e0cc7e70c9d89a2fcc180327f8567c4315369c9cbb0a2db12`, 96,456 parsed rows, 91 columns. Retrieved 2026-10-29.
- Code revision: `835e82b` (clean for the script and library paths it uses).
- Command: `MPLBACKEND=Agg MPLCONFIGDIR=/private/tmp/warn-mpl .venv/bin/python code/explore/map_warn_coverage.py --snapshot 2026-10-29-7f7df8c --table-output output/tables/coverage/exp033 --figure-output output/figures/coverage/exp033 > output/reports/logs/exp033_coverage.log 2>&1` (exit 0; a scratch smoke run beforehand checked only that it ran and its counts).
- Outputs: `output/figures/coverage/exp033/`, `output/tables/coverage/exp033/`.

## What happened

Pre-registration profile (ingest checks 1–2 only, before the map): 96,456 rows, no duplicate keys, all 88,305 earlier keys retained, 8,151 new keys (largest: SC 1,650, PA 1,550, MN 897, MS 790, MD 562, IN 547, VA 540, CT 401, MO 385, WV 312), mostly 1999–2020 archive rows plus 193 dated 2026. No columns dropped; 18 added. For retained keys, `employer_name`, `location` and `industry` are unchanged; `source_details` differs for 87,534 rows, `notification_reference_date` for 3,725, `notice_date` 92, `employees_affected` 11, `layoff_type` 1. `layoff_type`: 25,213 closure, 26,280 mass layoff, 44,963 unknown; about 22 states label at least 88% of notices, about 25 label none.

Run: all 14 snapshot files match `SHA256SUMS`. 96,456 rows, no duplicate keys, 92,678 headline rows. Undated: 16,361 on the notification-reference axis, 10,775 on the effective axis (kept, not mapped). 1,855 headline rows lack a worker count (kept separate from zeros). 75 state-years carry the register's `known_source_gap` flag.

Coverage (notification-reference axis, `output/figures/coverage/exp033/coverage_map.png`): IL and OR run from 1990; most states enter between 1997 and 2010; CA enters 2014 on this axis. Visible holes: SC 2006–2020, MN 2013–2020, MI 2025–26, PA 2025–26, WV 2021+ (flagged gaps), GA before 2023 and TN before 2012 (flagged gaps).

Closure/mass-layoff labels: about 20 states label nearly all headline notices (IL, OR, WI, AL, KY, IN, MD, VA, WA, IA, MO, MS, RI, PA, WV, NC, DC, NV, CA from 2014, SC, MN after 2020); CT, NY, CO and AK label part of their notices; FL, TX, KS, OH, NJ, LA, AZ, UT, ID, NE, NM, ND, MT, ME, MA, SD, VT, DE and GA label none or almost none. States with headline notices in every year and at least 90% labelled in every year: 6 for 2006–2025 (AL, IA, IL, MD, WA, WI), 9 for 2010–2025 (adding IN, KY, MS), 11 for 2015–2025 (adding CA, NC). Among labelled headline notices 48.3% are closures. A closure/layoff split is therefore possible only on a labelled-state subpanel; the 90% every-year rule above is a screen, not yet the adopted rule (see EXP-035).

## Verification and interpretation

- Check 1 (hashes, rows, keys): passed.
- Check 2 (old keys retained, new keys, field changes): passed; recorded above.
- Check 3 (dates and missing workers kept separate): passed; counts above.
- Check 4 (independent recount): the script's state-year counts were compared with the register's own `coverage/state_year.csv` on the notification-reference and effective axes: 4,368 cells, 0 notice-count and 0 headline-count mismatches. The recount and the register share the export, so this verifies arithmetic and date-axis handling, not source completeness.
- Limits: the register assesses completeness as `unknown` for almost all state-years; an empty or low cell is not a verified zero. Label presence describes source fields, not label accuracy.

Next: EXP-034 (classify the new notices) and EXP-035 (series and charts).
