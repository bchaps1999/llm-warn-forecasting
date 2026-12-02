# Empirical decision log

Statuses describe the current research state: `proposed`, `working` (a usable convention not yet final), `adopted`, `superseded`. DEC-001 to DEC-006 were reconstructed from the code and paper on 2026-10-02. Log future decisions with [templates/decision.md](templates/decision.md).

## DEC-001 — K&L's 28-state panel

**Status:** working; may be superseded by DEC-007 (proposed). **Related:** EXP-002.

- **Decision:** Use the 28 states K&L list for the state DFM and the CES-weighted sector aggregates. Each state is active between its first and last notice month in the LayoffData file; months with ≥5 active states enter the sector aggregates.
- **Motivation:** Follow K&L's state selection for comparability.
- **Alternatives:** All states with data; a balanced panel such as K&L's 21-state `WARN_sum`.
- **Expected effect:** Coverage is thinner than K&L's own panel: NY ends 2020-08, IL starts 2020-01 (K&L: 1989), CO and CT start 2014. Pre-2008 sector series rest on ~5–12 states.
- **Evidence and checks:** Full-sample rebuilt WARN_hat vs K&L's published factor: level corr 0.987, change corr 0.965 (EXP-003). Active windows use full-sample information, so they are not real time. Open: report active states by month; consider warn-live exports (used in warn-compliance) for better coverage.

## DEC-002 — Exclude 2020–21 from training

**Status:** working; implementation defective. **Related:** EXP-002, EXP-003.

- **Decision:** Drop 2020-01..2021-12 from every training sample and from forecast origins.
- **Motivation:** COVID observations would dominate VAR and DFM estimates.
- **Alternatives:** Keep the data with dummies; Lenza–Primiceri-style variance scaling.
- **Expected effect:** Post-2022 vintages train on 2000–2019 plus 2022 onward.
- **Evidence and checks:** EXP-003 found the rows are dropped before differencing and lag construction, so 2022 observations use 2019 lags.
- **Revision (EXP-005, working):** keep the calendar; WARN 2020–21 values masked as missing for SA and DFM; VAR rows t in 2020-01..2022-03 dropped (a VAR(2) row in differences uses levels to t−3); post-COVID origins start 2022-04 so conditioning rows are clear of the window (was 2022-01; 3 fewer origins).

## DEC-003 — Sector groupings

**Status:** working. **Related:** EXP-002.

- **Decision:** CES super-sectors from NAICS labels. Goods = Mining & Logging, Construction, Manufacturing. Tradable = Manufacturing, Mining & Logging, Information, Financial Activities; everything else non-tradable (including Trade, Transportation & Utilities and Professional & Business Services).
- **Motivation:** BLS goods/services convention; trade-exposure argument for T/NT.
- **Alternatives:** Mian–Sufi style industry-level tradability; wholesale as tradable.
- **Expected effect:** Mining & Logging numerator includes NAICS 11 (agriculture), but the CES denominator doesn't.
- **Evidence and checks:** The paper's T/NT list disagrees with the code (EXP-003). The groupings were chosen after seeing forecast results, so T/NT is not a pre-specified hypothesis.

## DEC-004 — Forecast evaluation tests

**Status:** working (implemented in `code/run/evaluate_forecasts.py`, EXP-005). **Related:** EXP-003.

- **Decision:** Test each WARN model against its nested benchmark with one-sided Clark–West tests (HAC lags = forecast steps − 1 = h for horizon h). Keep DM/HLN as a secondary non-nested comparison with the sign checked. Compute p-values separately for each outcome. Report 2008–17 and 2022+ separately and state that the headline model was selected from 38.
- **Motivation:** The models are nested, and the current stars are two-sided, reuse SSUR p-values for all panels and use one lag too few.
- **Alternatives:** Giacomini–White conditional tests; model confidence set across all 38 specifications.
- **Expected effect:** Changes which horizons are starred; selection caveat narrows the headline claim.
- **Evidence and checks:** EXP-003 recomputation: corrected tests make K&L + T/NT vs K&L *more* significant at h ≤ 9 on the saved errors.
- **Figure convention (2026-10-02):** a star needs both a lower RMSPE and CW p < 0.10. CW tests whether the WARN terms carry predictive content and can reject when the larger model's sample RMSPE is higher (estimation noise), so CW alone does not mean "better" (seen at h=18–24 on the EXP-002 errors).

## DEC-005 — K&L + total-aggregate control

**Status:** proposed. **Related:** EXP-003.

- **Decision:** Add `KL_Agg` (K&L WARN_hat + total CES-weighted aggregate) to the model set. Attribute gains to sectoral composition only if a split model beats `KL_Agg`.
- **Motivation:** Any one extra WARN series added to K&L captures most of the T/NT gain, so the gain may come from a second WARN measure.
- **Alternatives:** Compare with a K&L + random-split placebo.
- **Expected effect:** May remove the sectoral interpretation of the headline result.

## DEC-006 — Classification configuration

**Status:** working. **Related:** EXP-001.

- **Decision:** Use the `idxmax` accuracy row of the tuning log: `gemini-2.0-flash-001`, `bayesian_patterns.txt`, batch 20, temperature 0.0, top-p 0.5.
- **Motivation:** Best in sequential tuning on 100 notices.
- **Alternatives:** Choose by cost or robustness; tune on a larger set.
- **Expected effect:** Tuning differences are within noise (1–2 notices), so the choice matters little; what matters is reporting it correctly.
- **Evidence and checks:** Paper appendix disagrees (EXP-001). Prompt-prior source undocumented.

## DEC-007 — Same-panel aggregate benchmark instead of the K&L 28-state replication

**Date:** 2026-10-02. **Status:** proposed. **Related:** DEC-001, DEC-005, EXP-003, EXP-005.

- **Decision:** Test sector information against the aggregate WARN factor estimated from the *same* notices and states as the sector series, whatever panel is adopted (panel rule still to be decided). Keep K&L in two roles only: (a) validation, comparing the rebuilt aggregate factor with K&L's published factor (`data/raw/kl_factor/`) in levels and changes; (b) a robustness benchmark for 2008–17 origins using K&L's own pseudo-real-time factors (`data/raw/kl_replication/Sections4_5_62_Appdx/section_6_2/warn_factors_rt.xlsx`, origins 2007-12..2021-11 per its README).
- **Motivation:** The current "K&L" benchmark is K&L's state list applied to LayoffData, with thinner coverage (NY ends 2020-08, IL starts 2020-01, CO/CT 2014). Its changes correlate 0.84 with the published factor over 2008–17 (EXP-003). Sector and benchmark series currently come from differently weighted state sets, so their difference mixes composition with coverage. A same-panel benchmark isolates composition.
- **Alternatives considered:** Keep the 28-state replication as the main benchmark (recognisable "beats K&L" framing, but an approximation of K&L and confounded with coverage); use K&L's published factor directly (full-sample smoothed, so it uses future data and is unusable in pseudo-real time).
- **Expected effect:** The paper's claim becomes "sector composition adds information beyond aggregate WARN layoffs, and our aggregate signal matches K&L's", rather than "improves on K&L". Frees the panel choice to be a coverage decision. Main results would come from a run after EXP-005; EXP-005 (28 states) still shows whether the fixes changed the EXP-002 conclusions.
- **Evidence and checks:** Pending. Depends on the panel rule (candidates discussed 2026-10-02: chain-linked sector aggregates over the unbalanced panel; balanced 2006+ (10 states, ~35% of employment) and 2012+ (21 states, ~70%) panels from LayoffData and warn-live combined state by state). Reading `warn_factors_rt.xlsx` needs `openpyxl` (not yet in `requirements.txt`).

## DEC-008 — Evidence-led state sample and warn-live migration

**Date:** 2026-10-02. **Status:** proposed. **Related:** DEC-001, DEC-007, EXP-008.

- **Direction:** user favors hand-built warn-live for future project versions; profile it before replacing inputs. K&L's 28 states remain a replication comparison, rather than an eligibility rule justified by our source coverage.
- **Inventory rule (working):** distinguish observed activity, verified source coverage, reporting-policy regimes and historical availability. A no-row month is not a confirmed zero. Date roles remain separate; current scraper health and first/last notice endpoints cannot certify historical completeness.
- **Candidate designs:** long fixed (2006–2025), short fixed (2012–2025), and origin-aware expanding panel. Annual-activity screens are triage only, not final sample eligibility. Selection must precede comparing forecast gains. Future expanding eligibility requires documented usable history known at the origin, not merely elapsed months since the first notice.
- **Comparability:** aggregate and sector inputs use identical eligible notice universes, geography and classification/private-sector exclusions. No sample migration in EXP-005.
- **Aggregation:** paired-month chain-linking remains a candidate to study, not adopted; sparse cells, drift and changes in sector composition require checks.
- **Pending:** audit date-role usability and archive completeness, research policy changes, settle source matching and denominators, then choose a panel in a separate experiment.

## DEC-009 — Evidence-based establishment classification without empirical priors

**Date:** 2026-10-06. **Status:** working (EXP-009). **Related:** DEC-006, EXP-001.

- **Decision:** Replace sequential prompt/model/hyperparameter tuning with one neutral establishment-industry task. Compare Jev and a chat JSON baseline on identical masked packets. No empirical industry shares, manufacturing default, employer-wide answer reuse or prior-prediction feedback. Unknown is an explicit output.
- **Motivation:** The old prior-based prompts could impose the 2019 sector mix on other periods, suppressing the composition changes being measured. Development should fix recurring failure classes, not optimize a historical sample's industry shares.
- **Validation:** K&L remains the primary exposed continuity benchmark; its saved 924 rows lack reliable notice IDs, state and dates. Use a sparse benchmark adapter and record its limits rather than fabricate a match. Source-supported warn-live establishment labels are a separate secondary diagnostic because coded states may offer richer information. Both pools use the same strict allowlist; industry fields/free text are omitted initially. Split by employer/family, preserve reference labels separately, and do not claim exposed records are fresh holdouts.
- **Alternative:** Pool all coded notices for one reported accuracy. Rejected because information availability, label provenance and state selection differ.
- **Expected effect:** New classification outputs are versioned and separate from historical enhanced data. Probability calibration, source-text enrichment and genuinely fresh deployment-sample labeling remain subsequent experiments.
- **Checks:** packet leakage, split overlap, notice-specific caching, typed replies, unknown/failure denominators, guarded spend and resume, compatibility export totals, independent metric recomputation.
- **Supersession:** DEC-006 remains the historical configuration for EXP-001, not the new pipeline's selection rule.

2026-10-06 record correction: the classification decision originally reused DEC-008, already assigned to the state-sample proposal. It is now DEC-009; the state-sample decision remains DEC-008. Historical commit references preserve the original numbering.

## DEC-010 — Minimal chat output contract

**Date:** 2026-10-06. **Status:** superseded for new execution by DEC-012; historical replay retained. **Related:** DEC-009, EXP-010, EXP-011.

- **Decision:** New chat requests ask only for a valid sector choice and supporting evidence IDs. Confidence and probability vectors are absent for new chat runs; historical replay can still parse supplied optional scores. Jev typed outputs are unchanged.
- **Motivation:** EXP-010 produced 15 invalid generated probability distributions out of 100 chat replies; those vectors are unnecessary for a label/evidence decision and are not calibrated probabilities.
- **Alternative:** Normalize generated vectors or tune prompts until they sum correctly. Rejected because this changes unsupported numeric claims and adds tuning work unrelated to establishment evidence.
- **Checks:** Same frozen evidence/task/model; new schema tests, legacy replay, live preflight and identical-packet comparison. Validation failures stay in denominators.
- **Limit:** Sparse company/worker evidence and exposed references still cannot establish establishment-level deployment accuracy. No source-evidence enrichment is adopted by this change.

## DEC-011 — Separate candidate correspondence from verified notice identity

**Date:** 2026-10-06. **Status:** working. **Related:** DEC-009, EXP-012.

Build a new offline exact state/date/workers candidate pool rather than infer missing keys for the old 924 benchmark rows. Preserve ambiguous edges before effective-date guards, honor K&L's documented notice-date exclusions and keep reference codes separate. Snapshot row IDs do not imply notice identity; matching counts cannot certify date-role equivalence or establishment label units. Adoption and classification scoring require independent corroboration and are not part of this audit.

## DEC-012 — Require sector probabilities without abstention

**Date:** 2026-10-07. **Status:** working. **Related:** DEC-009, DEC-010, EXP-013.

User instruction: score with log loss alongside accuracy, use probabilities, and prohibit model abstention. Default new successful outputs contain probabilities over all 20 sectors and an argmax sector. Uncertainty remains in probabilities; evidence IDs may be empty when support is absent. Failures remain failures. Evaluate proper scores and worker weighting with explicit coverage; probability-weighted worker aggregation accompanies hard assignments. No calibrated-probability claim, class-prior adjustment or calibration fitting on exposed references. DEC-010 minimal chat contract is superseded for new execution, retained only for historical replay.

## DEC-013 — Keep Jev as current probability backend

**Date:** 2026-10-07. **Status:** working. **Related:** DEC-012, EXP-013.

User chose “Keep Jev only for now” after asking about DeepSeek V4.1 Flash. Use `typesafe/jev-1.13` for current probability work. GPT-4.1-mini probability preflight failed simplex validation and its pilot stopped; no replacement model sweep. DeepSeek `deepseek/deepseek-v4.1-flash` is listed in the fresh OpenRouter catalog, but has not been tested here and receives no paid requests. Generic chat support remains available for a separately specified future comparison. This is a scope choice, not proof of superior calibrated probabilities.

## DEC-014 — Derive Jev hard labels from probabilities; diagnose provider choice

**Date:** 2026-10-07. **Status:** working. **Related:** DEC-012, EXP-014.

For Jev's mandatory probability contract, response acceptance depends on valid typed sector values and a valid probability vector, not agreement between its separate provider choice and argmax. Hard labels derive from the operational vector with deterministic taxonomy-order ties; retain provider choice and agreement/rounding diagnostics. Chat and legacy replay keep consistency checks. Quantization-aware loss intervals describe a closed ±0.005 rounding assumption without altering probabilities, exact/clipped scores or worker allocations. No label-informed acceptance, smoothing or fitted calibration.

## DEC-015 — Bounded definitions comparison and fixed probability sensitivity

**Date:** 2026-10-07. **Status:** working (diagnostics only). **Related:** EXP-015, DEC-012/013/014.

Treat K&L labels as benchmark ground truth (user clarification). Test one fixed Jev taxonomy-definition profile on identical packets, preserving label-only default. No employer-specific error rules, prompt search or empirical industry-share priors. Examine predeclared uniform-mixture probabilities at epsilon0,.01,.05,.10 in separate offline diagnostics; do not select/adopt a mixing strength from exposed benchmark scores or call it calibration. Positive mixing preserves NAICS argmax and trades probability sharpness for finite zero-label loss. Current production behavior is unchanged until an explicit adoption decision.

EXP-015 result: definitions failed to improve NAICS accuracy, Brier or log loss in the paired 100-notice sample; retain the label-only default. All fixed-mixture settings are reported separately. No epsilon selection or production probability change. Next accuracy work should add richer notice evidence.

## DEC-016 — Realistic notice validation from corroborated K&L/warn-live matches

**Date:** 2026-10-07. **Status:** working. **Related:** EXP-016.

Use original K&L labels as truth after label-independent exact notice matching to immutable warn-live rows. The K&L CSVs lack employer/site identity, so require mutually unique state/notice-day/worker candidates plus exact independently reported effective day, excluding known month-only roles, contradictory chronology and unresolved updates/scope conflicts. These are working corroborated matches, not proof from a shared agency ID. Retain all unmatched/ambiguous source rows and provenance. No 2019-only cohort.

Build a rich source-evidence schema and a paired employer/worker ablation. Only observed notice information enters rich requests; derived company/industry enrichments and reference codes remain outside. Extract explicitly identified raw agency text, never dump source_details wholesale. Freeze employer groups, exclude prior sparse-benchmark employers, and sample one notice per new test group deterministically without sector balancing. Retain full matched data and all exclusions. Primary owns source/ledger/Git, paid trial allocation follows feasible-pair and dry-run review.

DEC-016 sampling correction (user2026-10-07): prior exposure and dev/test partition are unnecessary blanket restrictions for this unfitted public-reference benchmark. Retain all1152labeled matches, flagprior exposure; allow explicitall-labelled one-per-employer-group sampling acrosspartitions. Previousnew-test rule remains reproducible for original94-notice diagnostic. No extra paidrerun.

## DEC-018 — Full frozen classification benchmark

**Date:** 2026-10-07. **Status:** adopted for this evaluation. **Related:** EXP-018.

Run the unchanged classifier on all 1,152 matched K&L labels. Prior prompts/results were inspected, so this is a public reference benchmark rather than an untouched test set. Keep every notice in evaluation and resample employer groups for descriptive sampling stability. Report state, source industry/address availability and prior exposure separately; no fitted probability calibration, error-specific prompting or cross-sample claim of richer-evidence benefit. Any model changes informed by this benchmark require separate evaluation evidence.

## DEC-019 — Complete source classification under one registered campaign

**Status:** adopted for production execution. **Related:** EXP-019.

All88305frozen warn-live notices use the unchanged Jev labels/probability contract; no employer-level cache, reference prior or abstention. Exact1152priorresponses reused only after source/request/parser/response/usage revalidation. Eight HTTP workers share one durable SQLite coordinator and one project-wide USD10allocation. Known nonnegative costs settle reservations; ambiguous costs hold them. Single attempt pernotice; halted/ambiguous attempts are never silently resent.100new-attempt canary passed before full continuation.

## DEC-020 — Source-supported descriptive signal rebuild

**Status:** working. **Related:** EXP-020.

29-state2015+ modern panel and13-state2006+ long comparison selected from reporting-date archive support, independent of labels and factor outcomes. K&L28is a diagnostic geography reference; its updated21-state balanced total and day-date exclusions do not define our new source support. Unknown coverage is not certified completeness. Notification-reference date preserves original basis; notice-date-only sensitivity uses the same geography.

Expected industry worker mass drives matched employment-normalized inputs; exclude NAICS11/92mass without renormalization, and preserve source ownership ambiguity. Ten CES employment sectors must all be positive/observed; direct private total checked against theirsum. Conservative flagged source-report-year exclusions use notification-year proxies with unresolved supplementary completeness. Explicit amendment and cross-state-scope ambiguity mask entire affected cells; missing worker/classification rows also mask cells. Empty admitted archive months with noeligible rows are observed-archive zeros only when no unresolved excluded activity exists. Save exclusion waterfalls/support plots.

One-factor AR1EM with observed masks, log1p intensity, calendar effects and standardization; no lost zeros or silent SA/model fallback. Residual state tradable share after removing calendar/aggregate effects gives one composition factor. Smoothed full-sample descriptive estimates are not a forecast improvement test. Historicalforecastinputs preserved; no second active copy of the same analysis pathway.

DEC-020 estimatorimplementation correction (beforeempiricalresults): fixedstationarypriorN(0,1) requires constrainedAR1transition Mstep withQ=1-a², notunconstrainedinnovation-estimationfollowed byiterativeloading rescaling. Globalcubic-stationarypoint/boundary search restricted[-0.999,0.999] preservesexpected-objectiveimprovement, withmaterialobserved-likelihooddecrease guard. InitialunitPCA ARmayclipinto thedeclaredbox; this isinitializationonly andreported. Independentreviewconfirmedmath;11numericaltests passed.

DEC-019 provider-funding checkpoint: cumulativebudgetauthorization isdistinctfromavailableOpenRoutercredits. Futurecredit-halt clearance requires explicitfunding-restored assertion andread-onlypositive-account-balance verification, retainsdeclined-attemptcaps/receipts, andresumesonlypendingjobs underunchangedfrozenrequestidentity. Nootherhalt isclearedautomatically.

## DEC-021 — Required source worker-field support (2026-10-07; working)

For employment-normalized WARN state panels, require at least one reference-dated notice in the selection window with a finite, nonnegative worker count. Zero counts qualify; there is no positive-layoff minimum or classification/industry criterion. Annual reference-date archive presence remains required and coverage limitations remain masked. All202Oklahomanotices have blank workers, so excludeOK fromworker-based28-state2015+/12-state2006+panels while retainingfullsourcecoverage/exclusiondiagnostics. The first29/13-stateextract ispreserved: intensitymodelsconverged butcompositionfailedonOK andpooledrateswere dilutedbyunmeasurable-state denominators. Source-only correction independentlyreviewed, discoveredafterfirstextract; exploratoryratherthanpre-registered. No compositionestimatorfallback. SeeEXP020.

## DEC-022 — Rebuilt origin comparison protocol

**Date:**2026-10-07. **Status:** working. **Related experiments:** EXP-025.

- **Decision:** Origin-truncated unlogged intensity and residual-share factors; exact archived K&L signals separately. Mask unidentified origin-state share regressions using only count/rank; preserve source workers/state universe.
- **Motivation:** Prevent full-sample factor leakage and redundant share coordinates; sparse state columns cannot necessarily identify historical composition regressions.
- **Alternatives considered:** Strict descriptive state regression failure remains default; forecast-specific explicit masking retains minimum-two-informative-state factor requirement. No future state reselection.
- **Expected effect:** Conditional pseudo-real-time reconstruction, not historical-release replay.
- **Evidence and checks:**202tests, future poisoning,918converged fits and1131comparisons pass. Early OLS VAR instability blocks historical claims. K&L window, exact separation estimator and macro vintages differ; authentic K&L factor inputs are not a full replication.
- **Supersession:** New experiment required to restore faithful K&L benchmark and specify stable short-history extension before main-paper historical inference; no predictive specification adopted.

## DEC-023 — Warn-live-only historical ragged extension

**Date:**2026-10-07. **Status:** working. **Experiment:** EXP-026.

Extend our own WARN notice signals to1996-07 using warn-live probabilities and verified state CES denominators; K&L is a historical-span/descriptive comparison only. Do not merge K&L or legacy records. Require24 eligible activity months per state over the full descriptive window; admit gaps as missing rather than requiring annual continuity. Quiet-month zeros are conditional on a state's reference-date span and reference-year activity, outside explicit coverage limits, with common complete workers/classification/scope/CES support. This is an exploratory archive-availability assumption, not a completeness certificate. Preserve frozen balanced2006/2015panels. Retain the existing intensity transformation to isolate panel changes; unidentified composition regressions remain missing with reasons. Full-sample state selection, seasonal estimates and factor smoothing do not identify a real-time information set.

## DEC-024 — Historical forecast rerun design (2026-10-07; working)

EXP-027 uses origin-specific24-activity-month state admission and source/CES support from July1996; no future rows establish historical quiet-month availability. Fixed137-calendar-month VAR inputs match section6.2 K&L window length; full prior history estimates factors. Four-group composition uses worker shares with the same support as aggregate, avoiding unnecessary group employment pulls. Exact continuous-time separation replaces the approximation. Preserve October2 macro values from2000 onward and append a documented pre2000 FRED retrieval. Same origins/horizons as EXP-025; report stability diagnostics without outcome-selected exclusions. Current vintage/coverage assumptions preclude authentic release replay.

## DEC-025 — Count-scale common-component sensitivity (2026-10-07; working)

User requested a K&L-like hat adjustment. EXP-028 fits logged positive expected workers on the same origin support, subtracts prior log-calendar effects, and sums exp(state mean + state std × loading × factor) over a fixed informative origin universe. This is a reconstructed seasonally adjusted common component without a Jensen correction, not expected total layoffs; historical missing cells are model imputations. Zeros are missing for the log fit; positive fractional expected workers retained. Compare factor/hat levels and changes, without selecting the best specification after viewing outcomes. Baseline nesting gets CW; comparisons to the original aggregate or between alternative one-predictor controls are nonnested with DM only. Default rate pipeline unchanged.

## DEC-026 — Sector augmentation of WARN-hat (2026-10-07; working)

EXP-029 adds existing T/NT and three four-group share factors to CountHat_Change (primary) and CountHat_Level (sensitivity). Reuse the prior origin-fitted sector signals, including rate-aggregate partialling, to isolate augmentation. Each model retains exactly its benchmark's macro and hat columns; test nesting with CW. Freeze all four additions before results. No period-dependent winner selection or default adoption.

## DEC-027 — Combined aggregate complementarity trial (2026-10-07; working)

EXP-032 adds archived K&L WARN-hat differences to own count-hat changes (primary) and levels (sensitivity), then adds existing four-group composition. Historical2009–2017 exact archived origin intersection only. Test combined versus each single aggregate and sectors versus combined with CW; compare single aggregates nonnested with DM. Keep windows, features and sources fixed; no outcome-selected winner or default change.

## DEC-028 — Incremental classification after a warn-live refresh (2026-10-29; working)

**Date:** 2026-10-29. **Status:** working. **Related experiments:** EXP-033, EXP-034.

- **Decision:** After a refreshed warn-live export, send to the classifier only (a) new notice keys and (b) retained keys whose rich evidence packet changed in any field other than the volatile register metadata `current_version`, `is_amended`, `is_temporary`, `timing_qc`, `source_status`, `notification_reference_date`, `notification_reference_date_basis`. Every other notice keeps its earlier prediction, packet hash and run fingerprint. Paid campaigns run in sequence: the earlier campaign is closed in the project ledger at its reviewed cumulative total, and the next registers with exactly that total as prior spend.
- **Motivation:** The user asked to "re-run the industry classification as needed". Re-sending all 96,456 notices would cost about $5.5, more than the remaining $4.84 of the $10 authorization, and most packet changes are version counters and amendment/temporary flags that do not describe the establishment's activity. The fixed ledger allowed only one campaign.
- **Alternatives considered:** Re-send every notice whose packet hash changed (57,424 notices, about $3.3, would leave little budget and mostly re-buys identical activity evidence); classify only new keys (ignores 2,393 notices whose agency industry, reason or layoff-type text changed); strip volatile fields from packets (changes the EXP-019 request contract and would force a full re-send).
- **Expected effect:** The combined table mixes predictions made from EXP-019 packets and from current packets. For metadata-only rows the activity evidence is identical; the date-role fields that changed (notification reference) are used downstream for dating, not by the classifier's activity task. No accuracy or calibration claim changes.
- **Evidence and checks:** EXP-034 field-change counts; subset packets equal full-bundle packets; combined table checks in `combine_predictions.py`. Ledger rules tested in `code/tests/classify/test_classification_journal.py`.
- **Supersession:** none.

## DEC-029 — Descriptive component hats from the refreshed register (2026-10-29; working)

**Date:** 2026-10-29. **Status:** working. **Related experiments:** EXP-033, EXP-035, EXP-028.

- **Decision:** For descriptive charts only, build each component (headline TotalWARN, CES Aggregate, Tradable, Nontradable, Closure, MassLayoff) as its own count-scale hat with the EXP-028 construction on a fixed state panel. Headline notices follow the register's headline rule (blank `headline_excluded`). Long panel: states with headline notices in every year 2006–2026 and no register known-source gap. Closure/layoff panel: the long-panel states with at least 90% of headline notices type-labelled every year; cells with any unknown-type notice are missing. Sensitivities: 2010 start; hard-argmax tradable split.
- **Motivation:** The user asked for headline, T/NT and closure/layoff series "preferably in warn hat units". Separate hats keep each component in K&L's units. The type labels exist only in about 20 states and fully only in 6 over 2006–2026 (EXP-033).
- **Alternatives considered:** Split the aggregate hat by raw component shares (adds up by construction but is not a common component of the component); rate factors per CES employment (not hat units); allocating unknown-type notices to closure/layoff (no basis); the EXP-020 amendment-only exclusion (keeps notices the register marks non-WARN, rescinded or averted).
- **Expected effect:** Component hats are not additive; the gap is reported. The closure/layoff panel is small (6 states) and describes those states only. Full-sample calendar effects and parameters use future data; these series are never forecast inputs.
- **Evidence and checks:** EXP-035 planned checks.
- **Supersession:** none.

## DEC-030 — Component-hat forecast evaluation design (2026-10-29; working)

**Date:** 2026-10-29. **Status:** working. **Related experiments:** EXP-036, EXP-005, EXP-029, EXP-031, EXP-032, EXP-035.

- **Decision:** Evaluate origin-fitted tradable and closure count-hats as additions to our own aggregate count-hat (closure also beyond a same-subpanel headline hat), with placebo-rank Clark–West p-values from 100 fixed permutation draws as the primary inference (Holm across 8 primary contrasts: T and C × flow-identity unemployment and payroll change × h = 3, 6), plus a 2011–17 non-reversal and a recent-period non-reversal rule. Forecast notice universe for all models: drop amendments, unresolved multi-site/region scope and agency `non_warn` filings; keep notices whose only labels are after-the-fact outcomes. Coverage limits from the register's known-source-gap flags. Labelled subpanel re-derived per origin from the three previous complete years (at least 12 notices and 90% type-labelled each year).
- **Motivation:** The user asked how to evaluate the component series "properly" relative to the original WARN-hat predictions and approved the proposed design. EXP-003/EXP-005 showed a "sector" gain can come from adding any second WARN series; placebos and the Sub control target that. An architect simulation showed asymptotic Clark–West over-rejects (7–10% at 5%) in this rolling-window design. EXP-031 found historical gains concentrated in 2009–10.
- **Alternatives considered:** K&L as primary benchmark (EXP-032: own hat at least as good; K&L kept for continuity); T and NT replacing Agg (non-nested, reintroduces the confound); Bernoulli employer-group placebos (distort zero-cell sparsity; rejected); asymptotic Clark–West as primary (oversized); amendment-only universe (admits 2,188 non-WARN filings concentrated in new archives); headline rule as primary (uses after-the-fact outcome labels).
- **Expected effect:** Forecast inputs change versus EXP-027–EXP-032 (new snapshot, universe and coverage limits), so the aggregate benchmark is re-estimated; older results are not mixed in. The closure contrast covers 8–16 labelled states only and may be declared underpowered by the pre-run power check.
- **Evidence and checks:** EXP-036 planned checks; architect review summary in the EXP-036 note.
- **Supersession:** none.

### DEC-030 amendment 1 — Placebo draws 999 and OSCAR execution (2026-10-29; before any results)

- **Rule:** R = 999 placebo draws (seeds as before), so the smallest placebo p is 1/1000 and the smallest Holm-adjusted p over the 8 primary contrasts is 0.008. The full run executes on OSCAR as a Slurm array over origin shards (`run_forecasts.py --origin-shard i/N`), followed by one assembly pass; everything else in DEC-030 is unchanged.
- **Motivation:** A synthetic test of the evaluation script showed that with R = 100 the smallest attainable Holm-adjusted placebo p is 8/101 = 0.079, so the prespecified rule (adjusted p < 0.05) could never be met; at least about 160 draws are needed. Ten times the placebo fits (about 4–13 minutes per origin locally) makes the laptop run roughly 20 hours; the user suggested OSCAR (2026-10-29: "it may be faster to run the full suite on oscar, like we do for analysis in warn_event_study").
- **Alternatives considered:** R = 200 (minimum adjusted p 0.04, leaving almost no room); fewer primary contrasts (changes the registered question); unadjusted placebo p (ignores multiplicity).
- **Effect on estimand or sample:** none; inference resolution only. No forecast results had been read; pilots reported only runtimes, counts and convergence.

## DEC-031 — Scope of the revised paper (2026-11-01; adopted)

**Date:** 2026-11-01. **Status:** adopted. **Related experiments:** EXP-037, EXP-036, EXP-035, EXP-018.

- **Decision:** The revised paper keeps the original five-section structure and question but reports: the 2026-10-29 warn-live snapshot; Jev probability classification with K&L-benchmark accuracy at NAICS, CES and tradable/nontradable level; the count-scale aggregate WARN-hat and the tradable WARN-hat; forecasts from `exp036_full` shown under two benchmarks, the macro-only VAR and our own aggregate WARN-hat, with persistence and K&L's archived hat for reference; the tradable contrast judged by the prespecified placebo-rank test. Closure/mass-layoff series and contrasts, tradable-share series, four-group composition and K&L/own-hat combinations are left out of this version. Code and paper material used only by the superseded LayoffData/Gemini pipeline is retired.
- **Motivation:** User, 2026-11-01: "preserve the structure and spirit of the original paper but use these updated notices and the warn hat version of the series"; "focus on building around the tradable hat series. Let's leave out the closures/mass layoffs stuff for now. and let's have two versions of the benchmark for intuitivion: one relative to the macro only, and one relative to our aggregate hat series. let's remove any stuff that isn't relevant for this version of the paper"; "let's incorporate code clean up here as well. and don't forget to include the T/NT classification split accuracy as well." The user declined the tradable-share series ("let's skip it then for this version") after the existing rate-factor share model was slightly worse.
- **Alternatives considered:** keep K&L as the only benchmark (confounds a better aggregate with the split, EXP-005); report the closure contrast (user excluded it); a tradable-share series (declined); a new paper structure (user preferred the original).
- **Effect on estimand or sample:** none on estimates; the paper's headline changes from "sector composition improves forecasts" to "our aggregate WARN-hat improves historical unemployment forecasts; the tradable split adds no more than random splits of the same notices".
- **Supersession:** none.

## DEC-032 — Breadth-versus-scale paper direction, real-time firm cleaning, and evaluation gates (2026-12-01; adopted)

**Date:** 2026-12-01. **Status:** adopted. **Related experiments:** EXP-038, EXP-039, EXP-037, EXP-036.

- **Decision:** Refocus the paper around **layoff breadth versus layoff scale** ($\ln W_{s,t} = \ln N_{s,t} + \ln \bar{w}_{s,t}$): testing whether macroeconomic information in WARN notices comes from diffuse employer/spatial breadth (`FirmHat`, `CountyHat`, `SectorBreadthHat`) rather than headcount scale (`AggHat`, `AvgSize`).
  1. **Primary firm identifier (`firm_id_clean`):** Deterministic, contemporaneous string normalization computed solely from `employer_name` on the notice (zero 2026 external entity-resolution look-ahead; strips store numbers, site suffixes, DBA tags, and corporate suffixes). Require a thorough real-notice audit of false splits and false merges against `normalized_name` and `employer_key`, locked in a unit-test fixture before any outcome regressions. Retain `employer_key`, unstripped `normalized_name`, and workplace `county_fips` (`CountyHat`) as explicit sensitivities.
  2. **Paper architecture:** Keep one national forecasting exercise (DFM + labor-flow VAR, including direct `ln_find` and `ln_sep` mechanism forecasts), motivated by a tight 1–2 table **state-panel mechanism section** (in-sample predictive decomposition with SA state CES payrolls and SA state LAUS unemployment, state + year-month FEs, full admissible panel including zeros, Driscoll–Kraay and two-way clustered SEs—not a second state-level forecasting horse race). Keep strict boundary from sibling project `warn_event_study/`.
  3. **Role of LLM industry labels:** Retain EXP-034 LLM classifications for private-sector CES scope (excluding NAICS 11 & 92) and as a secondary cross-industry breadth index (`SectorBreadth = 1/HHI_sector`); condense EXP-036's tradable null into one contrast paragraph plus a concise appendix note.
  4. **Real-time & leakage discipline:** Fix the inaccurate K&L-vintage description in `paper/final-paper.tex` (line 155 etc.; K&L's `warn_factors_rt.xlsx` is a Dec 2021 retrospective compilation truncated at $T-1$, 100% lag-0 synchronized with `warn-live` across all 19 shared 2006–2010 states). Include a uniform $T-2$ publication-lag sensitivity (`--warn-lag 1`) and full origin-dated ALFRED macro vintages across both `2009–2017` (on-disk K&L ALFRED files) and `2022–2026` (FRED API).
  5. **Phased stop/go gates:** Pause at Gate 1 (after EXP-038 state-panel mechanism) and Gate 2 (after EXP-039 core national forecast run) before committing to OSCAR permutation runs (`PseudoAgg_r`) and a full paper rewrite.
- **Motivation:** Exploratory diagnostics on 2026-12-01 showed `AvgSize` is near white noise ($\text{AR}(1) \approx 0.05\text{–}0.11$) yet drives ~77–81% of monthly variance in total worker changes, whereas `Firms` and `Counties` have stronger cross-state co-movement and persistence; an exploratory NSA state CES check suggested `Firms/E` dominated `AvgSize` in 2006–2019 but had zero-selection and 516-FE overfitting flaws needing a clean SA panel test. User, 2026-12-01: "The diffusion aspect is pretty interesting. 10 different 100 person firms closing might have different implications than 1 1000 person firm closing"; "I'd like you to carefully plan out this new direction for the paper"; "we should be very thorough with real-time name cleaning and do some testing with real examples"; "also for vintage scope, shouldn't we in theory use a vintage as of a given date for each test?"; "yes" (approving the finalized plan).
- **Alternatives considered:** Adding a full state-level forecasting horse race alongside the national VAR (declined by user as disconnected); using `employer_key` as primary (risks 2026 M&A/survivorship look-ahead); using raw `normalized_name` as primary (inflates firm counts +9.6% via store/site suffixes); limiting ALFRED to 2009–2017 only (user preferred consistent origin-dated vintages across all test periods).
- **Effect on estimand or sample:** Introduces new pre-registered breadth estimands (`FirmHat`, state-panel breadth/scale decomposition) in EXP-038/EXP-039; does not alter frozen EXP-036/EXP-037 outputs.
- **Supersession:** Proposed direction pending Gate 1 and Gate 2; DEC-031 remains the record of EXP-037.

## DEC-033 — Two-gate test of sector-level CES payroll forecasting and bottom-up aggregation (2026-12-01; proposed)

**Date:** 2026-12-01. **Status:** proposed. **Related experiments:** EXP-040, EXP-036, EXP-021, EXP-024.

- **Decision:** Test industry WARN factors on *own-sector* national SA CES monthly log payroll growth ($g_{j,t} = 100 \cdot \Delta \ln E_{j,t}$) before attempting bottom-up aggregation to total private payrolls. Primary 2-way partition: Goods (`USGOOD`) vs. Private Services (`CES0800000001`); secondary exploratory 4-way partition: EXP-024 four groups. Gate 1 benchmarks `Agg+Own` against nested `Agg` (both on the same 137-month rolling VAR(2) with `[ln_find, ln_sep, d_ln_ur, ln_uic, g_j]` and `AggHatChange`) over historical 2009–17 origins at $h \in \{3, 6\}$ with Holm-adjusted one-sided Clark–West $p < 0.05$ across the 4 primary cells plus 2011–17 (< 1) and 2022+ (≤ 1.05) non-reversal rules. Gate 2 (bottom-up aggregation with $T-1$ CES weights + random-split placebo) runs only if Gate 1 passes.
- **Motivation:** Cross-decade goods-to-services reallocation causes fixed sector WARN factors to have a drifting reduced-form mapping to aggregate outcomes (EXP-021, EXP-036). Forecasting sector-$j$ payrolls directly and aggregating via known $T-1$ CES weights handles employment reallocation without time-varying VAR parameters, while Gate 1 checks whether own-sector WARN adds signal beyond the aggregate WARN factor before investing in Gate 2 and OSCAR placebos. User (2026-12-01): "What about industry factor to predict industry CES, and then aggregating?", "yeah god ahead", "up to you".
- **Alternatives considered:** Tradable/Non-Tradable as primary 2-way split (retained as a possible follow-up, but Goods/Services maps directly to BLS `USGOOD`/`CES0800000001` and the goods-to-services reallocation question); 10 CES supersectors (too sparse in WARN cells and lower ~72% LLM accuracy); jumping straight to bottom-up aggregation without Gate 1 (risks confusing forecast-averaging variance reduction with own-sector WARN signal).
- **Expected effect:** New sector-payroll forecast estimand in EXP-040; does not alter frozen EXP-036–EXP-039 outputs.
- **Evidence and checks:** EXP-040 Gate 1 completed (2026-12-01): all 4 primary `Agg+Own` vs `Agg` cells null (Holm $p \ge 0.417$), stopping at Gate 1. Exploratory `Own_vs_Agg` shows `ServicesHat` alone beats `AggHat` on Services payrolls (2011–17 ratio 0.857, DM $p = 0.030$).
- **Supersession:** Stopped at Gate 1; any future bottom-up test using `Own_j` without `AggHat` needs a new decision.

## DEC-034 — Two-stage test of `Own`-only bottom-up payroll forecasting in level differences across 2-, 4-, and 10-sector splits (2026-12-01; adopted)

**Date:** 2026-12-01 (adopted 2026-12-02 after Stage 1, 2A, and 2B PASS). **Status:** adopted. **Related experiments:** EXP-041, EXP-040, EXP-036.

- **Decision:** Test pure `Own`-only bottom-up payroll aggregation (sector-$j$ WARN-hat forecasting sector-$j$ monthly job change `d_emp_j` in thousands, summed across sectors) across three exact CES partitions: 2-way (Goods/Services, primary), 4-way (EXP-024 groups), and 10-way (all 10 BLS CES private supersectors), benchmarked against in-run `Direct_Agg` (same Dec-1 `USPRIV.diff()` vintage) and `BottomUp_Agg` / `BottomUp_Macro`. Run Stage 1 locally without placebos first; proceed to Stage 2 (OSCAR employer-block permutation placebos) only if Stage 1 meets the pre-set pass rule (beats `Direct_Agg`, `BottomUp_Agg`, and `BottomUp_Macro` historically at $h=3$ or $6$, 2011–17 ratio < 1, and 2022+ ratio ≤ 1.03).
- **Motivation:** EXP-040's exploratory addendum showed `two_way_Own` beat `Direct_Agg` by 6.5–8.4% historically ($p = 0.0007\text{–}0.021$) by keeping Goods layoff noise out of the Services VAR, while all log-growth bottom-up models lagged 2–5% in 2022+. Using `d_emp_j` (thousands) ensures exact linear additivity and apples-to-apples units with `Direct_Agg`, and adding the 10-way supersector split tests whether finer industry granularity improves or degrades accuracy before investing in OSCAR placebos. User (2026-12-01): "2, and potentially trying a further split", "yes".
- **Alternatives considered:** Keeping log-growth `g_sector` as primary (introduces exponential extrapolation mismatch vs `Direct_Agg` in 2022+); hand-picked 6-way split (arbitrary; 10-way tests the exact BLS supersectors); running OSCAR placebos immediately before checking `d_emp_j` and 10-way locally (wasteful if 2022+ lag persists or 10-way fails).
- **Expected effect:** New Stage 1 bottom-up payroll estimand in EXP-041; frozen EXP-036–EXP-040 outputs unchanged.
- **Evidence and checks:** EXP-041 completed (2026-12-02): Stage 1 PASS (`two_way_Own` `0.920`/`0.908`, `four_group_Own` `0.917`/`0.905`, `ten_way_Own` unstable in 2022+); Stage 2A PASS (`two_way_Own` lowest RMSPE of all 19 models in 2009–17, beating `direct_Agg`, `direct_BVAR_Agg`, `direct_ARUIC_Agg`, and `Trailing12m`); Stage 2B OSCAR random-split placebo PASS ($R_{\text{comp}}=356$: OLS placebo $p = 0.0056$/$0.0392$ at $h=3,6$; BVAR placebo $p = 0.0056$/$0.0252$, DM $p = 0.0028$/$0.0056$; holds in 2011–17 and 2022+).
- **Supersession:** Supersedes DEC-033's `Agg+Own` Gate 1 direction for bottom-up payroll testing.

### DEC-034 amendment 1 — Tough payroll benchmarks before OSCAR placebos (2026-12-02; before Stage 2 results)

- **Rule:** Split EXP-041 Stage 2 into Stage 2A (local tough-benchmark check: Minnesota-prior BVAR(2) with $\lambda = 0.2$, lean AR(2)+`ln_uic` VAR, and trailing 12-month mean for `direct`, `two_way`, and `four_group` in `d_emp`) and Stage 2B (OSCAR employer-block random-split placebos, $R = 499$, conditional on `two_way_Own` beating the tough direct benchmarks in Stage 2A).
- **Motivation:** Unregularized OLS VARs overfit payrolls in expansions; a payroll-headline claim requires beating standard shrinkage (Minnesota BVAR) and lean `AR + ICSA` benchmarks before investing in OSCAR placebos. User (2026-12-02): "So the flows model is thought of as best in calss for UR forecasts, but what's the equivalent for payrolls?" → "ok go ahead".
- **Alternatives considered:** Going straight to OSCAR placebos against the OLS flows VAR only (leaves open whether shrinkage alone explains the gain).
- **Effect on estimand or sample:** Same 159 origins, same `d_emp` target; adds regularized and lean benchmarks as a gate before Stage 2B.

## DEC-035 — Submission-readiness confirmatory checks for bottom-up Goods/Services payrolls (2026-12-02; adopted)

**Date:** 2026-12-02. **Status:** adopted. **Related experiments:** EXP-042, EXP-041, EXP-018, EXP-036.

- **Decision:** Before rewriting `paper/final-paper.tex` around the EXP-041 bottom-up payroll result, execute four pre-registered confirmatory checks in EXP-042: (A) Goods/Services and 4-group K&L benchmark classification accuracy from saved `exp018_full_scores.json`; (B) clean 999-draw employer-block random-split placebos for `two_way` (primary) and `four_group` (secondary) using Bug-1-fixed `sector_placebo.py` and exact optimized `dfm_em.py`; (C) uniform $T-2$ WARN publication-lag sensitivity (`--warn-lag 1`); and (D) origin-dated ALFRED real-time CES payroll vintage check across 2009–17 and 2022–26.
- **Motivation:** EXP-041 Stage 2B lost 143/499 draws to a floating-point clipping bug, Goods/Services classification accuracy has not yet been reported alongside NAICS/CES/T-NT, and real-time publication lags and CES benchmark revisions are the primary methodological caveats for journal submission. User (2026-12-02): confirmed all four checks ("4. yes") after codebase cleanup.
- **Alternatives considered:** Rewriting the paper directly on the 356-draw EXP-041 placebos and current-vintage FRED CES (leaves avoidable referee objections on placebo completion, $T-2$ timing, and real-time CES revisions).
- **Effect on estimand or sample:** Preserves frozen EXP-041 outputs; adds 999-draw inference resolution, Goods/Services accuracy metrics, $T-2$ lag cutoff, and real-time ALFRED vintage training panels.

## DEC-036 — Paper and presentation scope for the bottom-up Goods/Services payroll revision (2026-12-02; adopted)

**Date:** 2026-12-02. **Status:** adopted. **Related experiments:** EXP-043, EXP-042, EXP-041, EXP-037, EXP-036, EXP-018.

- **Decision:** Revise `paper/final-paper.tex` and `paper/presentation.tex` around the verified bottom-up Goods/Services private payroll forecasting result (`two_way_Own` in thousands `d_emp_j`, aggregated `Goods + Services = USPRIV`) backed by: (i) K&L-benchmark classification accuracy across all five granularities (highlighting private-CES Goods/Services at 87.6% notice / 89.4% worker accuracy); (ii) the EXP-036 direct-VAR aggregate & tradable-composition exercise (showing why adding sectoral WARN directly to an aggregate VAR fails 999-draw placebos); (iii) bottom-up payroll comparisons against `direct_Agg`, `two_way_Agg`, `two_way_Macro`, Minnesota BVAR, `AR+ICSA`, and `Trailing12m` across 2009–17, 2011–17, and 2022–26; (iv) clean 999-draw employer-block random-split placebos (`two_way` primary in main text; `four_group` and `ten_way` granularity comparisons in main/appendix); and (v) real-time robustness under uniform $T-2$ WARN lag (`exp042_warnlag1`) and origin-dated ALFRED CES vintages (`exp042_alfred`, final and 3rd-print realizations). Fix the inaccurate EXP-037 description of K&L's archived real-time WARN series (K&L's `warn_factors_rt.xlsx` is a Dec 2021 retrospective compilation truncated at $T-1$, not live 2009 scrapes). Generate all new figures, booktabs `.tex` fragments, and `paper_numbers.json` into new `exp043/` output folders without overwriting frozen `exp037/` outputs.
- **Motivation:** User (2026-12-02): approved Phase 3 ("go for it") after all four EXP-042 checks passed and were independently verified.
- **Alternatives considered:** Keeping EXP-037's tradable-null framing (outdated after EXP-041/042); omitting the EXP-036 direct-VAR tradable null or 2022–26 neutral results (would weaken empirical transparency and hide the economic contrast between direct composition and bottom-up aggregation).
- **Effect on estimand or sample:** None on estimates; strictly synthesizes frozen, verified EXP-018, EXP-033, EXP-035, EXP-036, EXP-041, and EXP-042 outputs.
- **Supersession:** Supersedes DEC-031 and DEC-032 for the active manuscript scope; frozen `exp037/` outputs remain intact.
