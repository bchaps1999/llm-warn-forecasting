# EXP-006 — Which labour-market flow carries the sector WARN gain?

**Status:** planned (runs after EXP-005 is reviewed). **Purpose:** exploratory (mechanism). **Date opened:** 2026-10-02. **Owner/reviewer:** primary agent.

## Question and plan

If sector composition improves unemployment forecasts, does it do so through the separation rate (layoffs become unemployment inflows, consistent with local spillovers) or the job-finding rate (displaced workers from some sectors stay unemployed longer)? The answer points the micro analysis (EXP-007) at the right channel.

Design: no new estimation. The VAR already forecasts `ln_sep` and `ln_find` for every model. Extend `run_forecasts.py` to save those forecasts (and the realized flows from the FRED snapshot), then, per horizon, period and nested pair (Baseline, KL_WARN_hat, KL_Agg vs the split models):
- RMSPE ratios and one-sided Clark–West tests for `ln_sep` and `ln_find` separately (same machinery as `evaluate_forecasts.py`);
- an SSUR counterfactual: unemployment path using the split model's separation forecast with the benchmark's finding forecast, and vice versa, to attribute the SSUR gain to each flow.

Checks planned before seeing results:
- Saved flow forecasts reproduce the saved SSUR unemployment forecasts exactly when both flows come from the same model.
- Realized flows recomputed from the FRED snapshot match `calc_labor_flows`.
- Report by period (2008–17, 2022+) and note the 38-plus-specification search.

Linked decisions: DEC-004 (tests), DEC-005 (KL_Agg), DEC-007 (benchmark, proposed).

## Exact inputs and execution

## What happened

## Verification and interpretation
