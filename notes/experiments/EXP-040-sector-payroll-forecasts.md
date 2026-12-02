# EXP-040 — Do industry WARN factors improve sector-specific CES payroll forecasts (Gate 1)?

**Status:** planned. **Purpose:** confirmatory for the primary Gate 1 contrasts; exploratory for the four-group partition and secondary horizons. **Date:** 2026-12-01. **Owner/reviewer:** primary agent; independent recomputation after the run.

## Question and plan

User request (2026-12-01): "What about industry factor to predict industry CES, and then aggregating?", followed by approval of the two-gate plan ("yeah god ahead"; partition choice "up to you").

Motivation: cross-decade reallocation from goods to services causes fixed sector-level WARN factors to have a drifting elasticity to *aggregate* unemployment and payrolls (and EXP-021 showed ~76% of the tradable WARN drop was within-sector intensity). Bottom-up forecasting solves the employment-share reallocation problem cleanly—each sector's payroll growth is forecast with its own WARN factor, then aggregated using known $T-1$ CES employment weights—but only makes sense if sector-$j$'s WARN factor carries genuine own-sector predictive signal beyond the aggregate WARN factor. This experiment runs **Gate 1** (own-sector payroll forecasting); **Gate 2** (bottom-up aggregation vs. direct aggregate `Agg` plus random-split placebos) runs only if Gate 1 passes.

Linked decision: `DEC-033`.

### Partitions

1. **Primary (2-way): Goods vs. Private Services** (exact BLS CES private partition):
   - `Goods`: NAICS `21, 23, 31-33` (Mining & Logging, Construction, Manufacturing) → national SA CES `USGOOD` (`CES0600000001`).
   - `Services`: NAICS `22, 42, 44-45, 48-49, 51, 52, 53, 54, 55, 56, 61, 62, 71, 72, 81` (all other private non-agriculture NAICS-2) → national SA CES `CES0800000001` (Private Service-Providing, checked against `USPRIV - USGOOD`).
2. **Secondary (4-way, exploratory): EXP-024 four groups**:
   - `Production and distribution` (`21, 22, 23, 31-33, 42, 48-49`) → `USMINE + USCONS + MANEMP + USTPU - USTRADE`.
   - `Information and business services` (`51, 52, 53, 54, 55, 56`) → `USINFO + USFIRE + USPBS`.
   - `Consumer services` (`44-45, 71, 72, 81`) → `USTRADE + USLAH + USSERV`.
   - `Education and health` (`61, 62`) → `USEHS`.

### Data

- **WARN:** Frozen EXP-036 source manifest `data/derived/forecast_sources/exp036/sources.json` (`2026-10-29-7f7df8c` warn-live snapshot, `exp034_combined` predictions, `non_warn` universe, register coverage limits, ragged origin-by-origin state admission).
- **Macro controls:** Frozen `data/raw/fred/2026-10-07-exp027/fred_monthly.csv` (`UNRATE`, `UEMPLT5`, `CLF16OV`, `ICSA`, `USPRIV`).
- **National SA sector CES payrolls:** New dated immutable FRED snapshot `data/raw/fred/2026-12-01-sector-ces/` containing monthly SA levels (Thousands of Persons, 1990–2026) for `USPRIV`, `USGOOD`, `CES0800000001`, `USMINE`, `USCONS`, `MANEMP`, `USTPU`, `USTRADE`, `USINFO`, `USFIRE`, `USPBS`, `USEHS`, `USLAH`, `USSERV`, with exact metadata checks and additivity verification (`USGOOD + CES0800000001 ≈ USPRIV` and `sum(4 groups) ≈ USPRIV`).

### Features and models (fitted at every origin $T$ on data through $T-1$, COVID 2020–21 masked)

- `AggHatChange`: first difference of the EXP-036 aggregate count-hat (`fit_count_index` on admitted-state expected CES-private workers, anchored to raw pooled total).
- `SectorHatChange_j`: first difference of the origin-fitted count-hat for sector $j$ (`fit_count_index` on admitted-state expected sector-$j$ workers, same admitted states and cell masks, anchored to sector-$j$ raw pooled total).
- Target for sector $j$: monthly log employment growth $g_{j,t} = 100 \cdot \Delta \ln E_{j,t}$ (percent per month, scale-invariant across decades; we also record implied thousands change $E_{j, T-1}(\exp(\hat{g}_{j, T+h}/100) - \dots)$ for audit/Gate 2 readiness).
- For each sector $j$, fit a 137-calendar-month rolling VAR(2) (matching EXP-036/EXP-039; COVID rows 2020-01..2022-03 dropped from VAR design) on `[ln_find, ln_sep, d_ln_ur, ln_uic, g_j]` plus:
  - `Macro`: no WARN (floor)
  - `Agg`: `AggHatChange` (primary benchmark — common aggregate WARN signal)
  - `Own`: `SectorHatChange_j` (non-nested head-to-head check vs. `Agg`)
  - `Agg+Own`: `AggHatChange`, `SectorHatChange_j` (nested in `Agg` — **primary Gate 1 contrast**)

### Origins, horizons, and Gate 1 decision rules (fixed now)

- **Origins:** Identical to EXP-036: historical 2009-01..2017-12 ($n = 108$) and recent 2022-04..2026-09 ($n = 51$ after the 3 shutdown-missing FRED origins 2025-11..2026-01), shared across all four models within each sector.
- **Horizons:** Primary $h \in \{3, 6\}$ months; secondary $h \in \{0\text{–}9, 12\}$ reported.
- **Primary contrasts (4 cells):** 2 primary sectors (`Goods`, `Services`) × 2 primary horizons ($h = 3, 6$), comparing `Agg+Own` against nested `Agg` on monthly log payroll growth $g_{j, T+h}$ over historical origins (2009–17).
- **Gate 1 pass rule:** Gate 1 passes for a primary sector if, at $h = 3$ or $h = 6$, all hold:
  1. Historical RMSPE ratio (`Agg+Own / Agg`) < 1;
  2. One-sided Clark–West $p < 0.05$ after Holm adjustment across the 4 primary cells (Bartlett HAC lags = $h$);
  3. 2011–17 subsample RMSPE ratio < 1 (not confined to 2009–10);
  4. 2022+ recent-period RMSPE ratio ≤ 1.05.
  (Passing 1, 3, and 4 with unadjusted CW $p < 0.05$ only is labelled "suggestive".)
- **What is deliberately not run now:** Gate 2 bottom-up aggregation and OSCAR random-split placebos (wait for Gate 1); ALFRED vintage replay (current FRED SA CES levels are conditional pseudo-real-time, stated as a limit).

### Planned checks (before reading forecast accuracy)

1. FRED metadata & additivity: every series is Monthly, SA, Thousands of Persons; `USGOOD + CES0800000001` and `sum(4 groups)` match `USPRIV` within BLS SA rounding tolerance.
2. Conservation: expected `Goods + Services == Aggregate` and `sum(4 groups) == Aggregate` in every complete state-month cell.
3. No look-ahead: unit test where a synthetic notice or CES observation at or after $T$ changes no feature or VAR input at origin $T$.
4. Exact nesting & identical VAR training rows for `Agg` vs `Agg+Own`; `AggHat` matches EXP-036.
5. Convergence, informative state counts, zero-cell counts, and VAR max companion root per sector and origin.
6. Pilot run (`--test_mode`, 4 origins): verify shapes, runtimes, convergence and memory without reading accuracy numbers.
7. Independent recomputation of the 4 primary Gate 1 RMSPE ratios, Clark–West statistics, and Holm $p$-values from saved error rows.

## Exact inputs and execution

Pending.

## What happened

Pending.

## Verification and interpretation

Pending.
