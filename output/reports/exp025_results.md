# EXP-025 rebuilt forecasting comparisons and K&L fidelity

The rerun is complete, including authentic archived K&L factor and WARN-hat series. Numerical checks pass, but the historical comparison is not a replication and is not reliable evidence of predictive gains: short-history VAR estimates can explode.

## Current results

162long/54modern origins requested;159/51 retained identically across core models. Three origins Nov2025–Jan2026 have incomplete VAR flow history because Oct2025 labor-force fields are missing in the frozen source. Historical origins Jan2009–Dec2017:108months, both K&L benchmarks available. Recent origins Apr2022–Sep2026. Actual-outcome support varies by horizon and outcome; exact n in evaluation.csv.

Recent unemployment flow-method RMSPE ratios (lower is better):

| Panel / comparison | h6 | h12 | n h6 / h12 |
|---|---:|---:|---:|
| Long: T/NT / aggregate |1.104|1.111|44 /41|
| Long: four groups / aggregate |0.967|0.958|44 /41|
| Long: aggregate / macro baseline |1.043|1.095|44 /41|
| Long: four groups / macro baseline |1.009|1.049|44 /41|
| Modern: T/NT / aggregate |1.025|1.030|44 /41|

Four groups improve recent unemployment relative to aggregate at h6/h12 (3.3%/4.2%, one-sided CW p0.00215/0.00022), but do not beat the macro baseline at those horizons. Direct-UR results point in the same direction. T/NT is unfavorable for unemployment on both panels. Four groups worsen recent payroll versus aggregate at h6/h12 (6.9%/3.0%,45/42targets). Isolated favorable comparisons elsewhere do not establish a broad advantage; all unfavorable/null results remain saved. Outcomes/horizons and earlier exploratory searches imply multiplicity. Current-vintage reconstruction and fixed retrospective state choices also limit interpretation.

## Historical instability

Jan2009 baseline has only34usable VAR regression rows, companion spectral radius1.168, and direct h24UR forecast exceeding31billion percent. Other models also explode; bounded flow forecasts can approach100%. Three origins account for effectively100% of historical baseline h24 direct-UR squared error and92.7% at h12. Flow-method h12 concentration76.8%. Therefore historical/pooled error reductions, including versus K&L, cannot support a predictive-gain claim. Independent OLS and companion-matrix reconstruction reproduces saved baseline forecasts at three origins. Jan2012/Apr2022 examples have roots0.978/0.988 and h24UR6.95%/3.54%. Factor fits themselves converge.

## Fidelity to K&L: source inspection

Inspected replication package section_6_2/fcast_eval_program.py, flows_program.py, factor_expand.py and modules/fcast_eval_module.py.

| Component | K&L implementation | Current EXP-025 |
|---|---|---|
| VAR equations | Five macro variables, OLS VAR(2), constant, iterated forecasts | Same structure; extra rebuilt factor coordinates |
| Forecast outputs | Direct cumulative log-UR and Barnichon–Nekarda flow recursion; payroll change | Same output mappings and horizon convention |
| K&L signal inputs | Archived real-time factor/WARN-hat, first differenced | Exact origin archive columns, first differenced; genuine signals |
| Estimation window | Fixed-length rolling nsample, set using Jul1996–Jan2008 (~137input months), not an expanding window | Expanding window from Jan2006 on long panel; only36input months at Jan2009 |
| Macro information | ALFRED-vintage labor counts/rates, payrolls and claims | Frozen current-vintage FRED snapshot, truncated by date |
| Separation rate | Numerically solve the continuous-time unemployment-flow equation by bisection | Inherited approximation using adjusted short-duration unemployment/employment; not their exact estimator |
| Unemployment counts | Archived unemployed/employed levels | UNRATE×CLF16OV-derived unemployed and residual employment |
| Rebuilt WARN measurement | State counts; state-space seasonal adjustment; mask values<1 and log; original DFM | Employment-normalized rates; calendar demeaning; retain zeros; constrained stationary-unit-variance masked AR1; composition factors |
| Evaluation sample | Default Jan2008–Dec2019 | Jan2009–Dec2017 and2022+; archive benchmarks unavailable post2021 |
| Evaluation/COVID | Original forecast-test module; separate COVID appendix with dummies | Nested CW plus calendar-aware DM/HLN; mask2020–21/lag guards |

The K&L series are authentic, but the models labelled KL_Archived* do not replicate K&L's forecast results because the macro inputs, training windows and flows differ. Our reduced training history is a plausible major contributor to instability; this is an inference, not an isolated causal test. K&L's rolling window has roughly four times as much early training data. Before adding regularization, establish an actual original-window/original-vintage baseline and use their exact separation calculation. Rebuilt-signal models cannot recover pre2006 notices by wishing for more history; use a separately documented stable/regularized short-history extension or a later-origin analysis. Do not select the fix by favorable test results. New specifications require a new experiment; originals preserved.

## Evidence and artifacts

Forecast code9f6aaa9; evaluation/independent verifiera99c0c9; plotting2d1145b.202tests passed, hygiene10/10.918factor fits converge, max678iterations, no AR-boundary estimates. Origin-specific unidentified share regressions explicitly masked/logged; source worker counts/state universe unchanged. Five complete factor paths unchanged under real future poisoning at1e-12. All1131comparisons independently recomputed with max statistic discrepancy4.02e-12;13065forecast rows; source SHA256, actuals, errors, keys, cutoffs and likelihood checks pass. Independent arithmetic code does not import production fitting/evaluation. A separate reviewing agent was unavailable due session thread limit.

Tables: output/tables/forecasts/exp025_full/ (including recent_comparison.csv); checks: output/reports/exp025_{verification,future_poison,stability}.json; current figures: output/figures/forecasts/exp025_full_checked/ PNG/PDF and compact CSV. Historical figures visibly flag instability. Partial first plotting attempt preserved at output/figures/forecasts/exp025_full/ after macOS backend abort; repaired batch Agg run succeeded, with no refitting. Complete attempts/commands/source hashes in EXP-025 note/configuration/logs. No network retrieval or paid calls.
