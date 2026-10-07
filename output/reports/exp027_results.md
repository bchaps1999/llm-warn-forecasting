# Historical forecasting rerun — EXP-027

The extended warn-live pipeline runs successfully without the explosive early forecasts in EXP-025. Four-group composition shows its clearest incremental improvement for private payroll growth after April2022; it does not show a broad historical improvement. Archived K&L WARN-hat remains a stronger historical predictor than our aggregate. These are exploratory, conditional pseudo-real-time results.

## What changed

Our WARN data remain exclusively the frozen warn-live export and Jev probabilities. Each origin rebuilds24-activity-month state admission, reference spans, annual activity and quiet-month support using notice rows through T-1. Full-sector CES partitions mask incomplete state-months; the four expected-worker groups conserve aggregate mass on the same support. These are worker shares, not individual group employment-normalized intensities or vacancy predictors.

Factors use the available prior history starting July1996, unlogged aggregate rates with origin-specific calendar effects and three residualized group coordinates. VAR(2) inputs use the last137calendar months, the length in K&L section6.2. Separation is now solved from the continuous-time identity using prior-month labor force and unemployment. Pre2000 FRED macro levels extend the October2 snapshot; all2000+ parent values are numerically identical. This changes the history, coverage reconstruction, window and flow calculation together, so gains versus EXP-025 cannot be attributed to one change.

Exact archived K&L WARN-hat and factor origin columns are separately differenced and compared within the same forecast system; later published factors are never substituted. This still differs from K&L's real-time macro vintages, factor construction and full evaluation calendar: our origins are2009–2017 and April2022–September2026. The compatibility evaluation key `2008-2017` actually contains2009–2017 origins,108months.

## Execution and verification

- Numerical forecast code: `fdfe17b0725e421ff4de85b3d9193d02d6ea660e`; plotting/documentation checkpoint `18fd78f`. Source hashes,137-month window,162requested origins and13horizons are in [configuration](../tables/forecasts/exp027_full/configuration.json).
-159common core origins retained:108historical and51recent. November2025,December2025,January2026 fail for all core models because the frozen October2025 flow inputs are missing. Outcomes with missing actuals are additionally dropped pairwise; recent horizon0 has50unemployment observations versus51payroll observations. No selective model exclusions or imputation.
-810factor fits converge; no factor boundary estimates. All864estimated VAR companion radii are below1; maximum0.994339. Complete regression rows range104–135. Unemployment forecasts remain finite: flow3.03–17.80percent, direct2.96–16.85percent. Stable roots do not guarantee good forecasts.
- Aggregate informative state counts range13–40 across origins. The source-only candidate screen grows to42, but DC/DE have no usable complete CES partition and are explicitly masked/excluded by the factor diagnostics. Their source admission does not introduce observations. Thin early state coverage remains.
-215automated tests pass. Actual January2009 source reconstruction is exactly unchanged when future notice/CES rows are removed. Independently recomputed all897evaluation rows from11076saved forecasts; maximum ratio discrepancy6.7e-16. Checks include source SHA256, actuals, error identities, calendar HAC, origin cutoffs, rolling window, factor likelihood/convergence and conserved group accounting. Separate agent unavailable at the session thread limit; the numerical verifier does not import forecasting/evaluation routines.
- No paid model calls. Full serial run log: `output/reports/logs/exp027_full.log`; tests: `exp027_tests.log`. Frozen configuration, predictions and evaluation are preserved in new directories; EXP-025 is unchanged.

## Main findings

At six months in2009–2017, aggregate versus macro-baseline RMSPE ratios are0.9264 for flow unemployment,0.8958 for direct unemployment and0.9178 for payroll changes. K&L WARN-hat is stronger at0.8658,0.8210 and0.8681 respectively. Our aggregate is much closer to the archived K&L factor than to WARN-hat; descriptive factor correlation is not evidence of equal forecasting performance.

Historical T/NT offers small unemployment improvements at some medium/long horizons, but four groups add little: at six months its ratios versus aggregate are1.0310(flow),1.0257(direct),1.0088(payroll), all worse. At12months T/NT reduces direct-unemployment RMSPE by3.05percent, one-sided Clark–West p0.0552; its evidence is weaker across outcomes and horizons.

Recent four-group payroll RMSPE is below aggregate at all13examined horizons; the following are selected display horizons, not a specification chosen for adoption. Payroll errors are in thousands of persons; horizon0 predicts the origin month from T-1.

| Horizon | Paired origins | Aggregate RMSPE | Four-group RMSPE | Ratio | One-sided CW p | One-sided DM/HLN p |
|---|---:|---:|---:|---:|---:|---:|
|0|51|108.307|107.994|0.9971|0.0709|0.4583|
|3|48|113.361|108.938|0.9610|0.0037|0.0360|
|6|45|116.314|112.262|0.9652|0.0019|0.0120|
|12|42|122.641|120.937|0.9861|0.000024|0.0000000153|
|24|30|145.978|144.714|0.9913|0.000005|0.2220|

The3/6month payroll gains are3.90/3.48percent relative to aggregate. Recent unemployment gains from four groups are smaller and less consistent; at six months incremental ratios are0.9830(flow) and0.9993(direct), CW p0.1534/0.3811. T/NT worsens recent payroll RMSPE at every examined horizon.

All3outcomes,13horizons, both composition specifications and K&L comparisons remain in [evaluation](../tables/forecasts/exp027_full/evaluation.csv), including null results. P-values are unadjusted and exploratory after previous specification searches. Long-horizon inference is especially fragile with only30–42recent observations and substantial overlap; very small estimated HAC variances can produce extreme p-values. Do not base adoption on those tails or interpret this as a clean untouched holdout.

## Figures and next step

- [Recent composition versus aggregate](../figures/forecasts/exp027_full/composition_2022+.png).
- [Historical comparison including K&L](../figures/forecasts/exp027_full/ragged_2008-2017.png).
- [Historical composition versus aggregate](../figures/forecasts/exp027_full/composition_2008-2017.png).
- [Recent comparison versus macro baseline](../figures/forecasts/exp027_full/ragged_2022+.png).

The defensible current claim is that four broad industry groups may add payroll forecasting information in the recent period. Broad unemployment or historical superiority is unsupported. A next robustness exercise should freeze this specification and test fixed-geography samples, calendar-window sensitivity and payroll gains across recent subperiods/leave-one-origin-block checks, with no tuning on their outcomes. Authentic historical-release reconstruction and classifier uncertainty remain separate unresolved limits.
