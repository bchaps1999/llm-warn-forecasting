# EXP-042 — Confirmatory checks for bottom-up Goods/Services payroll forecasting: 999-draw placebos, Goods/Services accuracy, $T-2$ lag, and ALFRED vintages

**Status:** planned. **Purpose:** confirmatory for all four submission-readiness checks of the EXP-041 headline result. **Date:** 2026-12-02. **Owner/reviewer:** primary agent; independent recomputation after completion.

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

*(To be recorded after runs complete.)*

## What happened

*(To be recorded after runs complete.)*

## Verification and interpretation

*(To be recorded after runs complete.)*
