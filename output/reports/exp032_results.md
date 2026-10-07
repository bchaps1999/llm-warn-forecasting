# EXP-032 — Archived K&L and own WARN-hat complementarity

Completed exploratory historical trial,2026-10-07. Primary own-hat changes already capture the useful historical aggregate signal: adding K&L slightly worsens own forecasts. The combined model improves on K&L unemployment forecasts, but own alone performs better. Four-group composition does not improve either combined benchmark. A prespecified own-hat-level sensitivity shows modest unemployment complementarity with K&L, demonstrating representation dependence rather than a universal null.

## Design and scope

Same108monthly origins2009–2017,13horizons, frozen EXP-029 sources and137-calendar-month VAR(2) input windows. Our own count-hat changes are primary; own levels sensitivity; K&L WARN-hat always first-differenced. Add both scalar predictors in an unrestricted VAR (not forecast averaging), then add existing three four-group composition factors. All original controls retained. Exact archived K&L origin intersection; no current published series or recent vintage substitution. Nested tests compare combination to each single aggregate, then sector augmentation to combination; single aggregates use DM only. All p-values one-sided/calendar-HAC, exploratory and unadjusted.

## Six-month primary comparison

RMSPE divided by archived K&L WARN-hat under the same forecasting system; below1 is better. n108for all cells.

| Model | Flow unemployment | Direct unemployment | Payroll change |
|---|---:|---:|---:|
| K&L alone |1.0000|1.0000|1.0000|
|Own hat changes|0.8884|0.8556|0.9847|
|Both aggregates|0.9029|0.8800|1.0064|
|Both + four groups|0.9565|0.9403|1.0371|

Adding own changes to K&L reduces six-month flow/direct unemployment RMSPE by9.7%/12.0% (CW p0.00254/0.00528), but payroll is0.6% worse. Own changes alone reduce unemployment errors more:11.2%/14.4%, with payroll1.5% lower. Adding K&L to own changes increases six-month errors by1.6%flow,2.9%direct and2.2%payroll; no supportive nested tests. The same pattern holds at12months: combination versus own-change ratios1.0209/1.0295/1.0298. Most other horizons also worsen.

Adding four groups to the primary combination worsens h6flow/direct/payroll by5.9%/6.9%/3.0%; corresponding CW p0.941/0.871/0.573. At12months ratios1.0478/1.0592/1.0254. This historical result does not replace the separate recent-period payroll gain from EXP-029, which has no available archived K&L comparison.

## Level sensitivity

With own hat levels, adding K&L reduces h6flow/direct errors by2.8%/4.3% (CW p0.00731/0.00688; DM0.0396/0.0469), h12by4.7%/5.6%. Payroll is effectively unchanged (h6ratio1.0013; h12ratio0.9955, weak tests). However combined levels still have higher unemployment RMSPE than own changes alone at these horizons. Four groups worsen the level combination (h6flow1.0593,direct1.0835,payroll1.0410). Retain this sensitivity without selecting representation after observing outcomes.

## Gain concentration

Post-result descriptive saved-error checks:2009–2010 accounts for72%/80% of combination-versus-K&L unemployment h6SSE reduction and83%/89% at h12. Excluding those origins, combination/K&L ratios remain0.9388/0.9416 at h6 and0.9095/0.9328 at h12. Combination is still slightly worse than own changes for unemployment in2011–2017 (h6ratios1.0056/1.0033; h12 1.0126/1.0053). The positive full-period payroll h12gain versus K&L is entirely early; the later-period ratio is1.0843. No new model selection or refitting uses these exclusions.

## Execution, verification and limits

Implementation commit03aca1a6611ef212b4300a68ad40f9e5d9980555. Pilot Jan2009:234forecasts,6convergedfits, no failures; full25272forecasts,648converged factorfits,3354evaluation rows independently recomputed, no model failures. All1944savedVAR fits stable; maximumroot0.990218, combinedmax0.987514. All19656prior historical forecasts and108feature frames unchanged exactly;216nested training samples match. Full222unittests and10hygiene checks passed. No network or paid calls. Independent review-agent unavailable at session thread limit; standalone arithmetic/provenance verifier imports no production fitting/evaluation functions. Both complementarity plots visually inspected.

Same current-vintage notice/CES/macro and retrospective coverage limitations as EXP-029: comparison uses archived K&L predictors in a common current-vintage macro forecast system, not a faithful published K&L forecast replication. Earlier specification searches and overlapping horizons require caution with p-values. Stable roots and correct arithmetic do not establish historical-release validity or prospective performance. Current results favor own changes over adding K&L; no default adoption or broader sector claim.

Configuration/source hashes: output/tables/forecasts/exp032_full/configuration.json. Independent verification: output/reports/exp032_verification.json and exp032_controls_check.json. Key comparisons/roots/year diagnostic CSVs in run folder. Figures: output/figures/forecasts/exp032_full/combined_aggregates_{change,level}.{png,pdf}. Commands and attempt record: notes/experiments/EXP-032-combined-warn-forecasts.md.
