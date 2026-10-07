# EXP-026: historical warn-live extension

The warn-live notice series can support an exploratory employment-normalized historical factor from **July1996 through August2026**, matching K&L's published factor start. This extends our own data: no K&L notice counts or legacy records were inserted. K&L's published factor is used only for descriptive comparison. The old2006/2015balanced panels remain frozen and their default numerical construction is unchanged.

## Saved result

- 88305frozen notice keys with complete existing Jev probabilities; no new paid calls.
- 40state archives admitted over the full descriptive window,362calendar months,52545eligible notices and5655922known workers on matched support.
- 15converged factors: all-WARN, included-sector aggregate,10CES sectors, tradable/nontradable, and residual composition.
- Main output: `output/tables/signals/exp026_historical_final/`. Plots: `output/figures/signals/exp026_historical_final/`.
- Main plot `historical_extension.png/pdf` shows aggregate with conditional model intervals, tradable/nontradable factors, pooled tradable worker share and actual monthly state support. `sector_signals.png/pdf` contains10sectors; `kl_comparison.png/pdf` compares the aggregate benchmark.

## Coverage and interpretation

| Month | Observed matched states |
|---|---:|
|1996July|3: IL, OR, WI|
|2000December|9|
|2005December|11|
|2019December|30|
|2024December|34|
|2026August|22|

Monthly support peaks at38. Four1997months have fewer than3states (February, March, May, October), including a minimum of1. The1996–2005average is7.01states. A smooth estimated factor does not make those sparse months nationally representative. The latest decline in support reflects missing reference-span/worker/scope coverage under conservative masks; the additional CES refresh removed the avoidable loss from unrefreshed states.

Source-only admission requires24eligible activity months over the full window, independently of predicted sector or forecast performance. DC/DE lack a complete positive ten-sector CES partition in these sources; tiny or undated archives and all-missing worker sources are explicitly excluded. Original K&L state membership is metadata, not an admission criterion: Kentucky and other usable non-K&L archives may enter.

Quiet months are conditional zeros only inside a state's reference-date span, in years with reference activity, outside explicit coverage-limit assertions. Other cells stay missing. Counts with missing workers/classification, unresolved amendments or regional/multi-site scope are masked across all sectors. Source-report-year limits are conservative notification-year proxies, not exact gap dates. Source-year presence is an archive-availability assumption, **not a completeness certificate**. Effective dates are never substituted for advance reference dates; explicit year/range/unknown notice precision is excluded.

Employment numerators and denominators use identical eligible state-month cells with all ten private CES sectors positive and observed. Early BLS data provide1996–1999denominators for9states, but Florida mining/logging is absent and those Florida months remain masked. Later BLS data are supplemented with12distinct states from verified FRED mirrors. The FRED pull also includedCO; all220overlap values were identical and the derived supplement explicitly excludes it. Current-vintage denominator revisions and source selection remain retrospective.

Factors retain the existing log1p/calendar-adjustment/unit-varianceAR1 specification to isolate the panel extension. Unidentified state composition regressions are explicitly missing, with reasons. Factors use full-sample information and smoothing. The shaded95%interval covers latent factor uncertainty conditional on fitted parameters and observed cells; it does not cover source completeness, classification error or parameter uncertainty. Pooled worker shares can change because state composition changes, as well as within-state industries; do not interpret their trend as an economy-wide structural shift without geographic sensitivity checks.

## Descriptive K&L comparison

The included-sector aggregate correlates0.948853 with the published factor across352shared months1996July–2025October (all-WARN:0.947742). Without2020–2021, the aggregate correlation is0.916039 across328months. By period:0.850526 in1996–2005,0.908483 in2006–2019,0.936475 in2022–2025October. These are agreement diagnostics between different full-sample data/model definitions, not replication fidelity or forecast evidence. Saved rows/hashes: `output/reports/exp026_extension_diagnostics.json`.

## Checks and reproducibility

Code commit: `47f9a90f7e99a9d57d252a9e809c5a40526466fb`. Full212tests passed (`exp026_final_tests.log`); subsequent balanced/ragged end-to-end cases and hygiene passed (`exp026_ragged_cli_tests.log`, `exp026_final_build_hygiene.log`). Independent raw-row verification passed: `3.64e-12`maximum worker discrepancy, `2.27e-13`rate discrepancy. It checked source/output/figure hashes, probability and worker conservation, masks, direct-private partition sums, every historical state-sector rate, convergence/likelihood and posterior errors. Rebuilding both default balanced panels reproduces saved workers/rates/denominators numerically. Separate-agent review was unavailable due session thread limits; this is an independent computation, not an independent expert review.

Verifier evidence: `output/reports/exp026_final_verification.json`. All286FRED response hashes,6early BLS response hashes, derived-parent hashes and exact distinct-state supplement values also independently passed (`exp026_ces_lineage_verification.json`). Figures visually inspected. No forecast rerun or predictive-gain claim. The initial18-state endpoint extraction and failed source/build attempts remain documented in EXP026; the final endpoint supports22states after source correction.

Build:

```sh
OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/private/tmp/warn-mpl .venv/bin/python code/build/build_warn_signals.py --panels ragged --ragged-start 1996-07 --notices data/raw/warn_live/2026-10-06-bc03ef628e50.csv.gz --predictions data/derived/classification/exp019_credit_recovery/predictions.csv --ces-early data/raw/ces/2026-10-07-historical-extension.csv --ces-history data/raw/ces/2026-10-07-existing-history.csv --ces-refresh data/raw/ces/2026-10-07-refresh.csv --ces-supplement data/derived/ces/exp026_ragged_refresh.csv --coverage-limits data/raw/warn_live/2026-10-07-coverage/coverage_limits.json --kl-factor data/raw/kl_factor/WARNFactors_20251114.csv --last-month 2026-08 --output output/tables/signals/exp026_historical_final --figure-output output/figures/signals/exp026_historical_final > output/reports/logs/exp026_extension_final.log 2>&1
```

Verification:

```sh
OPENBLAS_NUM_THREADS=1 .venv/bin/python code/explore/verify_warn_history.py --signals output/tables/signals/exp026_historical_final --balanced-signals output/tables/signals/exp020_worker_complete --output output/reports/exp026_final_verification.json
```

Distinct-state supplement construction: read the frozen FRED CSV and original BLS refresh, assert all overlapping state/date/sector values agree exactly, retain FRED states absent from the BLS refresh. Input/output hashes, excludedCO and2640retained rows are in `data/derived/ces/exp026_ragged_refresh_manifest.json`.

| Input | Frozen path | SHA256 |
|---|---|---|
| notices | `data/raw/warn_live/2026-10-06-bc03ef628e50.csv.gz` | `bc03ef628e502b638b7bac60396dde449cc2a66c4ad8e39053f6674393241e73` |
| predictions | `data/derived/classification/exp019_credit_recovery/predictions.csv` | `0084700aefe364522b5e21b14e6af2cd20a715ef749e9a5187ba50de723aee00` |
| ces_history | `data/raw/ces/2026-10-07-existing-history.csv` | `d82f68eb44c9048246502aa1e3d4edc543de41c4eb0000dbef9ce6fd6b4365ad` |
| ces_refresh | `data/raw/ces/2026-10-07-refresh.csv` | `d32cdd3a4330e492f501d9fbea7f8c7b1a50b1053191532b502bfb8bdd852c06` |
| coverage_limits | `data/raw/warn_live/2026-10-07-coverage/coverage_limits.json` | `a7fe222e47e32f1996e1c23b3ec6a291e9e22355581ed4200e400167d0c467e1` |
| kl_factor | `data/raw/kl_factor/WARNFactors_20251114.csv` | `25dbe2d559fd926e6d1706760bcae4d7f89ed7be1e0330dd451aef9847d25184` |
| ces_early | `data/raw/ces/2026-10-07-historical-extension.csv` | `661ab7eb291a3bcdc0db9b64eb22c07441b9f3aff67e2dcd74678af663d1cb5e` |
| ces_supplement | `data/derived/ces/exp026_ragged_refresh.csv` | `1af3864b9515c501361bf3f84ded2834e5a3e4483baafa413e7477a3ed08ca0f` |

Raw CES response manifests and identifier mapping are registered in `data/source_manifest.csv` and `notes/data_inventory.md`. FRED retrieval completed2026-10-07T18:16:45Z. Classifier probabilities are unchanged; cumulative paid classification spend remainsUSD5.162167566 of theUSD10budget.

## Next step

Use this as the longer descriptive history. A forecast rerun must rebuild support, seasonal adjustments and factor parameters at each origin, explicitly treating state selection as retrospective or specifying a source-only origin-admission rule. In particular, full-year activity and trailing archive spans cannot be imported from future observations. The longer history provides more training observations for early VAR comparisons, but does not by itself resolve K&L window/flow/macro-vintage differences or establish improved accuracy.
