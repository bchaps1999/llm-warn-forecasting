# EXP-040 — Do industry WARN factors improve sector-specific CES payroll forecasts (Gate 1)?

**Status:** completed (Gate 1 stop — primary null). **Purpose:** confirmatory for the primary Gate 1 contrasts; exploratory for the four-group partition and secondary horizons. **Date:** 2026-12-01. **Owner/reviewer:** primary agent; independent recomputation after the run.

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

- **WARN & macro sources:** Frozen EXP-036 manifest `data/derived/forecast_sources/exp036/sources.json` (`2026-10-29-7f7df8c`, `exp034_combined` predictions, `non_warn` universe) and frozen macro snapshot `data/raw/fred/2026-10-07-exp027/fred_monthly.csv`.
- **National SA sector CES snapshot:** `data/raw/fred/2026-12-01-sector-ces/sector_ces_monthly.csv` (SHA-256 `dc046e1093a1fa90f8139540ec1907df8f10b19bfe432c42c1512ea2b7656902`), fetched via `.venv/bin/python code/build/get_sector_ces.py --snapshot 2026-12-01-sector-ces`: 14 monthly SA FRED series (1990-01 to 2026-10, 442 months), exact additivity verified (`max_abs_gap_2way_thousands = 0.0`, `max_abs_gap_4way_thousands = 0.0`).
- **Code commits:** `fbe1495` (forecast execution; all 162 origin checkpoints computed and saved); `b64481d` (1-line fix `forecast_tests.diebold_mariano` → `forecast_tests.dm_hln` in `sector_payroll.py` for non-nested `Own_vs_Agg` summary assembly; zero changes to factor fitting or VAR forecasting).
- **Pilot (`fbe1495`):** `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python code/run/run_sector_forecasts.py --run_label exp040_pilot_test --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --sector-ces-snapshot 2026-12-01-sector-ces --universe non_warn --test_mode` (log `output/reports/logs/exp040_pilot_test.log`): 4 origins, 41.4 s, 1,056 rows, 24/24 converged, zero failures.
- **Full run (`fbe1495`, assembled at `b64481d` via `--resume`):**
  ```sh
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python code/run/run_sector_forecasts.py --run_label exp040_gate1 --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --sector-ces-snapshot 2026-12-01-sector-ces --universe non_warn
  ```
  Logs: `output/reports/logs/exp040_gate1.log` (873.0 s for 162 origins), `output/reports/logs/exp040_gate1_resume.log` (0.2 s assembly).
- **Outputs:** `output/tables/forecasts/exp040_gate1/{configuration.json,gate1_primary.csv,gate1_all_contrasts.csv,run_diagnostics.csv,sector_forecast_errors.csv}`.

## What happened

- **Sample & diagnostics:** 162 origins requested; 159 origins produced forecasts across all 6 sectors and 4 models (41,976 rows; 108 historical 2009–17, 51 recent 2022–26; the same 3 federal-shutdown origins 2025-11..2026-01 fail all models due to missing 2025-10 macro inputs in `2026-10-07-exp027`, giving 18 sector-origin model-failure rows). All 972 sector-origin factor fits converged (0 factor failures). Only 3 of 972 sector-origin VARs had max companion root > 1.0 (max 1.016).
- **Primary Gate 1 table (`Agg+Own` vs. nested `Agg`, historical 2009–17, $n = 108$):**

| Sector | $h$ | `Agg` RMSPE | `Agg+Own` RMSPE | Ratio (hist) | CW stat | CW $p$ | Holm $p$ | Ratio 2011–17 | Ratio 2022+ | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Goods | 3 | 0.2337 | 0.2336 | 0.9996 | 0.63 | 0.266 | 0.797 | 1.0006 | 1.0233 | null |
| Goods | 6 | 0.2803 | 0.2747 | 0.9800 | 1.26 | 0.104 | 0.417 | 1.0086 | 1.0200 | null |
| Services | 3 | 0.0847 | 0.0853 | 1.0071 | −0.34 | 0.634 | 0.981 | 0.9985 | 0.9862 | null |
| Services | 6 | 0.0903 | 0.0906 | 1.0037 | 0.02 | 0.491 | 0.981 | 1.0076 | 0.9963 | null |

- **Pre-set Gate 1 rule applied as written:** **Stop (null).** None of the 4 primary cells passes or is even suggestive. Gate 2 (bottom-up aggregation + OSCAR placebos) is not triggered.
- **Exploratory findings (secondary contrasts & four groups, no confirmatory claims):**
  - *Where WARN predicts sector payrolls (`Agg_vs_Macro` / `Own_vs_Macro`, 2009–17):* Goods payrolls show large historical gains from both `Agg` (`0.896` at $h=3$, `0.795` at $h=6$, CW $p \approx 0.06$) and `Own` (`0.897` / `0.781`, CW $p = 0.053$ / `0.038`), concentrated in 2009–10. `Production and distribution` (`0.895` / `0.799` for `Agg`; `0.847` / `0.767` for `Own`) and `Information and business services` (`0.928` / `0.842` for `Agg`; `0.901` / `0.858` for `Own`, CW $p = 0.008$ / `0.015`) also show strong historical gains. `Consumer services` and `Education and health` show no WARN gain over `Macro` (`1.002–1.113`).
  - *Important Services nuance (`Own_vs_Agg`, non-nested):* For `Services`, `Agg` actually *worsens* forecasts relative to `Macro` in 2011–17 (`1.148` at $h=3$, `1.134` at $h=6$), whereas `Own` (`ServicesHat` alone) beats `Macro` historically (`0.927` / `0.917`, CW $p = 0.060$ / `0.085`), beats `Agg` head-to-head (`Own_vs_Agg` = `0.921` at $h=3$, `0.857` in 2011–17 with DM $p = 0.030$), and edges out `Macro` in 2022+ (`0.985` / `0.987`, CW $p = 0.014$ at $h=6$). Adding `ServicesHat` *on top of* `AggHat` (`Agg+Own`) failed because keeping `AggHat` inside the Services equation retained the noisy Goods/2009 shock variance.
  - *Four-group `Agg+Own` vs `Agg` (exploratory):* `Information and business services` improves slightly (`0.975` at $h=3$, `0.983` at $h=6$, unadjusted CW $p = 0.038$ / `0.048`, 2011–17 `0.968` / `0.990`, 2022+ `1.004` / `0.998`), and `Production and distribution` shows `0.971` / `0.974` (CW $p = 0.085$).

## Verification and interpretation

- **Automated tests:** 10/10 repo hygiene tests (`code/tests/repo/test_repo_hygiene.py`) and 4/4 sector payroll unit tests (`code/tests/lib/test_sector_payroll.py`, including Goods/Services conservation, future macro/CES poisoning no-look-ahead, future-panel guard, and Holm adjustment) pass at `b64481d`.
- **Independent recomputation:** Standalone inline script (no project imports) recomputed all 4 primary Gate 1 RMSPE ratios, calendar-gap Bartlett HAC Clark–West statistics, and $p$-values directly from `sector_forecast_errors.csv`: `max_ratio_diff = 3.33e-16`, `max_stat_diff = 4.76e-15`, `max_p_diff = 1.89e-15`.
- **Interpretation:** Under the pre-registered Gate 1 rule (`Agg+Own` nested in `Agg`), adding own-sector WARN-hat on top of the aggregate WARN-hat does not improve Goods or Services payroll forecasts. However, the non-nested `Own_vs_Agg` diagnostic reveals an asymmetric mechanism: Goods WARN and Aggregate WARN are nearly interchangeable (both driven by the 2009–10 goods shock), while Services payrolls are hurt by `AggHat` in 2011–17 and better served by `ServicesHat` *instead of* `AggHat`.
- **Limits:** Conditional pseudo-real-time (current FRED SA CES levels, current WARN archives/classifications, no ALFRED vintage replay); no placebo distribution run (stopped at Gate 1).
- **Next:** Gate 2 is not run automatically per DEC-033. If pursued later, a revised design would test *pure* `Own_j`-only bottom-up aggregation (without `AggHat` inside the Services equation) against direct `Agg` with random-split placebos.

## Exploratory addendum — Zero-refit bottom-up aggregation check (2026-12-01)

User asked ("any reason to think that bottom up could still work" → "yes") to check the implied bottom-up aggregate payroll forecasts (`sum_j pred_d_emp`) already saved in `exp040_gate1/sector_forecast_errors.csv` against `exp036_full`'s direct `Baseline` and `CountHat_Change` (`Direct_Agg`), all evaluated against the exact same realized `2026-12-01` `USPRIV.diff()` (0.0 vintage difference in 2009–17; up to 53k in 2022–26). **Exploratory, no refits, no placebos.**

RMSPE ratios relative to `Direct_Agg` (`CountHat_Change` from `exp036_full`):

| Period | $h$ | $n$ | `Direct_Baseline` | `two_way_Macro` | `two_way_Agg` | `two_way_Own` | `four_group_Own` | `two_way_Own` DM $p$ (2-sided) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2009–17 | 3 | 108 | 1.0979 | 1.0517 | 1.0351 | **0.9346** | **0.9481** | 0.0007 |
| 2009–17 | 6 | 108 | 1.1719 | 1.0772 | 0.9934 | **0.9157** | **0.9202** | 0.0210 |
| 2009–17 | 12 | 108 | 1.3594 | 1.2454 | 0.9637 | **0.9413** | **0.9336** | 0.0862 |
| 2011–17 | 3 | 84 | 0.9248 | 0.8917 | 1.0680 | 0.9000 | 0.9275 | 0.0013 |
| 2011–17 | 6 | 84 | 1.0130 | 0.9042 | 1.0280 | 0.8928 | 0.8986 | 0.0252 |
| 2022+ | 3 | 49 | 1.0036 | 1.0244 | 1.0207 | 1.0209 | 1.0312 | 0.2037 |
| 2022+ | 6 | 46 | 1.0057 | 1.0457 | 1.0395 | 1.0407 | 1.0573 | 0.0202 (worse) |

Reading:
1. **Historically (2009–17), `two_way_Own` beats `Direct_Agg` by 6.5% at $h=3$ ($p=0.0007$) and 8.4% at $h=6$ ($p=0.021$), AND beats `two_way_Agg` by 8–10% and `two_way_Macro` by 11–15%** (`four_group_Own` is very similar). That confirms the Services `AggHat`-contamination mechanism directly in aggregate payrolls.
2. **Two key caveats:** (a) in `2011–17`, `two_way_Own` (`0.900` / `0.893`) beats `Direct_Agg` by ~10%, but it is essentially **tied with `two_way_Macro`** (`0.892` / `0.904`)—the gain in 2011–17 comes from avoiding `AggHat`'s drag on Services plus log-growth scaling, while the WARN-vs-Macro gain sits in 2009–10; (b) in `2022+`, **all** bottom-up log-growth models (`Macro`, `Agg`, `Own`) are 2–6% *worse* than `Direct_Agg` (with `two_way_Own` ≈ `two_way_Macro`), so the gain does not carry into the post-2022 period.
