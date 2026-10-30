# EXP-036 — Do tradable and closure WARN-hats add forecast information beyond the aggregate WARN-hat?

**Status:** completed (primary result null). **Purpose:** confirmatory for the primary contrasts named below; everything else exploratory. **Date:** 2026-10-29. **Owner/reviewer:** primary agent; architect design review before implementation; independent recomputation after the run.

## Question and plan

User request (2026-10-29): "so how do we properly evaluate the predictive ability of the series and their combinations relative to the original WARN hat predictions?", followed by approval of the proposed design ("yes go ahead"). Test, in pseudo-real time, whether origin-fitted tradable and closure count-hats improve unemployment and private payroll forecasts beyond our own aggregate count-hat on the same notices, and whether any improvement exceeds what an arbitrary split of the same notices delivers. K&L's archived real-time WARN_hat is reported for continuity, not as the primary benchmark (EXP-032 found our aggregate hat at least as good).

Lesson carried from EXP-003/EXP-005: the original "sector" gain mostly came from adding a second aggregate WARN series. The design therefore (a) benchmarks against our own aggregate hat, (b) adds a same-size second-series control for the closure split, which comes from a different state subset, and (c) requires the real split to beat random placebo splits.

### Architect review (2026-10-29, before any implementation)

A read-only architect review of the first draft (ranked verdicts; one synthetic simulation, no real-data forecasts) found two defects and several improvements, all adopted below:
- WRONG: a Bernoulli employer-group placebo for T makes pseudo-tradable cells exactly zero in about 15% of state-months (up to 35% in OR), against 2.7% for the real expected-T series; zeros are missing in the log-count fit, so that placebo is not the null for the real split. Replaced by permuting notice-level tradable probabilities.
- WRONG: placebo draws must be one fixed notice-level assignment per draw used at every origin, and evaluated on exactly the real contrast's origin set.
- In a synthetic replica of this design (5-variable VAR(2), 137-month rolling windows, 108 origins, pure-noise extra predictors) one-sided asymptotic Clark–West rejected 7–10% at nominal 5% for h = 6 and 12, and the 5th percentile of the null RMSPE ratio was 0.97–0.98. The placebo rank of the Clark–West statistic is therefore the primary inferential statistic.
- `ur_var` and `ur_ssur` share a target; historical gains concentrate in 2009–10 (EXP-031); the closure panel is zero-heavy; label permutation must preserve worker mass; the amendment-only rule would admit 2,188 agency `non_warn` filings, almost all in the new MN, SC and MS archives (checked).

### Data (all models share them)

- Notices: EXP-033 snapshot `data/raw/warn_live/2026-10-29-7f7df8c/warn_notices.csv.gz`; classifications `data/derived/classification/exp034_combined/predictions.csv`. Macro and employment inputs unchanged from EXP-027 (FRED `2026-10-07-exp027`; the 2026-10-07 CES files), so only notices and classifications change; Agg(new) vs the EXP-028 aggregate hat is reported as a drift diagnostic, not a contrast. Known limitation kept: recent CES months 2025-09..2026-08 are missing for NJ, PA, GA, WV (and some non-panel states), so those cells are model-imputed at recent origins (pre-existing since EXP-027).
- Notice universe (primary, all models; DEC-030): drop `is_amendment == 1`, unresolved scope (`workforce_region`, `multi_site`), and rows whose `headline_excluded` contains `amendment` or `non_warn` (the agency's contemporaneous status). Keep rows whose only labels are after-the-fact outcomes (rescinded, averted, suspended, successor_hired, no_layoff; about 115 rows). Sensitivity: the full headline rule.
- Coverage limits: a recorded build step converts the register's `known_source_gap == true` rows on the notification-reference axis (75 state-years: CT, GA, LA, MO, OH, PA, TN, WV) into `warn-coverage-limits-v1` assertions (status `register_known_source_gap`, evidence path and SHA-256 of `coverage/state_year.csv`), and checks that the 8 old assertions are contained. Retrospective, like the old file.
- State admission at each origin: EXP-027 ragged rule unchanged (at least 24 source-active months visible by T−1 outside asserted gaps).
- Labelled subpanel at origin T (cutoff E = T−1): state s qualifies iff it is admitted at T and, for each complete calendar year Y in {year(E)−3, year(E)−2, year(E)−1}, it has at least 12 universe notices dated in Y of which at least 90% are labelled `closure` or `mass_layoff`. Cells with any unknown-type notice are missing. Membership is re-derived at each origin; hats are differenced within origin.

### Features (fitted at every origin on data through T−1; COVID 2020–21 inputs masked as now)

- `AggHat`: existing `CountHat` (CES-sector Aggregate expected workers, admitted states, aggregate rate sign anchor).
- `TradHat`, `NTHat`: same construction on expected Tradable / Nontradable workers, same states and cells; sign anchor = the component's own pooled raw total.
- `SubHat`: count-hat of all universe workers on the labelled subpanel (geographic second-series control).
- `CloseHat`: count-hat of closure workers on the labelled subpanel. Prespecified sensitivity `CloseLog`: log of the subpanel-pooled positive closure total with origin-fitted calendar effects (no zero cells, no factor), paired with the analogous `SubLog`.
- Placebos, R = 100 seeded draws (seeds 1..100 recorded), each one fixed notice-level assignment over the whole universe, stored with hashes, then origin-truncated:
  - `PlaceboT_r`: permute notice-level expected tradable shares pT among employer keys within state × calendar year (all notices of a key in a state-year share the permuted value); pseudo-T mass = workers × permuted pT. Preserves the pT distribution, zero pattern and state-year mass in expectation. Within a partial current year the permutation uses the full year (placebo-only artefact, documented).
  - `PlaceboC_r`: permute closure/mass-layoff labels among employer keys within state × year × worker-size tercile, labelled notices only.
  - Per-draw accounting: placebo mass equals real mass per state-year (T); pseudo-closure mass within ±10% of real per state-year (C); zero-cell count within ±20% of the real series. Draws failing accounting are reported and excluded; at least 90% of draws must complete on the full origin set.
- Primary input form: first differences of each hat; levels as a prespecified sensitivity.

### Models (VAR(2), five macro variables, 137-month rolling window, horizons 0–9, 12, 18, 24)

| Model | WARN inputs | Role |
|---|---|---|
| Baseline | none | floor |
| Persistence | no-change forecast | sanity benchmark (EXP-031) |
| KL | archived K&L WARN_hat (diff) | continuity; archive origins only |
| Agg | AggHat | primary benchmark |
| Agg+T | AggHat, TradHat | **primary T contrast** (nested in Agg) |
| Agg+NT | AggHat, NTHat | exploratory symmetric check |
| Agg+Sub | AggHat, SubHat | geographic control; measures the "second series" effect |
| Agg+Sub+C | AggHat, SubHat, CloseHat | **primary closure contrast** (nested in Agg+Sub) |
| Agg+T+Sub+C | all | exploratory combination |
| Agg+PlaceboT_r; Agg+Sub+PlaceboC_r | placebo analogues | null distributions |

T and NT replacing Agg is not tested (non-nested; reintroduces the EXP-005 confound).

### Origins, outcomes, horizons

Historical 2009-01..2017-12 and recent 2022-04..2026-09; identical origin sets across all non-K&L core models. Primary outcomes: unemployment via the flow identity (`ur`, SSUR) and private payroll change (`d_uspriv`); the direct VAR unemployment forecast is secondary. Primary horizons: 3 and 6 months; 12 secondary; all horizons reported. Primary period: historical; subperiods 2009–10, 2011–17 and 2022+ reported for every primary contrast.

### Decision rules (fixed now)

Primary contrasts: 2 components (T, C) × 2 outcomes × 2 horizons = 8. For each, the primary p-value is the placebo rank of the Clark–West statistic, p = (1 + #{draws with CW statistic ≥ real}) / (R_complete + 1), computed on the real contrast's origin set; Holm adjustment across the 8. A component is called **informative for an outcome** if, at some primary horizon, all hold:
1. historical RMSPE ratio vs its nested benchmark below 1;
2. Holm-adjusted placebo p < 0.05;
3. ratio below 1 on 2011–17 origins (gain not confined to 2009–10);
4. recent-period ratio not above 1.05.
Passing 1, 3 and 4 with unadjusted placebo p < 0.05 only is labelled "suggestive". Asymptotic Clark–West p-values and placebo ranks of RMSPE ratios are reported as secondary. Everything else (secondary outcome and horizons, levels, recent-only results, Agg+NT, combination, KL comparisons, CloseLog) is exploratory. Nulls are reported as nulls.

Power: before the run, estimate the minimum detectable RMSPE ratio at h = 3 and 6 by a block bootstrap of saved EXP-029 `CountHat_Change` errors (no new results involved). If it exceeds about 0.93 for the closure contrast, the closure test is declared underpowered in advance and a null is reported as uninformative rather than as evidence of no signal.

### Planned checks

1. No look-ahead: a unit test where a synthetic notice dated at or after T changes no feature, subpanel membership or placebo input at origin T; calendar effects, factor parameters and admission use only rows through T−1.
2. Exact nesting and identical training rows per nested pair.
3. Benchmarks unchanged: Baseline and Agg forecasts identical with and without component and placebo flags.
4. Accounting: Tradable + Nontradable = Aggregate cell by cell; Closure ≤ Sub; per-draw placebo accounting above.
5. Convergence and VAR stability (max companion root) per model and origin; failures kept and reported.
6. EXP-031 diagnostics: persistence and Baseline absolute RMSPE per horizon; per-origin squared-error differences; results excluding 2009–10.
7. Independent recomputation of the primary ratios, CW statistics and placebo ranks from saved errors by a separate script.
8. Specification count: EXP-025–EXP-032 searches listed in the report; this experiment adds 2 primary components.

### Compute

About 2R + 10 extra factor fits per origin (≈ 0.2 s each), roughly 20–40 s per origin and 2–4 hours for about 160 origins, run in the background with per-origin checkpoints and a log under `output/reports/logs/`. Pilot: one origin, then 6 subsampled origins, recording time and memory (`memory_pressure` checked first). No paid model calls.

### Limits stated in advance

Pseudo-real-time only: current-vintage notices (archives added in 2026), retrospective source-gap flags and state availability, current classifications, current FRED/CES vintages except archived K&L, no release-lag replay. The closure test covers only states that label notice types (8–16 depending on origin).

### Operational choices recorded before any results

Made during implementation on 2026-10-29, before any pilot or forecast output existed:
1. Amendments: the existing EXP-027 treatment is kept: amendment rows do not enter cells, and any state-month containing one is masked (`monthly_panel`). `non_warn` rows are removed from the notice set before admission and panels (`--universe non_warn`); the headline sensitivity removes rows with any label other than `amendment`.
2. Placebo T permutes each employer unit's tradable share of its CES-sector mass (Aggregate-weighted mean of Tradable/Aggregate within the unit and state-year), not its share of all workers, so pseudo-tradable mass never exceeds a notice's CES-sector mass. Notices with no CES-sector mass or no date keep their real tradable mass (zero for the former).
3. Placebo C permutes each unit's worker-weighted closure share among typed units within state × year × unit-worker tercile (terciles of unit totals within state-year). Unknown-type notices are not permuted and still mask their cells.
4. Per-draw accounting (replaces the draft's "placebo mass equals real mass per state-year", which permutation between units of different sizes cannot satisfy exactly): T passes if the full-universe count of state-months with positive CES-sector mass but zero pseudo-tradable mass is within 20% (at least 5 cells) of the real count; total pseudo-tradable mass relative to real is reported. C passes if total pseudo-closure workers over all typed notices are within 10% of the real total (a per-state-year 10% rule would fail by chance in small cells). Failing draws are excluded by `evaluate_component_forecasts.py`; the ≥90% completion rule applies to passing draws.
5. Power check direction corrected: a test is underpowered when its minimum detectable RMSPE ratio is below about 0.93 (only gains above about 7% detectable); the draft wording ("exceeds 0.93") had the direction reversed. Pre-run estimate (moving blocks of 12 origins, 4,000 bootstrap draws, saved EXP-029 historical errors of `CountHat_Change` vs `CountHat_Change_TNT`, one added series): minimum detectable ratio at 5% one-sided and 80% power 0.965 (h = 3) and 0.962 (h = 6) for both `ur_ssur` and `d_uspriv` (0.953–0.958 at h = 12). Neither contrast is declared underpowered in advance; the proxy is a T/NT composition series, and the closure series may be noisier.
6. Placebo hats are fitted in changes only (the primary form); level-form component models have no placebo distribution and are exploratory.
7. Placebo-model failures never drop origins: the shared origin set is defined by non-K&L, non-placebo core models.
8. Persistence benchmark: unemployment rate and payroll change at T−1 carried forward to every horizon, from the same FRED snapshot.

9. Amendment before any results (DEC-030 amendment 1): R = 999 placebo draws instead of 100, because with 8 Holm-adjusted contrasts R = 100 cannot produce an adjusted p below 8/101 = 0.079 (found by the synthetic evaluation test). The full run uses OSCAR origin shards; a local check showed a 2-shard run plus assembly reproduces a serial run exactly (1,300 forecast rows and placebo accounting identical; test-mode origins, 2 draws).

## Exact inputs and execution

- Source manifest: `data/derived/forecast_sources/exp036/sources.json` from `.venv/bin/python code/build/build_forecast_sources.py --snapshot data/raw/warn_live/2026-10-29-7f7df8c --predictions data/derived/classification/exp034_combined/predictions.csv --ces-early data/raw/ces/2026-10-07-historical-extension.csv --ces-history data/raw/ces/2026-10-07-existing-history.csv --ces-refresh data/raw/ces/2026-10-07-refresh.csv --ces-supplement data/derived/ces/exp026_ragged_refresh.csv --old-limits data/raw/warn_live/2026-10-07-coverage/coverage_limits.json --output data/derived/forecast_sources/exp036` at `56f5424`: 75 register gap assertions (CT, GA, LA, MO, OH, PA, TN, WV); all 8 earlier assertions covered.
- Pilot 1 (`56f5424`, laptop, one thread): `run_forecasts.py --run_label exp036_pilot_one --historical --with-hat --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --universe non_warn --component-hats --placebo-draws 100 --only_vintage 2009-01-01`. 2,886 forecasts, 23.7 s for the origin, 42 s total, peak memory 1.1 GB. All component hats converged (19 admitted states; labelled subpanel AL, IL, MD, MI, OR, WA, WI), 0 of 200 placebo hat failures, no model failures, all 222 models with rows; placebo accounting: 100/100 T and 100/100 C draws pass (pseudo-closure mass 1.017–1.062 of real; pseudo-tradable 0.99–1.03). Seven VAR fits had a largest companion root above 1 (up to 1.0096): five placebo models and two exploratory level models (`CountHat_Level_T`, `CountHat_Level_T_Sub_C`); the primary change models stayed at 0.967–0.983.
- Pilot 2 (`56f5424`): same with `--test_mode` (origins 2009-01, 2017-12, 2022-04, 2026-09) as `exp036_pilot_test`: 2,886/2,886/2,860/2,860 forecasts (the 26 missing after 2021 are the two K&L archive models), 23–80 s per origin, 3.9 min total, 1.6 GB peak. All fits converged at every origin; no placebo failures; labelled subpanel 7, 16, 11 and 16 states; primary change-model roots 0.958–0.995. `evaluate_component_forecasts.py` stopped on an empty table (too few origins); fixed before the full run, together with placebo models being counted in `evaluate_forecasts.py`'s model total. No accuracy statistic was read.
- OSCAR setup (2026-10-29): clone of `audit-fixes` at `af3fb5e` in `~/warn` (git bundle); 11 input files synced to `/oscar/scratch/bchapuis/warn/data` and symlinked as `data/raw` and `data/derived`, SHA-256 identical on both sides; `.venv` built with `code/run/oscar/setup_python_env.sh` (Python 3.13.5; numpy 2.3.5, scipy 1.16.3, pandas 2.3.3, the laptop's versions; laptop Python 3.13.2).
- Pilot 3, cross-platform reproduction (`af3fb5e`): pilot 2's arguments (100 draws, test-mode origins) as `exp036_pilot_test_oscar`, Slurm array 8108500 (4 shards, debug partition, 1 CPU each; 2–6 min per shard including source preparation) and assembly 8108501 (1.3 min). A first submission (8107893/8107894) waited behind the account's 64-CPU limit and was cancelled unrun. Against the laptop pilot: all 11,492 forecast rows match by origin, model and horizon; maximum absolute differences 2.8e-9 (unemployment, SSUR), 5.4e-9 (direct VAR) and 2.9e-7 (payroll change, thousands); placebo assignment hash and placebo accounting identical. The assembly log's default `evaluate_forecasts.py` summary printed a few ratios from 2-origin samples; they were not used, and no component comparison existed (too few origins).
- Full run submitted 2026-10-29 on OSCAR at `715b277` (code identical to `af3fb5e`; notes only since), user-approved ("Submit the full 999-draw EXP-036 run on OSCAR now; it can queue behind my warn_event_study jobs."): `ARGS="--historical --with-hat --source-manifest data/derived/forecast_sources/exp036/sources.json --fred_snapshot 2026-10-07-exp027 --universe non_warn --component-hats --placebo-draws 999"`; `sbatch --array=1-54 --export=ALL,RUN_LABEL=exp036_full,SHARDS=54,ARGS="$ARGS" code/run/oscar/forecast_shards.sbatch` (job 8108906; 1 CPU, 12 GB, 4 h per shard) then `sbatch --dependency=afterok:8108906 --export=ALL,RUN_LABEL=exp036_full,ARGS="$ARGS" code/run/oscar/forecast_assemble.sbatch` (job 8108907; 64 GB, 4 h). Queued behind the account's 64-CPU limit. Previously projected: 6–25 min per origin. Projected 6–25 min per origin, roughly 30–45 CPU-hours in total; about 1–1.5 h wall time as 54 one-CPU shards once the per-user 64-CPU limit has room.

## What happened

Full run: OSCAR jobs 8108906 (54 shards, all COMPLETED, 48–73 min each; 5.5–39 min per origin) and 8108907 (assembly and both evaluations, COMPLETED in 34 min, 7.4 GB peak). The OSCAR clone stayed at `715b277` throughout; `git diff 715b277 HEAD -- code/` is empty. Pulled back without `origins/` (checkpoints and placebo assignments remain in `~/warn/output/tables/forecasts/exp036_full/origins/` on OSCAR). `placebo_forecast_errors.csv.gz` (Git-ignored) SHA-256 `a20b5e6801aeb16f…`; `forecast_errors.csv` `2ca2655d704dfd55…`; `component_primary.csv` `ad5f88a5e901ce92…`.

Sample: 162 origins requested; 159 shared by all 20 non-placebo, non-K&L models (108 historical, 51 recent). Three origins (2025-11, 2025-12, 2026-01) failed for every model including Baseline because the FRED snapshot lacks UNRATE, UEMPLT5 and CLF16OV for 2025-10 (federal shutdown), which falls in the VAR's start window; EXP-029 lost the same three. No factor fit failed at any origin. All 1,998 placebo models have forecasts at every shared origin. Placebo accounting: 999/999 T and 999/999 C draws pass (zero-cell counts 335–430 vs real 379; pseudo-tradable mass 0.987–1.043 of real; pseudo-closure mass 1.009–1.074 of real, every C draw above real: a systematic upward shift from permuting worker-weighted shares within size terciles, inside the ±10% rule).

Primary contrasts (historical origins, n = 108 each; placebo p = rank of the Clark–West statistic among 999 complete draws; Holm across the 8):

| Component | Outcome | h | RMSPE ratio | CW stat | asymptotic CW p | placebo p | Holm p | ratio 2011–17 | ratio 2022+ |
|---|---|---|---|---|---|---|---|---|---|
| Tradable | unemployment | 3 | 0.977 | 2.57 | 0.005 | 0.164 | 1.0 | 0.955 | 1.003 |
| Tradable | unemployment | 6 | 0.974 | 2.02 | 0.022 | 0.342 | 1.0 | 0.957 | 0.997 |
| Tradable | payroll change | 3 | 1.007 | 0.28 | 0.390 | 0.614 | 1.0 | 0.979 | 1.001 |
| Tradable | payroll change | 6 | 1.008 | 0.46 | 0.322 | 0.453 | 1.0 | 0.988 | 1.002 |
| Closure | unemployment | 3 | 0.990 | 1.48 | 0.069 | 0.249 | 1.0 | 1.003 | 1.027 |
| Closure | unemployment | 6 | 0.977 | 1.72 | 0.042 | 0.220 | 1.0 | 1.000 | 1.000 |
| Closure | payroll change | 3 | 0.987 | 1.16 | 0.123 | 0.209 | 1.0 | 0.984 | 0.988 |
| Closure | payroll change | 6 | 0.996 | 0.67 | 0.250 | 0.265 | 1.0 | 0.994 | 0.994 |

Decision rules applied as written: no contrast is informative or suggestive (no unadjusted placebo p below 0.05). The 5th percentile of placebo RMSPE ratios is 0.93–0.97 at the primary cells: an arbitrary split of the same notices often improves forecasts by 3–7%.

Secondary and exploratory (no claims): at h = 12 the tradable unemployment ratio is 0.963 (placebo p 0.33) and closure 0.972 (0.42); the direct-VAR unemployment forecast tells the same story. The tradable unemployment gain sits in 2011–17 (0.955–0.962) and is absent after 2022; the closure unemployment gain sits in 2009–10 (0.95–0.97) with 2011–17 ratios of 1.00. The geographic control alone (`CountHat_Change_Sub` vs `CountHat_Change`) slightly worsens forecasts (ratios 1.00–1.02). Agg+NT (no placebo) improves ratios by 1–2%. The pooled-log closure sensitivity changes ratios by under 1%. The aggregate hat improves on the macro Baseline by 11–29% historically and not at all after 2022; at h = 12 the Baseline (1.20 pp unemployment RMSPE) is worse than persistence (0.88), while the aggregate hat (0.86) roughly matches persistence (EXP-031 pattern).

Computed after the run because `evaluate_forecasts.py`'s pair list omitted them (`output/reports/exp036_supplementary_comparisons.csv`, using its unchanged `compare` function): own aggregate hat vs K&L's archived real-time WARN_hat on the 108 historical origins, unemployment ratios 0.955, 0.915, 0.871 at h = 3, 6, 12 (DM p 0.034, 0.024, 0.097), payroll 1.015, 0.983, 0.929 (DM p 0.59, 0.41, 0.22), consistent with EXP-032 on the new snapshot; combination model vs aggregate hat, unemployment 0.969–0.975 historically and 1.00–1.04 after 2022 (exploratory, no placebo).

## Verification and interpretation

- Independent recomputation (reviewer agent, own implementation of ratios, Clark–West with calendar-gap Bartlett HAC, placebo ranks, accounting exclusion, Holm and the decision rules; no project evaluation code imported; script in the session scratchpad): all 8 primary rows reproduced, maximum differences 1e-14 (CW statistic) and 0 for counts, placebo p and Holm p; decisions identical. Provenance: all 10 source SHA-256 match `configuration.json`; code commit 715b277 with no later code change. Alignment: 159 shared origins for all non-placebo, non-K&L models and every placebo model.
- Automated tests: 233 pass at `af3fb5e` (including no-look-ahead, permutation, subpanel timing, accounting, nesting, placebo-rank and Holm-bound tests). Cross-platform pilot matched the laptop to 3e-9.
- Interpretation: with our own aggregate WARN-hat as the benchmark, neither the tradable nor the closure count-hat improves unemployment or payroll forecasts by more than a random split of the same notices does. The naive Clark–West tests would have reported tradable gains for unemployment at p = 0.005 and 0.02; the placebo distribution shows that is what adding any second WARN series built from these notices achieves in this design, which is the EXP-005 confound measured directly. The aggregate WARN-hat itself remains useful historically (and beats K&L's archive for unemployment), with no gain after 2022.
- Limits: pseudo-real-time only (current-vintage notices including 2026 archives, retrospective gap flags and state availability, current classifications and macro data); the closure panel covers 7–16 type-labelling states; placebo C draws carry 1–7% more closure mass than real; 108 historical origins give limited power (pre-run minimum detectable ratio about 0.96), so effects smaller than about 4% cannot be ruled out.
- Next: none required for this question. If pursued, a different question (for example sector-specific outcomes rather than aggregate unemployment) would need its own plan.
