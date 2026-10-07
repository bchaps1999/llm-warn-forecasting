# WARN-hat reconstruction — EXP-028

A K&L-like nonlinear count-scale reconstruction substantially improves historical unemployment forecasts using our own warn-live notices. The change in the hat index improves six-month2009–2017 unemployment RMSPE by17.0percent(flow method) and21.6percent(direct VAR) versus the original aggregate rate factor. The corresponding improvement versus the matching differenced log-count factor is10.8/13.3percent. Thus differencing alone does not explain the result. Recent-period gains are much less consistent, so this is an exploratory alternative rather than an adopted universal replacement.

## Construction and controls

A linear rescaling of the original standardized factor cannot change unrestricted OLS VAR forecasts; the affine-invariance unit test confirms this. The new model therefore fits a factor to **log positive included worker counts** on the same origin-rebuilt source/CES support. Prior-only log-calendar effects are removed, followed by observed state standardization. The state common component is reconstructed as:

`count_hat[t] = sum_s exp(observed_mean[s] + observed_std[s] * loading[s] * factor[t])`.

The sum uses a fixed informative state universe within each origin; no new state mechanically enters the historical sum midway through that origin's input window. State histories with missing observations are reconstructed by the common factor, not treated as observed layoffs. Zeros become missing in the log fit, matching the spirit of K&L's positive-count treatment; positive fractional expected workers remain valid. No log1p, calendar-effect restoration or Jensen/posterior-noise correction is used. This is a seasonally adjusted **common-component index**, not an unbiased estimate of total layoffs.

This adapts the backtransform in the local K&L `section_6_2/factor_expand.py`; it does not copy their seasonal-adjustment model or source notices. The index is a deterministic nonlinear transformation of its fitted factor; it adds no notice information but changes the response permitted by a linear VAR.

Four predeclared single-predictor controls are estimated: log-count factor level/change, and count-hat level/change. The original rate factor, original composition models and archived K&L predictors are also rerun. Comparing hat versus the matching count factor isolates the nonlinear reconstruction; comparing either against the original rate factor additionally changes logging, employment normalization and zero treatment. We cannot attribute the whole improvement over the original rate factor to backtransformation alone.

## Execution and verification

Code `a9cdda50028438276fe30a8c0f622e8d453e70cf`; frozen EXP-027 sources, macro values,13horizons and137-calendar-month VAR input windows unchanged. See [configuration](../tables/forecasts/exp028_full/configuration.json) for all source hashes, and the [experiment record](../../notes/experiments/EXP-028-warn-hat-reconstruction.md) for exact commands. No new source retrieval or paid calls.

All162origins ran;159core-complete origins remain (108historical,51recent), exactly as before. November2025/December2025/January2026 still fail across all models because the frozen October2025 macro flow data are missing. Missing realized outcomes create further horizon/outcome-specific paired exclusions. There are19344saved forecasts and972converged factor fits, with no boundary estimates or factor failures. All1512estimated VAR companion radii are below1; maximum0.998531. New count-model forecasts remain finite: flow unemployment2.64–15.41percent; direct2.88–14.33percent.

All220automated tests pass. Five new tests cover hand backtransform, sign invariance, fixed membership, overflow rejection, zero/calendar treatment, affine forecast invariance, future poisoning and COVID difference boundaries. The independent verifier reconstructs every hat from saved state parameters, checks calendar differences/nonnested contrast labels and recomputes all2301evaluation rows without forecasting/evaluation imports. Maximum ratio discrepancy6.7e-16. All11076original-model forecasts/actuals/errors exactly match EXP-027 (maximum difference0), so the trial has not changed its controls. Separate agent review was unavailable at the session thread limit; these are independent arithmetic/provenance checks, not a separate expert review.

## Historical findings

Six-month2009–2017 comparisons,108paired origins:

| Outcome | Hat change / original rate factor RMSPE | Improvement | Hat change / matching count-factor change | DM/HLN p for this matched-count contrast | Hat change / archived K&L WARN-hat |
|---|---:|---:|---:|---:|---:|
|Unemployment, flow method|0.8303|17.0%|0.8920|0.0084|0.8884|
|Unemployment, direct VAR|0.7842|21.6%|0.8672|0.0116|0.8556|
|Private payroll change|0.9313|6.9%|0.9417|0.1101|0.9847|

At12months, hat-change ratios versus the original rate factor are0.7534(flow unemployment),0.7144(direct unemployment),0.8381(payroll). Count-hat levels also improve historical forecasts substantially; differencing improves unemployment further but is not uniformly better for payroll.

Our reconstructed hat's six-month unemployment RMSPE is11.2/14.4percent below archived K&L WARN-hat in this common forecast system. This is not a replication claim: current-vintage macro/WARN data and the adapted factor/seasonal construction differ from K&L. Direct [K&L comparison](../tables/forecasts/exp028_full/hat_vs_kl.csv) is recomputed from paired saved errors; inferential tests for these extra descriptive rows are not claimed.

A post-result year diagnostic finds that2009–2010 supplies70percent(flow) and80percent(direct) of the six-month historical squared-error reduction. Excluding those origins, the ratios remain0.8822/0.8920, so the improvement is not entirely confined to the immediate recession/recovery. Payroll's six-month improvement is much more concentrated:96percent of its squared-error gain comes from2009–2010. These are descriptive diagnostics, not a new fitted robustness specification. All year rows are saved in `hat_gain_by_year.csv`.

## Recent findings and limits

For2022+ six-month unemployment, hat-change ratios versus original aggregate are1.0073(flow) and1.0069(direct): slightly worse,44paired observations. Payroll is1.0195, also worse,45observations. At horizon0 direct unemployment improves3.96percent (DM p0.0182); this does not extend consistently across horizons. Count-hat **levels** reduce recent six-month payroll RMSPE by2.92percent, but DM p0.3189; this result is weaker than the historical evidence. The rate-based four-group result from EXP-027 is unchanged.

All four specifications,3outcomes,13horizons and both periods are retained in [evaluation](../tables/forecasts/exp028_full/evaluation.csv), including nulls and reversals. Baseline comparisons are nested with one-sided CW; alternative single-predictor comparisons are nonnested and use DM/HLN only. P-values are unadjusted and exploratory after earlier specification searches. Overlapping forecasts and especially long-horizon recent samples limit inference. Thin historical source coverage, reconstructed missing-state histories, current-vintage data, classifier uncertainty and lack of actual release replay remain unresolved.

## Outputs and next step

- [Historical comparison plot](../figures/forecasts/exp028_full/count_hat_2008-2017.png).
- [Recent comparison plot](../figures/forecasts/exp028_full/count_hat_2022+.png).
- [Latest-origin hat series](../tables/forecasts/exp028_full/latest_hat_series.csv): parameters fitted through August2026; historical values are smoothed/backcast under that origin, not a series of historical real-time endpoint estimates. COVID months remain missing.
- [Independent verification](exp028_verification.json), [original-model equality](exp028_original_model_check.json), [stability/concentration diagnostics](exp028_diagnostics.json).

The findings support treating signal construction and nonlinear response as serious explanations for the previous historical K&L gap. Retain the new hat as a named exploratory comparator and the original rate default. A next frozen-design test should examine whether sector composition adds information beyond this stronger historical aggregate, together with geographic and subperiod robustness; do not silently select different winning models by period or horizon.
