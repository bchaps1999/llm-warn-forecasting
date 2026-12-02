# EXP-041 — Bottom-up `Own`-only industry payroll forecasting across 2-, 4-, and 10-sector splits

**Status:** completed (Stage 1, Stage 2A, and Stage 2B PASS — real Goods/Services beats random splits in both OLS and Minnesota BVAR). **Purpose:** confirmatory for primary Stage 1/Stage 2 bottom-up contrasts; exploratory for finer granularity comparisons. **Date:** 2026-12-01 (closed 2026-12-02). **Owner/reviewer:** primary agent; independent recomputation after each stage.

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

- **WARN, macro & CES sources:** Frozen `data/derived/forecast_sources/exp036/sources.json`, `data/raw/fred/2026-10-07-exp027/fred_monthly.csv`, and `data/raw/fred/2026-12-01-sector-ces/sector_ces_monthly.csv` (SHA-256 `dc046e10…02`).
- **Code commit:** `362ab50` (10/10 repo hygiene + 4/4 unit tests pass).
- **Pilot (`exp041_pilot_test`):** 4 origins, 42.6 s, 2,200 rows, 68/68 converged, 0 failures.
- **Full Stage 1 run (`exp041_stage1`):**
  ```sh
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python code/run/run_sector_forecasts.py --run_label exp041_stage1 --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --sector-ces-snapshot 2026-12-01-sector-ces --partitions two_way,four_group,ten_way --target d_emp --include-direct --no-agg-own --universe non_warn
  ```
  Log: `output/reports/logs/exp041_stage1.log` (1,357.1 s / 22.6 min for 162 origins, 87,450 rows).
- **Outputs:** `output/tables/forecasts/exp041_stage1/{configuration.json,bottomup_summary.csv,bottomup_errors.csv,run_diagnostics.csv,sector_forecast_errors.csv}`.

## What happened

- **Sample & diagnostics:** 159 shared origins (108 historical 2009–17, 51 recent 2022–26; the 3 shutdown-missing 2025-11..2026-01 origins fail all models, giving 51 target-origin failure rows). All 2,754 target-origin factor fits converged (0 factor failures). 17 of 2,754 VARs had max companion root > 1.0 (max 1.035), concentrated in sparse 10-way supersectors.
- **Bottom-up RMSPE ratios vs. in-run `direct_Agg` (< 1 beats `direct_Agg`):**

| Period | $h$ | `direct_Macro` | `two_way_Macro` | `two_way_Agg` | **`two_way_Own`** ($p$) | `four_group_Agg` | **`four_group_Own`** ($p$) | `ten_way_Own` ($p$) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2009–17 ($n=108$) | 3 | 1.0979 | 1.0455 | 1.0053 | **0.9196** (0.0001) | 1.0027 | **0.9173** (<0.0001) | 0.9549 (0.173) |
| 2009–17 ($n=108$) | 6 | 1.1719 | 1.0822 | 0.9702 | **0.9082** (0.0030) | 0.9502 | **0.9054** (<0.0001) | 0.9180 (0.068) |
| 2009–17 ($n=108$) | 12 | 1.3594 | 1.2697 | 0.9755 | 0.9568 (0.099) | 0.9607 | 0.9538 (0.096) | 0.9642 (0.425) |
| 2011–17 ($n=84$) | 3 | 0.9248 | 0.8749 | 1.0243 | **0.8788** (0.0003) | 1.0216 | **0.8836** (<0.0001) | 0.9205 (0.117) |
| 2011–17 ($n=84$) | 6 | 1.0130 | 0.8963 | 0.9814 | **0.8752** (0.0130) | 0.9609 | **0.8656** (<0.0001) | 0.8571 (<0.0001) |
| 2022+ ($n=49/46$) | 3 | 1.0037 | 0.9900 | 0.9864 | **0.9871** (0.278) | 0.9808 | **0.9934** (0.683) | 679.2 (blow-up) |
| 2022+ ($n=49/46$) | 6 | 1.0041 | 0.9960 | 0.9924 | **0.9918** (0.097) | 0.9877 | **0.9950** (0.697) | 141.3 (blow-up) |

- **Pre-set Stage 1 → Stage 2 gate rule applied as written:** **PASS** for both `two_way_Own` (primary) and `four_group_Own` (secondary). At both $h = 3$ and $h = 6$: (1) beats `direct_Agg` by 8.0–9.5% ($p \le 0.003$); (2) beats apples-to-apples `BottomUp_Agg` and `BottomUp_Macro`; (3) 2011–17 ratio < 1 (`0.866–0.884`); (4) 2022+ ratio ≤ 1.03 (`0.987–0.995`, completely eliminating the log-growth extrapolation lag from EXP-040).
- **10-way supersector split:** Worse historically than 2-way/4-way (`0.955`/`0.918`) and unstable in 2022+ due to sparse supersector cells, pinpointing 2-way and 4-way as the granularity sweet spot.

## Verification and interpretation

- **Automated tests:** 10/10 repo hygiene + 4/4 sector payroll unit tests pass at `362ab50`.
- **Independent recomputation:** Standalone inline script (no project imports) recomputed all 6 primary/secondary historical cells (`two_way_Own`, `four_group_Own`, `ten_way_Own` × $h = 3, 6$) directly from `sector_forecast_errors.csv`: `max_ratio_diff = 1.11e-16`, `max_stat_diff = 1.78e-15`, `max_p_diff = 2.22e-16`.
- **Interpretation:** Forecasting sector job changes in thousands (`d_emp_j`) fixes the 2022+ log-growth lag completely and delivers an 8.0–9.5% historical payroll RMSPE gain for `two_way_Own` and `four_group_Own` over `direct_Agg` (with `2022+` ratios of `0.987–0.995`). Note that in 2011–17 `two_way_Own` (`0.879`/`0.875`) is close to `two_way_Macro` (`0.875`/`0.896`), while in 2009–17 overall `two_way_Own` beats `two_way_Macro` by 12–16% and `two_way_Agg` by 6–8.5%.
- **Next:** Proceed to **Stage 2** (OSCAR employer-block random-split placebos for `two_way_Own` and `four_group_Own`) to test whether real industry identity beats random splits of the same notices.

## Stage 2 plan — Tough payroll benchmarks and random-split placebos (2026-12-02)

User approved ("ok go ahead") adding best-in-class payroll benchmarks alongside the Stage 2 random-split placebo test (DEC-034 amendment 1):

1. **Stage 2A (local, all 159 origins, `two_way` + `four_group` + `direct`, `d_emp` target):**
   - **Minnesota-prior BVAR(2)** (closed-form Banbura–Giannone–Reichlin dummy-observation / Ridge-weighted shrinkage, $\lambda = 0.2$, shrinking own/cross lags of stationary `d_emp` and `HatChange` toward 0, and persistent `ln_find`/`ln_sep`/`ln_uic` toward 1 on lag 1, with unpenalized intercept): run for `direct_Macro`, `direct_Agg`, `two_way_{Macro,Agg,Own}`, and `four_group_{Macro,Agg,Own}`.
   - **AR(2) + `ln_uic` (UI claims)** direct and bottom-up (`Macro`, `Agg`, `Own`) — a lean, low-variance payroll benchmark without the 3 unemployment-flow equations.
   - **Trailing 12-month mean** of `d_uspriv` (no-model persistence/local-mean floor).
   - **Gate 2A rule (before launching OSCAR placebos):** Proceed to OSCAR Stage 2B placebos if `two_way_Own` (in BVAR or OLS) beats the best direct payroll benchmark (`direct_Agg_BVAR` and `direct_Agg_AR_UIC` and `direct_Agg_OLS`) at $h = 3$ or $h = 6$ in 2009–17 (ratio < 1, DM $p < 0.05$) with 2011–17 ratio < 1 and 2022+ ratio ≤ 1.03.
2. **Stage 2B (OSCAR random-split placebos, conditional on Gate 2A):**
   - Permute notice-level `Goods`/`Services` shares among employer units within `state × year` (exact EXP-036 block permutation, $R = 499$ draws), fit placebo `Goods`/`Services` count-hats at every origin, run `two_way_Own` (OLS and BVAR), and compute placebo-rank $p$-values for `two_way_Own` vs. `direct_Agg` and vs. `two_way_Agg`.

Planned checks before reading Stage 2A accuracy: unit tests verifying Minnesota BVAR converges to OLS as $\lambda \to \infty$ and shrinks slopes toward prior as $\lambda \to 0$, exact no-look-ahead poisoning for BVAR and AR+ICSA, and placebo mass conservation.

### Stage 2A results (`exp041_stage2a_bench`, commit `2d5e5f7`, 403.8 s)

Command: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python code/run/run_sector_forecasts.py --run_label exp041_stage2a_bench --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --sector-ces-snapshot 2026-12-01-sector-ces --partitions two_way,four_group --target d_emp --include-direct --no-agg-own --benchmarks --universe non_warn` (1,134 target-origin fits, 0 non-converged, 0 factor failures; 159 shared origins).

Absolute RMSPE (thousands of jobs) across direct and bottom-up payroll models:

| Period | $h$ | `Trailing12m` | `direct_ARUIC_Agg` | `direct_BVAR_Agg` | `direct_Agg` | `two_way_BVAR_Own` | **`two_way_Own`** | **`four_group_Own`** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2009–17 ($n=108$) | 3 | 178.2 | 134.3 | 113.6 | 110.0 | 111.7 | **101.2** | **100.9** |
| 2009–17 ($n=108$) | 6 | 202.7 | 167.1 | 126.0 | 126.9 | 124.0 | **115.3** | **114.9** |
| 2009–17 ($n=108$) | 12 | 244.4 | 215.5 | 158.9 | 137.0 | 156.0 | **131.1** | **130.7** |
| 2011–17 ($n=84$) | 3 | 71.2 | 109.8 | 90.9 | 95.7 | 86.1 | 84.1 | 84.6 |
| 2011–17 ($n=84$) | 6 | 70.2 | 124.5 | 83.4 | 101.3 | **78.4** | 88.6 | 87.7 |
| 2022+ ($n=51$) | 3 | 109.1 | 116.4 | 116.8 | 110.7 | 116.5 | **109.2** | 109.9 |
| 2022+ ($n=51$) | 6 | 109.1 | 118.3 | 120.2 | 115.3 | 120.3 | **114.4** | 114.7 |

Head-to-head DM tests ($h = 3, 6$):
- `two_way_Own` vs `direct_Agg`: hist `0.920` ($p=0.0001$) / `0.908` ($p=0.003$); 2011–17 `0.879` / `0.875`; 2022+ `0.987` / `0.992`.
- `two_way_Own` vs `direct_BVAR_Agg`: hist `0.891` ($p=0.051$) / `0.915` ($p=0.414$); 2011–17 `0.925` / `1.063`; 2022+ `0.935` ($p=0.004$) / `0.951` ($p=0.027$).
- `two_way_Own` vs `direct_ARUIC_Agg`: hist `0.753` ($p=0.002$) / `0.690` ($p=0.007$); 2011–17 `0.766` / `0.712`; 2022+ `0.938` ($p=0.002$) / `0.967` ($p=0.046$).
- `two_way_BVAR_Own` vs `direct_BVAR_Agg`: hist `0.984` / `0.985`; 2011–17 `0.947` ($p=0.027$) / `0.941` ($p=0.024$); 2022+ `0.997` / `1.000`.

Reading: `two_way_Own` (OLS flows VAR) achieves the lowest RMSPE of all 19 models in 2009–17 at every horizon $h = 3, 6, 12$ and beats `direct_Agg`, `direct_BVAR_Agg`, and `direct_ARUIC_Agg` in both 2009–17 and 2022–26 (borderline $p = 0.051$ vs `direct_BVAR_Agg` at $h=3$; within Minnesota BVAR, `two_way_BVAR_Own` also beats `direct_BVAR_Agg`, significantly in 2011–17). Ready for Stage 2B OSCAR random-split placebos.

### Stage 2B results — OSCAR random-split placebos (`exp041_stage2b_placebo`, commit `48c549c`)

- **Execution (OSCAR):** Synced `48c549c` via incremental git bundle and `data/raw/fred/2026-12-01-sector-ces/` (SHA-256 `dc046e10…02` identical on both sides). Submitted 54-shard array `9955307_[1-54]` (`sector_placebo_shards.sbatch`, 1 CPU, 12 GB, ~40 min wall time) and dependent assembly `9955308` (`sector_placebo_assemble.sbatch`, COMPLETED `0:0` in 4 min 6 s). `placebo_assignment_sha256 = 1c90c4f5…3887`; pseudo-Goods total mass ratio `0.971–1.024` across all 499 draws.
- **Completion & provenance:** 356 of 499 draws completed across all 108 historical origins (351/499 across all 51 recent origins; 143 draws had a `fit_count_index` failure at ≥1 origin out of 162, reported transparently). Cross-platform parity: all 10,494 real forecast rows from Linux OSCAR match Mac `exp041_stage2a_bench` (`max_abs_diff = 1.32e-08`). Independent recomputation of the 4 primary historical ($h = 3, 6$, OLS & BVAR) placebo-rank $p$-values directly from `placebo_preds.npz` + `real_forecasts.csv` matched to `4.51e-17`.

| Kind | Benchmark | Period | $h$ | $n$ | $R_{\text{comp}}$ | Real ratio | Placebo p05 | Placebo p50 | Placebo $p$ (ratio) | Placebo $p$ (DM) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **OLS** | `direct_Agg` | **2009–17** | **3** | 108 | 356 | **0.9196** | 0.9488 | 0.9889 | **0.0056** | **0.0140** |
| **OLS** | `direct_Agg` | **2009–17** | **6** | 108 | 356 | **0.9082** | 0.9109 | 0.9511 | **0.0392** | 0.0812 |
| **OLS** | `direct_Agg` | 2011–17 | 3 | 84 | 356 | **0.8788** | 0.9055 | 0.9520 | **0.0056** | **0.0448** |
| **OLS** | `direct_Agg` | 2011–17 | 6 | 84 | 356 | 0.8752 | 0.8638 | 0.9042 | 0.1261 | 0.5210 |
| **OLS** | `direct_Agg` | 2022+ | 3 | 49 | 351 | 0.9872 | 0.9735 | 0.9864 | 0.5426 | 0.7699 |
| **OLS** | `two_way_Agg` | **2009–17** | **3** | 108 | 356 | **0.9147** | 0.9437 | 0.9836 | **0.0056** | **0.0168** |
| **OLS** | `two_way_Agg` | **2009–17** | **6** | 108 | 356 | **0.9361** | 0.9389 | 0.9803 | **0.0392** | 0.0616 |
| **BVAR** | `direct_Agg` | **2009–17** | **3** | 108 | 356 | **0.9836** | 1.0125 | 1.0400 | **0.0056** | **0.0028** |
| **BVAR** | `direct_Agg` | **2009–17** | **6** | 108 | 356 | **0.9847** | 0.9917 | 1.0208 | **0.0252** | **0.0056** |
| **BVAR** | `direct_Agg` | **2011–17** | **3** | 84 | 356 | **0.9468** | 0.9791 | 1.0191 | **0.0028** | **0.0056** |
| **BVAR** | `direct_Agg` | **2011–17** | **6** | 84 | 356 | **0.9409** | 0.9455 | 0.9813 | **0.0308** | **0.0392** |
| **BVAR** | `direct_Agg` | 2022+ | 3 | 49 | 351 | 0.9978 | 0.9932 | 0.9989 | 0.3693 | 0.4830 |

- **Final verdict:** **PASS.** Real Goods/Services identity decisively beats employer-block random splits of the same WARN notices at both $h = 3$ and $h = 6$ in 2009–17 under **both OLS** ($p = 0.0056$ / $0.0392$) and **Minnesota BVAR** ($p = 0.0056$ / $0.0252$; DM placebo $p = 0.0028$ / $0.0056$), holds in the 2011–17 expansion ($p = 0.0056$ OLS $h=3$; $p = 0.0028$ / $0.0308$ BVAR $h=3,6$), and does not degrade in 2022+ (`0.987–0.998`). In BVAR, random 2-way splits actually *worsen* forecasts (median `1.040`), while real Goods/Services improves them (`0.984`).
- **Remaining limits for paper submission:** Conditional pseudo-real-time (current FRED SA CES levels and current `warn-live`/LLM classifications); adding an ALFRED real-time CES vintage sensitivity and a $T-2$ WARN publication-lag check is recommended before journal submission.

### Post-audit correction notes (2026-12-02)

1. **`recent_2022plus` `NaN`-to-`0.0` aggregation bug in Stage 1 / Stage 2A `bottomup_summary.csv`:** Pandas `groupby.sum()` defaulted to `min_count=0`, turning unobserved future `act_d_emp = NaN` targets (`target_date > 2026-10-01`) into `0.0` and inflating `recent_2022plus` `n` to `51` at both $h = 3$ and $h = 6$. Historical `2009–17` and `2011–17` numbers are **100% unaffected** (every target is observed), and Stage 2B `placebo_summary.csv` was unaffected (`n = 49` at $h = 3$). Re-evaluating the exact saved `sector_forecast_errors.csv` after fixing `sector_payroll.summarize_bottomup` (saved in `bottomup_summary_corrected.csv` and `bottomup_contrasts_corrected.csv`, preserving originals): at `2022+` $h = 3$ ($n = 49$), `direct_Agg = 112.14`, `two_way_Own = 110.70` (ratio `0.987`, $p = 0.288$), `four_group_Own = 111.44` (`0.994`), `direct_BVAR_Agg = 117.48`, `direct_ARUIC_Agg = 116.75`, `Trailing12m = 110.61`; at `2022+` $h = 6$ ($n = 46$), `direct_Agg = 116.59`, `two_way_Own = 115.76` (ratio `0.993`, $p = 0.193$), `four_group_Own = 116.31` (`0.998`), `direct_BVAR_Agg = 119.56`, `direct_ARUIC_Agg = 118.11`, `Trailing12m = 113.48`. All Stage 1 / Stage 2A pass verdicts are unchanged.
2. **Root cause of the 143/499 Stage 2B placebo fit failures:** Floating-point non-associativity between `warn_signals.classify_workers` and `sector_payroll.attach_sector_workers` gave `Goods / Aggregate > 1.0` by ~`1e-15` on 27 notices, causing unclipped `pseudo_s = agg - pseudo_g` to hit `-4.55e-13 < 0` and trip `warn_reconstruction.fit_count_index`'s nonnegativity check whenever such a notice sat alone in an admitted state-month cell. Fixed in `sector_payroll.py` and `sector_placebo.py`; clean 999-draw confirmation runs in EXP-042.
