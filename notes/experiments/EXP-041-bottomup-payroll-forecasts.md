# EXP-041 — Bottom-up `Own`-only industry payroll forecasting across 2-, 4-, and 10-sector splits

**Status:** planned (Stage 1). **Purpose:** confirmatory for primary Stage 1/Stage 2 bottom-up contrasts; exploratory for finer granularity comparisons. **Date:** 2026-12-01. **Owner/reviewer:** primary agent; independent recomputation after the run.

## Question and plan

User request (2026-12-01): chose Path 2 ("2, and potentially trying a further split") and approved Stage 1 ("yes").

Motivation: EXP-040 showed that adding own-sector WARN on top of aggregate WARN (`Agg+Own` vs. `Agg`) is null, but an exploratory zero-refit check showed that **pure `Own`-only** bottom-up aggregation (`GoodsHat` → Goods + `ServicesHat` → Services, *without* `AggHat` inside the Services VAR) beat `Direct_Agg` on total private payrolls by 6.5–8.4% in 2009–17 ($p = 0.0007\text{–}0.021$), while all log-growth bottom-up models lagged `Direct_Agg` by 2–5% in 2022+. This experiment runs a clean, apples-to-apples **two-stage** test:
- **Stage 1 (local):** Forecast sector job changes in **thousands (`d_emp_j`)**—exact same units as `Direct_Agg` (`d_uspriv`) so $\sum_j \Delta E_{j,t} = \Delta E_t$ is an exact linear identity—across three non-arbitrary partitions (2-way Goods/Services, 4-way EXP-024 groups, and 10-way BLS CES private supersectors), comparing bottom-up `Macro`, `Agg`, and `Own` against `Direct_Baseline` and `Direct_Agg` (plus direct side-by-side comparison with `g_sector` log-growth).
- **Stage 2 (OSCAR random-split placebos, conditional on Stage 1):** Permute notice-level sector probability vectors across employer units within `state × year` (exact EXP-036 block permutation) and test whether real sector identity beats random splits of the same notices.

Linked decision: `DEC-034`.

### Partitions (all sum identically to `USPRIV` to 0.0 thousands and `Aggregate` WARN to ≤ 1e-6)

1. **Primary (2-way):** `Goods` (`21, 23, 31-33` → `USGOOD`) and `Services` (all other private non-ag NAICS-2 → `CES0800000001`).
2. **Secondary (4-way):** EXP-024 four groups (`Production and distribution`, `Information and business services`, `Consumer services`, `Education and health`).
3. **Further split (10-way):** All 10 exact BLS CES private supersectors:
   - `Mining and Logging` (`21` → `USMINE`)
   - `Construction` (`23` → `USCONS`)
   - `Manufacturing` (`31-33` → `MANEMP`)
   - `Trade, Transportation, and Utilities` (`22, 42, 44-45, 48-49` → `USTPU`)
   - `Information` (`51` → `USINFO`)
   - `Financial Activities` (`52, 53` → `USFIRE`)
   - `Professional and Business Services` (`54, 55, 56` → `USPBS`)
   - `Private Education and Health Services` (`61, 62` → `USEHS`)
   - `Leisure and Hospitality` (`71, 72` → `USLAH`)
   - `Other Services` (`81` → `USSERV`)

### Data, models, and targets

- **WARN:** Frozen EXP-036 manifest `data/derived/forecast_sources/exp036/sources.json` (`2026-10-29-7f7df8c`, `exp034_combined` predictions, `non_warn` universe, register coverage limits, ragged origin-by-origin state admission).
- **Macro & national SA sector CES:** Frozen `data/raw/fred/2026-10-07-exp027/fred_monthly.csv` and `data/raw/fred/2026-12-01-sector-ces/sector_ces_monthly.csv` (SHA-256 `dc046e10…02`).
- **Target form:** Primary `d_emp_j = E_{j,t} - E_{j,t-1}` (thousands of jobs, matching `Direct_Agg`'s `d_uspriv` = `USPRIV.diff()`). For each sector $j$, fit a 137-calendar-month rolling VAR(2) on `[ln_find, ln_sep, d_ln_ur, ln_uic, d_emp_j]` plus:
  - `Macro`: no WARN
  - `Agg`: `AggHatChange`
  - `Own`: `SectorHatChange_j`
  Bottom-up aggregate forecast for partition $P$ and model $m$: $\widehat{\Delta E}^{(P, m)}_{T+h} = \sum_{j \in P} \widehat{\Delta E}_{j, T+h}^{(m)}$, evaluated against realized `USPRIV.diff()` (identical across all models, including `Direct_Baseline` and `Direct_Agg` from `exp036_full`, plus a direct-in-run `Direct_Macro` and `Direct_Agg` fitted on the exact same Dec-1 `USPRIV.diff()` so 2022–26 training vintages are 100% identical!).

### Origins, horizons, and Stage 1 → Stage 2 gate rules (fixed now)

- **Origins:** 2009-01..2017-12 ($n = 108$) and 2022-04..2026-09 ($n = 51$ after 3 shutdown-missing macro origins).
- **Horizons:** Primary $h \in \{3, 6\}$; secondary $h \in \{0\text{–}9, 12\}$ reported.
- **Stage 1 pass rule (to proceed to Stage 2 OSCAR placebos):** For the primary `two_way_Own` (or `four_group_Own` / `ten_way_Own` as exploratory candidates), at $h = 3$ or $h = 6$ in 2009–17:
  1. `Own` bottom-up beats `Direct_Agg` (RMSPE ratio < 1 and two-sided DM/HLN $p < 0.05$);
  2. `Own` bottom-up beats apples-to-apples `BottomUp_Agg` (ratio < 1) and `BottomUp_Macro` (ratio < 1);
  3. 2011–17 ratio vs `Direct_Agg` < 1;
  4. 2022+ ratio vs `Direct_Agg` ≤ 1.03 (verifying `d_emp_j` removes the log-growth extrapolation lag).
- **Deliberately not run in Stage 1:** OSCAR random-split placebos (Stage 2, after Stage 1 check); ALFRED vintage replay (conditional pseudo-real-time limit).

### Planned checks (before reading accuracy)

1. Exact worker conservation for all three partitions (`2-way`, `4-way`, `10-way` each equal `Aggregate` to ≤ 1e-6 in every complete state-month cell) and exact CES additivity (`sum = USPRIV` to 0.0 thousands).
2. Unit tests for 10-way conservation, `d_emp` target no-look-ahead poisoning, and exact in-run `Direct_Agg` parity.
3. Pilot run (`--test_mode`, 4 origins): verify shapes, convergence across all 16 sector fits + `Aggregate`, VAR roots, and runtime without reading accuracy.
4. Independent recomputation of the primary bottom-up RMSPE ratios and DM/HLN statistics directly from saved error rows.

## Exact inputs and execution

Pending.

## What happened

Pending.

## Verification and interpretation

Pending.
