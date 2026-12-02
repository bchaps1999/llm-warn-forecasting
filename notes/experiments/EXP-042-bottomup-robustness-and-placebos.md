# EXP-042 — Confirmatory checks for bottom-up Goods/Services payroll forecasting: 999-draw placebos, Goods/Services accuracy, $T-2$ lag, and ALFRED vintages

**Status:** completed (all four checks PASS). **Purpose:** confirmatory for all four submission-readiness checks of the EXP-041 headline result. **Date:** 2026-12-02. **Owner/reviewer:** primary agent; standalone independent recomputation from saved raw per-notice / per-origin files completed on 2026-12-02.

## Question and plan

User request (2026-12-02): confirmed all four Phase 2 checks ("4. yes") following the codebase cleanup (`954663a`) and bug fixes / DFM optimization (`d292ebb`). Linked decision: `DEC-035`.

EXP-041 showed that pure `Own`-only bottom-up payroll aggregation (`two_way_Own` Goods/Services in thousands `d_emp_j`, and `four_group_Own`) beats `direct_Agg`, Minnesota BVAR, `AR+ICSA`, `Trailing12m`, and 356 complete random-split placebos in both OLS and BVAR. Four checks remain before revising `paper/final-paper.tex` around this headline result:

### Check A — Goods/Services K&L benchmark classification accuracy (offline)

- **Input:** Frozen `output/reports/classification/exp018_full_scores.json` (`n = 1,152` K&L-matched notices, 831 employer groups; zero paid calls, zero model reruns).
- **Output:** `output/reports/classification/exp042_goods_services_scores.json` reporting hard notice- and worker-weighted accuracy, confusion matrix, predicted vs. actual Goods shares, proper scores (Brier, clipped log loss), and 2,000-replicate employer-group bootstrap intervals (seed `EXP-018`) under both:
  1. **All 1,152 matched notices** (NAICS 11 grouped with Goods, NAICS 92 grouped with Services — exact analogue of EXP-018's T/NT table);
  2. **Strict private-CES scope** (`n = 1,141`, excluding the 11 K&L NAICS-11 notices, matching the forecasting universe).
  Also report the same metrics for the **4-group** partition (`Production and distribution`, `Information and business services`, `Consumer services`, `Education and health`).

### Check B — Clean 999-draw employer-block random-split placebos (`two_way` primary, `four_group` secondary)

- **Motivation:** EXP-041 Stage 2B lost 143/499 draws solely to a floating-point `-4.55e-13` bug in `sector_placebo.py` (fixed at `d292ebb`), leaving $R_{\text{comp}} = 356$. With the bug fixed and `dfm_em.py` algebraically optimized (`<= 1e-12` parity, ~30–100× speedup), re-run at $R = 999$ draws (matching EXP-036's resolution) for `two_way` (primary) and `four_group` (secondary).
- **Inputs:** Frozen `data/derived/forecast_sources/exp036/sources.json`, `2026-10-07-exp027` macro, `2026-12-01-sector-ces`, `--placebo-draws 999 --placebo-seed 41`.
- **Outputs:** `output/tables/forecasts/exp042_placebo_twoway_999/` and `output/tables/forecasts/exp042_placebo_fourgroup_999/`.
- **Pre-committed pass rule (primary `two_way`):**
  1. Completion rate $\ge 99\%$ ($R_{\text{comp}} \ge 990 / 999$) across historical origins;
  2. Exact parity of real `two_way_Own` and `direct_Agg` forecasts with EXP-041 Stage 2A ($\max|\Delta| \le 10^{-7}$);
  3. Placebo-rank $p < 0.05$ against `direct_Agg` at both $h = 3$ and $h = 6$ in 2009–17 under **both OLS and Minnesota BVAR**.

### Check C — Uniform $T-2$ WARN publication-lag robustness (`--warn-lag 1`)

- **Motivation:** Real-time state WARN notices may post with up to a one-month lag relative to the macro/CES cutoff $T-1$. Test whether `two_way_Own` survives restricting WARN notices, state admission, and factor fits strictly to $\le T-2$ (`--warn-lag 1`), while macro/CES stay at $T-1$.
- **Inputs & command:** `code/run/run_sector_forecasts.py --run_label exp042_warnlag1 --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --sector-ces-snapshot 2026-12-01-sector-ces --partitions two_way,four_group --target d_emp --include-direct --no-agg-own --benchmarks --warn-lag 1 --universe non_warn`.
- **Pre-committed pass rule:** In 2009–17, `two_way_Own` beats `direct_Agg` (ratio < 1 and two-sided DM $p < 0.05$ at $h = 3$ or $h = 6$), beats `two_way_Agg` and `two_way_Macro`, maintains 2011–17 ratio < 1, and keeps 2022+ ratio $\le 1.03$.

### Check D — Origin-dated ALFRED real-time CES payroll vintages

- **Motivation:** EXP-041 used current-vintage (`2026-12-01`) FRED SA CES payroll levels for both training and evaluation. Pull full immutable ALFRED revision histories (`realtime_start=1990-01-01`, `realtime_end=9999-12-31`) via `code/lib/fred_io.py` into `data/raw/fred/2026-12-02-alfred-sector-ces/` for `USPRIV`, `USGOOD`, `CES0800000001` (and macro controls `UNRATE`, `UEMPLT5`, `CLF16OV`, `ICSA` to check full real-time macro+CES vintages if available across 2009–17 and 2022–26).
- **Design:** At every forecast origin $T$, construct training CES levels (and optionally macro controls) strictly from observations with `realtime_start < T <= realtime_end` (strictly published before the 1st of month $T$, zero future benchmark revisions). Evaluate forecasts against final (`2026-12-01`) realized `USPRIV.diff()` (standard real-time forecasting convention, e.g., K&L Section 6.2), and also report sensitivity against 3-month-after-target ALFRED realizations.
- **Pre-committed pass rule:** With origin-dated ALFRED training vintages, `two_way_Own` maintains 2009–17 ratio < 1 vs. `direct_Agg` at both $h = 3$ and $h = 6$ (with DM $p < 0.05$ at $h = 3$ or $h = 6$, OLS or BVAR) and 2022+ ratio $\le 1.03$.

### What is deliberately not run now

- Full paper/presentation rewrite (`paper/final-paper.tex`, `paper/presentation.tex`) waits until EXP-042 closes and is independently verified.
- Paid OpenRouter classification calls: **zero**.

### Planned checks (before reading accuracy)

1. Unit tests for Goods/Services scorer, ALFRED vintage-cutoff no-look-ahead (`realtime_start >= T` cannot affect origin $T$), and `test_repo_hygiene.py`.
2. Smoke/pilot verification (`--test_mode`, 4 origins) on Checks B, C, and D confirming shapes, zero failures, exact `realtime_start < T` cutoffs, and runtime without reading accuracy.
3. Independent recomputation of primary EXP-042 metrics (Goods/Services accuracy, 999-draw placebo ranks, $T-2$ lag ratios, and ALFRED ratios) directly from saved output rows.

## Exact inputs and execution

### Frozen inputs and SHA-256

- `output/reports/classification/exp018_full_scores.json` (`predictions_sha256`: `fc099e4e242036c6afe5a487259e564476192192f7b1a98e77890782c07f1339`, `bundle_hash`: `623fb50f19a51739dda8f165c6061aed93fbcba233f2fe004725125f33ba47f3`).
- `data/derived/forecast_sources/exp036/sources.json` (SHA-256 `df9cdada9a81d3cd6aa6fa2149f17727fb84d078eb2f1a742dec37fec3aafab6`).
- `data/raw/fred/2026-10-07-exp027/` (frozen macro controls snapshot).
- `data/raw/fred/2026-12-01-sector-ces/sector_ces_monthly.csv` (SHA-256 `dc046e1093a1fa90f8139540ec1907df8f10b19bfe432c42c1512ea2b7656902`, verified identical on Mac and OSCAR).
- `data/raw/fred/2026-12-02-alfred-sector-ces/` (pulled 2026-12-02 via `code/build/get_alfred_sector_ces.py --snapshot 2026-12-02-alfred-sector-ces`; `USPRIV` 446 vintages 1990–2026, `USGOOD` 444 vintages 1990–2026, `CES0800000001` 189 vintages 2011-03-04–2026 with exact `0.0` additivity gap vs. `USPRIV - USGOOD`; pre-2011-03 Services constructed identically as `USPRIV - USGOOD`; recorded in `data/source_manifest.csv` and `notes/data_inventory.md`).

### Commands, code commits, and OSCAR job IDs

1. **Check A (commit `807d3b7`, local Mac):**
   ```sh
   .venv/bin/python code/build/classify/evaluate_classification.py \
     --partitions-from-report output/reports/classification/exp018_full_scores.json \
     --output output/reports/classification/exp042_goods_services_scores.json
   ```
2. **Check B1 — `two_way` 999-draw placebo (commit `c16cf51`, OSCAR Slurm):**
   - Array shards: `sbatch --array=1-54 ... code/run/oscar/sector_placebo_shards.sbatch` with `RUN_LABEL=exp042_placebo_twoway_999`, `SHARDS=54`, `ARGS="--source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --sector-ces-snapshot 2026-12-01-sector-ces --partition two_way --placebo-draws 999 --placebo-seed 41"`.
   - Job IDs: `9964486` (53/54 shards completed in 10–13 min; shard 31 landed on degraded `node1850`, cancelled and resubmitted as `9965435_31` with `--exclude=node1850`, completed in 10:21), assembly `9964487` (COMPLETED, 09:53, ExitCode `0:0`).
   - Pulled to `output/tables/forecasts/exp042_placebo_twoway_999/` (excluding `origins/`).
3. **Check B2 — `four_group` 999-draw placebo (commit `6e99267`, OSCAR Slurm):**
   - First attempt (`9964488`, commit `c16cf51`) failed cleanly on the nonnegativity guard (`sector_placebo.py:85`, floating-point running-sum overshoot `~1e-15` in multi-sector loop). Fixed and regression-tested at commit `6e99267` (`rem = np.maximum(0.0, agg_arr - running)`).
   - Clean run at `6e99267`: `9966085` (54/54 shards COMPLETED with `--exclude=node1850`, 26–32 min/shard), assembly `9966086` (COMPLETED, 11:34, ExitCode `0:0`).
   - Pulled to `output/tables/forecasts/exp042_placebo_fourgroup_999/` (excluding `origins/`).
4. **Check C — Uniform $T-2$ WARN publication lag (commit `c16cf51`, local Mac, 118.8s):**
   ```sh
   OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python code/run/run_sector_forecasts.py \
     --run_label exp042_warnlag1 \
     --source-manifest data/derived/forecast_sources/exp036/sources.json \
     --fred_snapshot 2026-10-07-exp027 \
     --sector-ces-snapshot 2026-12-01-sector-ces \
     --partitions two_way,four_group --target d_emp --include-direct --no-agg-own \
     --benchmarks --warn-lag 1 --universe non_warn
   ```
   Log: `output/reports/logs/exp042_warnlag1.log`.
5. **Check D — Origin-dated ALFRED real-time CES payroll vintages (commit `c16cf51`, local Mac, 99.4s):**
   ```sh
   OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python code/run/run_sector_forecasts.py \
     --run_label exp042_alfred \
     --source-manifest data/derived/forecast_sources/exp036/sources.json \
     --fred_snapshot 2026-10-07-exp027 \
     --sector-ces-snapshot 2026-12-01-sector-ces \
     --alfred-sector-ces-snapshot 2026-12-02-alfred-sector-ces \
     --partitions two_way --target d_emp --include-direct --no-agg-own \
     --benchmarks --universe non_warn
   ```
   Log: `output/reports/logs/exp042_alfred.log`.

### SHA-256 of Git-ignored large output files

- `4511b50444f8bec8d6efde2e9b5d222cd3647ec12785f63e2dc75fbb4772f401` — `output/tables/forecasts/exp042_placebo_twoway_999/placebo_preds.npz` (25,951,940 bytes)
- `0d8939daa6581ac6c189ef8e8a8042296090608ab21e1038ab330b25126301d6` — `output/tables/forecasts/exp042_placebo_fourgroup_999/placebo_preds.npz` (26,036,294 bytes)
- `99be32150b0d8662dfce0d7771fbff006c7d88d493ebabce02d2785336140d82` — `output/tables/forecasts/exp042_warnlag1/sector_forecast_errors.csv` (20,339,384 bytes)
- `ac471dffa6bddcc69e277f63c603a3ef06935c6dc6e2e8af236eb9ddaefbd998` — `output/tables/forecasts/exp042_warnlag1/bottomup_errors.csv` (4,987,704 bytes)
- `910706eb7d85c0808a2b2f8c49bfae6cf75a88be278f02a4e845fc36fb1231f6` — `output/tables/forecasts/exp042_alfred/sector_forecast_errors.csv` (7,494,770 bytes)
- `6e23d4ae87c59d7bea7023119538c123bbb04ddf8a57635763ff93706a302e35` — `output/tables/forecasts/exp042_alfred/bottomup_errors.csv` (3,021,806 bytes)

## What happened

### Check A — Goods/Services & 4-Group Classification Accuracy (PASS)

Output: `output/reports/classification/exp042_goods_services_scores.json` (100% probability coverage, 0 failures, 2,000 employer-group bootstrap replicates).

| Partition | Scope | Notices (`Groups`) | Notice Acc `[95% boot]` | Worker Acc `[95% boot]` | Notice Brier | Worker Brier | Goods Share (Pred vs. Actual, Workers) |
|---|---|---:|---:|---:|---:|---:|---:|
| **Goods / Services** | All K&L matched | 1,152 (`831`) | **87.41%** `[84.55%, 89.96%]` | **89.44%** `[86.62%, 91.97%]` | 0.1947 | 0.1645 | 27.19% vs. 26.93% |
| **Goods / Services** | Private CES (excl. NAICS 11) | 1,141 (`822`) | **87.64%** `[84.97%, 90.10%]` | **89.38%** `[86.44%, 91.82%]` | 0.1897 | 0.1642 | 26.13% vs. 25.92% |
| **Four-Group** | Private CES (excl. NAICS 11) | 1,141 (`822`) | **78.62%** `[75.16%, 81.87%]` | **79.72%** `[75.59%, 83.59%]` | 0.3130 | 0.3067 | — |

Goods/Services classification is substantially cleaner than both 20-sector NAICS (69.4%), 10-sector CES (72.1%), and 4-group (78.6%), with virtually zero worker-weighted class-share bias (+0.21 pp).

### Check B — Clean 999-Draw Employer-Block Random-Split Placebos (PRIMARY `two_way` PASS; `four_group` CONFIRMS PARSIMONY)

#### Primary: `two_way` (Goods / Services) — `exp042_placebo_twoway_999`
- **Accounting & failures:** **0 failures across all 161,838 origin-draw pairs** (`R_complete = 999 / 999` everywhere; `placebo_assignment_sha256 = 8459011dd74bd0c2843144433fd1b88504aed48cfdf3f3070998b9fd64dc6021`).
- **Cross-platform parity vs. Mac EXP-041 Stage 2A:** `two_way_Own_OLS` `max |OSCAR - Mac| = 3.71e-09` (1,749 rows); `two_way_Own_BVAR` `1.66e-09` (1,749 rows).

| Estimator | Period (`n` at `h=3,6`) | `h` | `R_comp` | Real Ratio (vs. `direct_Agg`) | Placebo `p05 / p50` | **`p_rank` (Ratio)** | Real DM | **`p_rank` (DM)** |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **OLS** | Historical 2009–17 (`108`) | 1 | 999 | 0.9747 | 0.9726 / 1.0028 | 0.070 | 0.98 | 0.068 |
| **OLS** | Historical 2009–17 (`108`) | **3** | **999** | **0.9196** | 0.9503 / 0.9884 | **0.004** | **3.94** | **0.005** |
| **OLS** | Historical 2009–17 (`108`) | **6** | **999** | **0.9082** | 0.9119 / 0.9508 | **0.035** | **3.03** | 0.075 |
| **OLS** | Historical 2009–17 (`108`) | 9 | 999 | 0.9355 | 0.9343 / 0.9831 | 0.055 | 2.67 | **0.044** |
| **OLS** | Historical 2009–17 (`108`) | 12 | 999 | 0.9568 | 0.9379 / 0.9960 | 0.132 | 1.66 | 0.118 |
| **OLS** | Late 2011–17 (`84`) | **3** | **999** | **0.8788** | 0.9050 / 0.9528 | **0.004** | **3.80** | **0.042** |
| **OLS** | Late 2011–17 (`84`) | 6 | 999 | 0.8752 | 0.8618 / 0.9015 | 0.134 | 2.54 | 0.530 |
| **OLS** | Recent 2022+ (`49 / 46`) | 3 / 6 | 999 | 0.9872 / 0.9929 | p50: 0.9869 / 0.9929 | 0.510 / 0.502 | 1.07 / 1.32 | 0.791 / 0.712 |
| **BVAR** | Historical 2009–17 (`108`) | 1 | 999 | 1.0048 | 1.0164 / 1.0452 | **0.008** | -0.18 | **0.008** |
| **BVAR** | Historical 2009–17 (`108`) | **3** | **999** | **0.9836** | 1.0132 / 1.0401 | **0.002** | **1.55** | **0.001** |
| **BVAR** | Historical 2009–17 (`108`) | **6** | **999** | **0.9847** | 0.9931 / 1.0214 | **0.016** | **1.19** | **0.001** |
| **BVAR** | Historical 2009–17 (`108`) | 9 | 999 | 0.9875 | 0.9888 / 1.0254 | **0.044** | 0.57 | **0.029** |
| **BVAR** | Historical 2009–17 (`108`) | 12 | 999 | 0.9823 | 0.9729 / 1.0146 | 0.100 | 2.07 | **0.003** |
| **BVAR** | Late 2011–17 (`84`) | **3** | **999** | **0.9468** | 0.9803 / 1.0198 | **0.001** | **2.25** | **0.002** |
| **BVAR** | Late 2011–17 (`84`) | **6** | **999** | **0.9409** | 0.9458 / 0.9808 | **0.031** | **2.30** | **0.037** |
| **BVAR** | Recent 2022+ (`49 / 46`) | 3 / 6 | 999 | 0.9978 / 1.0002 | p50: 0.9988 / 1.0002 | 0.395 / 0.490 | 0.59 / -0.20 | 0.494 / 0.508 |

- Against `two_way_Agg` (same bottom-up equation structure, aggregate WARN only), `two_way_Own` beats random splits identically on ratio rank (`p = 0.004 / 0.035` OLS, `0.002 / 0.016` BVAR in 2009–17) and on DM rank (`p = 0.018 / 0.060` OLS, `0.005 / 0.003` BVAR in 2009–17; `0.029` BVAR at `h=3` in 2011–17).

#### Secondary: `four_group` — `exp042_placebo_fourgroup_999`
- **Accounting & failures:** Only **2 factor failures out of 647,352 sector-origin-draw fits** (0.0003%, both slow EM convergence at 5,000 iterations in thin `Education and health`: `2013-11-01` rel change `1.38e-6`, `2022-08-01` `1.01e-6`), yielding `R_complete = 998 / 999` (OLS) and `997 / 999` (BVAR) in 2009–17 (`997` in 2022+). Cross-platform parity vs. Mac EXP-041: `1.74e-09` (OLS) and `1.63e-09` (BVAR).
- **2009–17 (`n = 108`):** OLS `h = 1`: `0.948` (`p_ratio = 0.026`, `p_dm = 0.034`); `h = 3`: `0.917` (`p_ratio = 0.026`, `p_dm = 0.002`); `h = 6`: `0.905` (`p_ratio = 0.242`, `p_dm = 0.069`). BVAR `h = 3`: `0.985` (`p_ratio = 0.054`, `p_dm = 0.016`); `h = 6`: `0.988` (`p_ratio = 0.235`, `p_dm = 0.036`). Late 2011–17: OLS `h = 3` `p_dm = 0.015` (`p_ratio = 0.107`); BVAR `h = 12` `p_ratio = 0.018`. Recent 2022+: null (`p_ratio = 0.580` OLS, `0.724` BVAR at `h = 3`).
- **Takeaway:** Subdividing Services into 3 groups keeps a real $h=1,3$ signal (`p_ratio = 0.026`, `p_dm = 0.002` in OLS) but is strictly noisier and weaker than Goods/Services (`two_way`), consistent with lower 4-group classification accuracy (78.6% vs. 87.6%), thinner `Education and health` WARN cells, and doubled VAR dimension.

### Check C — Uniform $T-2$ WARN Publication-Lag Robustness (`exp042_warnlag1`, PASS)

0 factor failures, 0 unconverged fits across 1,134 sector-origin fits. Under `--warn-lag 1`, `2022-04` is excluded in addition to the 3 Oct-2025 CPS-gap origins (`2025-11..2026-01`) because shifting the first post-COVID WARN observation back one month crosses the excluded COVID window (`n = 50, 48, 45, 42, 42` in `recent_2022plus` at `h = 1, 3, 6, 9, 12`).

| Period (`n` at `h=3,6`) | `h` | `two_way_Own / direct_Agg` (`DM`, `p2`) | `two_way_Own / two_way_Agg` (`DM`, `p2`) | `two_way_Own / two_way_Macro` | `two_way_Own / direct_BVAR_Agg` (`p2`) | `four_group_Own / direct_Agg` |
|---|---:|---:|---:|---:|---:|---:|
| Historical 2009–17 (`108`) | 1 | 0.9628 (`1.27`, `0.206`) | 0.9529 (`1.89`, `0.062`) | 1.0045 | 0.9323 (`0.018`) | 0.9493 |
| Historical 2009–17 (`108`) | **3** | **0.8937** (`2.00`, **`0.048`**) | **0.9134** (`3.65`, **`0.0004`**) | **0.9253** | **0.9055** (`0.058`) | 0.9148 (`0.023`) |
| Historical 2009–17 (`108`) | **6** | **0.8371** (`1.30`, `0.198`) | **0.8923** (`1.45`, `0.151`) | **0.8919** | **0.9051** (`0.409`) | 0.8455 (`0.099`) |
| Historical 2009–17 (`108`) | 9 / 12 | 0.8254 / 0.8444 | 0.8902 / 0.9043 | 0.8009 / 0.8118 | 0.8292 / 0.8313 | 0.8708 / 0.8853 |
| Late 2011–17 (`84`) | **3** | **0.9009** (`2.48`, **`0.015`**) | **0.8827** (`2.83`, **`0.0059`**) | 0.9797 | 0.9169 (`0.148`) | 0.9043 |
| Late 2011–17 (`84`) | 6 | 0.9197 (`0.89`, `0.375`) | 0.9566 (`0.59`, `0.558`) | 0.9546 | 1.0929 (`0.326`) | 0.8645 |
| Recent 2022+ (`48 / 45`) | 3 / 6 | **0.9929** (`2.99`, **`0.004`**) / 1.0016 | 0.9972 / 1.0068 | 0.9748 / 0.9873 | **0.9208** (`0.007`) / **0.9591** (`0.037`) | 1.0021 / 0.9975 |

- In BVAR as well, `two_way_BVAR_Own` beats `direct_BVAR_Agg` across 2009–17 (`0.9575` vs. `0.9869` at `h=3`; `0.8727` vs. `0.9248` at `h=6`) and 2011–17 (`0.939` vs. `0.983` at `h=3`; `0.824` vs. `0.842` at `h=6`; `0.712` vs. `0.783` at `h=9`).

### Check D — Origin-Dated ALFRED Real-Time CES Payroll Vintages (`exp042_alfred`, PASS)

0 factor failures, 0 unconverged fits across 486 sector-origin fits (only the standard 3 Oct-2025 CPS-gap origins excluded). Training CES series (`USPRIV`, `USGOOD`, `CES0800000001`) at every origin $T$ use strictly the Employment Situation release published in month $T$ (zero future benchmark revisions). Scored against both final (`2026-12-01`) realizations and 3rd-print ALFRED realizations (`td + 3m + 15d`):

| Period (`n` at `h=3,6`) | `h` | Final: `two_way_Own / direct_Agg` (`DM`, `p2`) | Final: `two_way_Own / two_way_Agg` (`p2`) | Final: `two_way_BVAR_Own / direct_BVAR_Agg` (`p2`) | 3rd-Print: `two_way_Own / direct_Agg` (`DM`, `p2`) | 3rd-Print: `two_way_BVAR_Own / direct_BVAR_Agg` (`p2`) |
|---|---:|---:|---:|---:|---:|---:|
| Historical 2009–17 (`108`) | 1 | 0.9695 (`1.41`, `0.163`) | 0.9605 (`0.041`) | 0.9945 (`0.795`) | 0.9583 (`1.79`, `0.076`) | 0.9882 (`0.557`) |
| Historical 2009–17 (`108`) | **3** | **0.9218** (`2.19`, **`0.030`**) | **0.9097** (**`0.018`**) | 0.9831 (`0.445`) | **0.9252** (`2.38`, **`0.019`**) | 0.9911 (`0.622`) |
| Historical 2009–17 (`108`) | **6** | **0.9016** (`3.10`, **`0.0024`**) | **0.9258** (**`0.018`**) | 0.9850 (`0.555`) | **0.9312** (`2.18`, **`0.031`**) | 0.9994 (`0.978`) |
| Historical 2009–17 (`108`) | 9 / 12 | **0.9270** (`0.010`) / 0.9639 | **0.9533** (`0.012`) / 0.9883 | 0.9880 / 0.9877 | 0.9619 / 0.9769 | 1.0022 / 0.9910 |
| Late 2011–17 (`84`, native `CES08`) | 1 | **0.9333** (`2.31`, **`0.024`**) | **0.9370** (`0.041`) | 0.9543 (`0.088`) | **0.9208** (`2.59`, **`0.011`**) | 0.9507 (`0.070`) |
| Late 2011–17 (`84`, native `CES08`) | **3** | **0.8670** (`4.35`, **`0.00004`**) | **0.8572** (**`0.0027`**) | **0.9345** (**`0.013`**) | **0.8870** (`2.78`, **`0.0066`**) | 0.9585 (`0.145`) |
| Late 2011–17 (`84`, native `CES08`) | **6** | **0.8476** (`3.82`, **`0.00026`**) | **0.8794** (**`0.017`**) | **0.9213** (**`0.012`**) | **0.8660** (`3.10`, **`0.0027`**) | **0.9469** (**`0.041`**) |
| Late 2011–17 (`84`, native `CES08`) | 9 / 12 | **0.8776** (`0.0084`) / 0.9190 | 0.9468 / 1.0135 | **0.9171** (`0.026`) / **0.9065** (`0.014`) | 0.9103 / 0.9633 | 0.9460 / 0.9397 |
| Recent 2022+ (`49 / 46`) | 1 / 3 / 6 | **0.9767** (`0.031`) / 0.9872 / 0.9927 | 1.0017 / 1.0044 / 1.0038 | **0.9851** (`0.008`) / 0.9955 / 0.9989 | 0.9826 / 0.9808 / 0.9915 | **0.9849** (`0.046`) / 0.9936 / 0.9993 |

## Verification and interpretation

### Pre-registered pass rules applied verbatim
- **Check A:** Complete — private-CES Goods/Services accuracy is **87.64% notice / 89.38% worker** (Brier `0.1897` / `0.1642`), well above 4-group (78.6% / 79.7%), CES (72.1%), and NAICS (69.4%).
- **Check B (`two_way` primary):** **PASS** on all 3 criteria — (1) completion `999 / 999` (`100.0% >= 99%`, `0` failures); (2) OSCAR–Mac parity `<= 3.71e-09 <= 1e-7`; (3) 2009–17 placebo-rank $p < 0.05$ at both $h = 3$ and $h = 6$ under **both** OLS (`0.004`, `0.035`) and BVAR (`0.002`, `0.016`), and even stronger in post-Great Recession 2011–17 BVAR (`0.001`, `0.031`).
- **Check C ($T-2$ WARN lag):** **PASS** — 2009–17 `two_way_Own` beats `direct_Agg` (`0.894`, DM $p = 0.048$ at $h=3$; `0.837` at $h=6$), beats `two_way_Agg` (`0.913`, $p = 0.0004$) and `two_way_Macro` (`0.925`), holds in 2011–17 (`0.901`, $p = 0.015$), and stays `<= 1.03` in 2022+ (`0.993` at $h=3$, `1.002` at $h=6$).
- **Check D (ALFRED real-time CES):** **PASS** — 2009–17 `two_way_Own` beats `direct_Agg` at both $h=3$ and $h=6$ on final realizations (`0.922`, $p = 0.030$; `0.902`, $p = 0.0024$) and 3rd-print ALFRED realizations (`0.925`, $p = 0.019$; `0.931`, $p = 0.031$), strengthens in native-vintage 2011–17 (`0.867`, $p = 0.00004$; `0.848`, $p = 0.00026$), and stays `<= 1.03` in 2022+ (`0.987`, `0.993`).

### Independent recomputation
Standalone Python verification (zero project evaluation imports; raw JSON/CSV/NPZ inputs only) passed to machine precision across all four checks:
- **Check A:** `0.00e+00` notice/worker accuracy diff, `<= 2.78e-17` Brier diff across all 3 partitions.
- **Check B (`two_way`, 30 cells):** `max |ratio diff| = 2.22e-16`, `max |p_ratio diff| = 0.00e+00`, `max |DM diff| = 7.82e-13`, `max |p_dm(h=3,6) diff| = 0.00e+00`.
- **Check B (`four_group`, 30 cells):** `max |ratio diff| = 2.22e-16`, `max |p_ratio diff| = 1.11e-16`, `max |DM diff| = 6.11e-15`, `max |p_dm(h=3,6) diff| = 5.55e-17`. (Note: 1 explosive OLS placebo draw in `four_group` overflowed to `inf` RMSPE at $h=9,12$, properly ranking strictly worse than finite `real_ratio`; BVAR had zero explosive draws.)
- **Check C (45 cells):** `max |ratio diff| = 3.33e-16`, `max |DM diff| = 7.55e-14`.
- **Check D (45 final + 45 3rd-print cells):** final `max |ratio diff| = 3.33e-16`, `max |DM diff| = 7.28e-14`; 3rd-print `max |ratio diff| = 2.22e-16`, `max |DM diff| = 6.31e-14`.

### Open caveats and next action
- **Recent 2022–26 sample:** Real-classification random-split placebo is cleanly null in 2022–26 (`p = 0.51` OLS / `0.40` BVAR at $h=3$), while point ratios stay neutral to slightly favorable (`0.977–1.000`). Report transparently as cyclical/state-dependent value (strong in 2009–10 and 2011–17 industrial slowdowns, neutral in smooth expansions).
- **WARN archive vintage & LLM benchmark exposure:** Historical WARN notices still come from the frozen 2026 `warn-live` snapshot (same retrospective archive limit as K&L 2024, mitigated here by strict `<= T-1` reconstruction and Check C's $T-2$ lag), and K&L benchmark employers predate LLM training cutoffs (descriptive benchmark; out-of-sample forecasting placebos do not rely on held-out labels).
- **Next action:** Phase 3 — update `code/run/make_paper_figures.py` and revise `paper/final-paper.tex` and `paper/presentation.tex` around the verified EXP-041/EXP-042 bottom-up Goods/Services payroll story, retaining the EXP-036/037 direct-composition & unemployment nulls transparently.
