# Verification record

Execution evidence for checks. A check listed here ran; anything else is unverified.

## 2026-10-02 (EXP-003 audit, from saved outputs at `c68dfdb`)

| Check | Outcome | Scope |
|---|---|---|
| Recompute SSUR relative RMSPE from `forecast_errors.csv` | Matches paper: 12.0% vs 7.3% at h=0–6; 4.66 pp; 6.29 pp at h=5 | Arithmetic of saved errors only |
| Recompute DM/HLN p-values, K&L + T/NT vs K&L, h=1–5 | 0.019, 0.023, 0.050, 0.070, 0.081 (match paper) | Reproduces the paper's code, which EXP-003 found defective |
| Origins per model | 167 for all 38 | Equal evaluation samples |
| Rebuilt WARN_hat vs K&L published factor | Level corr 0.987; change corr 0.965 (0.844 over 2008–17) | Full-sample estimate, not per-vintage |
| Classification accuracy from `test_predictions.csv` | 76.4% NAICS; 80.5% CES; 88.3% T/NT; 90.9% G/S | 924 test notices, 2019 only |
| FRED USPRIV cross-gap difference | Jan-2022 − Dec-2019 = −1,111k vs 2017–19 SD 71k | Confirms COVID-gap defect size (current FRED vintage) |

## 2026-10-02 (EXP-004 layout migration)

| Check | Outcome | Scope |
|---|---|---|
| Rebuild clean, aggregates, SA series, national aggregate, paper tables before vs after move | 15 CSV/TeX files byte-identical | Same fresh environment; FRED/BLS/LLM steps not run |
| Rebuilt aggregates vs `c68dfdb` committed copies | 6 identical; `warn_sa_series`, `warn_national_aggregate` differ ≤1.5e-9 relative | Library-version float noise |
| `.venv/bin/python -m unittest discover -s code/tests` | 10 tests OK | Repository hygiene rules |
| Shared lists in `code/lib/sectors.py`, `geography.py` vs originals | Identical, same order | Constants used by forecasts |

## 2026-10-02 (EXP-005 full run `2026-10-02_full`, code `caf5bb9`)

| Check | Outcome | Scope |
|---|---|---|
| Unit and hygiene tests | 20 OK | `code/lib/var_model.py`, `forecast_tests.py`, repo rules |
| Origins per model | 164 for all 39 models | Equal evaluation samples |
| Failure diagnostics | 0 DFM/VAR/model-skip; 20 SA failures, all in states excluded by the 36-month rule | `run_diagnostics.csv` with series names |
| 2008–17 forecasts vs EXP-002 | median abs. diff 0.0007 pp, max 0.215 pp; Baseline also moves | Attributed to FRED revisions (realized UR identical) |
| Independent recomputation | KL_Agg / K&L SSUR RMSPE h=5: 0.9458 vs table 0.946 | From raw errors |
| Post-2022, identical origins and targets, EXP-002 vs EXP-005 | K&L / Baseline 0.98–1.00 → 1.05–1.16 | Isolates the COVID-gap fix |

## 2026-10-06 (EXP-009 classification rebuild, code `aa0e4e5`)

| Check | Outcome | Scope |
|---|---|---|
| Full unittest discovery | 44 passed, including 22 classification checks | Offline fixtures, core and repository hygiene |
| Independent core/final review | Three issues corrected; no blocking findings remain | Employer-key grouping, stale exports, durable retries; CLI/tests |
| Real prepared bundles | 924 sparse K&L; 88,305 warn-live notices | Source and packet hashes saved; labels excluded from requests |
| Employer-key overlap | Zero across full warn-live source; independently recomputed | Group split leakage check |
| Source establishment candidates | 10,534; dev/calibration/test 6,490/1,968/2,076 | Selective candidate references, not audited ground truth |
| Historical scoring | 706/924 = 76.41% NAICS; worker-weighted 76.70% | Old exposed predictions, independently recomputed; no new-model claim |
| Jev/chat dry runs | 924 requests each; zero network calls | Schema/serialization only; live behavior unverified |

Commands, hashes, limitations and output paths are in EXP-009. Richer evaluation diagnostics, live pilot, fresh label audits and downstream aggregation/forecast migration remain further work.

## 2026-10-06 (EXP-010 live pilot, design83cb390; protocol1926491)

| Check | Outcome | Scope |
|---|---|---|
| Live schema preflights | Jev200; chat400 then200 after keyword correction | Unsupported uniqueItems removed; local duplication check retained |
| Replay precision | All100 Jev responses preserved;7rounded0.99 outputs accepted offline | No new paid calls, no normalization |
| Offline suite |45 passed; extension23 classification+10 hygiene passed | Provider-schema and precision regressions |
| Paid attempts/cost |203 attempts; reported0.052009824USD;1unknown-cost preflight | Conservative reservations2.03 of5.00; replay excluded |
| Live resume |Zero new sends;100 attempts and checkpoint unchanged | Patched network function proves no recall |
| Primary metrics |Jev42/100with51unknown; chat61/100with1unknown+15 invalid | Same100 masked packets; failures in denominator |
| Independent checks |Jev count, workers,715 source groups/100selected, replay and paid receipts recomputed | Final chat review recorded in EXP-010 |

These sparse exposed records do not establish establishment-level accuracy or deployment performance. Richer independent evidence and fresh reference auditing remain further work.

## 2026-10-06 (EXP-011)

49 tests passed after the completed-resume fix. Live follow-up: 100/100 valid; 71 correct NAICS, 3 unknown, 97 covered; 12,337 workers. Reviewed evaluation independently recomputes identical metrics. CSV ordering discrepancy changes hashes only: reconstructed initial hashes match historical summaries and all keyed rows match checkpoints. Reverse-order resume regression checks bytes and mtimes for predictions, receipts and checkpoint with no added sends. Historical reports preserved; see EXP-011 correction artifacts. No establishment identity or fresh held-out accuracy claim.

## 2026-10-06 (EXP-012)

71 tests passed, including 22 matching tests and repository hygiene. Independent review checked 29 input hashes, parsed/physical counts, snapshot row identities, eligible Cartesian multiplicities, effective-date guards, state/month reconciliation and worker totals. Corrected reference parser recognizes all 20 source sector names; source rows and candidates remain byte-identical to the first build. Reviewed 1,237 filtered candidates / 126,871 workers per side / 23 states; 1,236 references, one missing; 1,165 effective agreements, 72 unchecked, 56 chronology flags. Saved independent verifier and checks in `output/reports/classification/exp012_match_named_reviewed.json`. No verified notice identities, label units or classifier accuracy; these required research checks remain pending before adoption.

## 2026-10-07 (EXP-013)

85 offline tests pass, including model probability contracts, numerical scoring, snapshot provenance, worker allocation and repository hygiene. Independent code review blockers (null choice, shared-validator resume hash, aggregation input/hash race) fixed and tested before code commit291a51f. Synthetic end-to-end review independently recomputes ln2/1.5ln2 losses, .5625/.84375 Brier and 40-worker conservation from saved rows; full verifier saved in exp013_reviewed.json.

Live preflights: Jev valid; chat sum1.11 invalid and backend stopped. Jev pilot99valid/100, zero abstentions, one chosen-sector/probability contradiction;66/100correct including failure. Proper scores condition on99valid rows /12,168 of12,337 known workers (98.63%mass);169workers unscored. Seven true-class zeros /554workers make exact logloss infinite; separately clipped at1e-15. No fitted calibration, valid establishment identity, fresh holdout accuracy or empirical monthly aggregation claim. User chose Jev only; no DeepSeek comparison.

Independent live review passed and preserved separately in exp013_live_reviewed.json:66/100correct,99validvectors,11interval-bounded projections,7true-class zeros, allcosts and denominator accounting recomputed from retained rows/receipts. No unresolved code/result review finding within the experimental scope.

## 2026-10-07 (EXP-014)

93offline tests pass. Probability-derived operational labels retain provider-choice diagnostics; chat/legacy consistency remains tested. Rounding interval summaries exclude missing/invalid vectors and accept only numerical artifacts within1e-12 probability units of hundredths; raw values unchanged. First90-row diagnostic coverage preserved, corrected100-row replay separate. All100valid /66correct /12,337workers, old99vectors/labels unchanged,7true-class zeros /554workers. No new paid calls. Independent saved-row review passed; full recomputation and source hashes saved in `output/reports/classification/exp014_reviewed.json`. Reference identity/unit checks unresolved; no fresh establishment validation or calibrated-probability claim.

## 2026-10-07 (EXP-015)

101 tests pass, including profile request isolation, run/resume identity and fixed-mixture sensitivity with failed-row coverage. Independent code review found no blockers. Definitions request inspection covered all100 packets, max3561bytes below10000cap. Live execution at894ee95 produced100valid vectors; baseline and candidate share100IDs, references, packet hashes and12,337workers. Definitions64% vs66% accuracy; zero corrected/two regressed/three wrong-to-wrong changes. Exact NAICS loss infinite in both; full fixed-mixture grid recorded without selection or production adoption. Independent saved-row recomputation passed; verifier and receipt reconciliation saved in `output/reports/classification/exp015_reviewed.json`. K&L labels accepted as benchmark ground truth; exposed sparse sample and model repeat/drift limit generalization and prompt attribution.

## 2026-10-07 (EXP-016)

120tests pass, including repo hygiene, matching/date/scope guards, raw evidence masking, exposure flags, both sampling policies and source hash checks. Independent matching and paid-result recomputation passed (exp016_matching_reviewed.json, exp016_live_reviewed.json). Original94pairedtrial: rich61correct/sparse59, nofailures, 10040workers, fourcorrected/tworegressed; Brier.489524/.510479, exactloglossinfinite both. Full1152labeledbenchmark/831groups retained after user sampling correction; all1152requests pass offline dryrun. Working probabilistic correspondence lacks K&L employer/sharedID proof; retrospective source evidence and2019/state selection limit generalization. Broader output review pending.

Final broader-benchmark independent review passed with no blockers: all1152references retained,831groups, label-independent100group sample across59dev/15calibration/26test original partitions;44exposureflags outside model inputs. Bundle hashes, reference masking and paired benchmark splits verified in `output/reports/classification/exp016_sampling_reviewed.json`. Full1152dryrun maximum4356bytes. No additional paidcalls.

## 2026-10-07 (EXP-017)

Unchanged tested classifier; repo hygiene passes before plan commit. Frozen100group sample and exposureflags previously reviewed in EXP-016. All100requests fit4356byte maximum;100liveoutputs valid, nofailures/retries/abstentions. Saved scoring:76/81/94correct atNAICS/CES/TNT,8710workers. NAICS5zero-true-class probabilities preventfinite exactlogloss. Independent stratified metrics and receipt review pending. No cross-sample evidence-effect claim.

EXP-017 independent review passed with no blockers; all weighted/coarse-level metrics, prior-exposure and source-industry strata, saved hashes and receipts reconcile. NAICS34/44prior-exposed versus42/56outside suppliedpriorbundle; no holdout/generalization or causal effect claim. Final repo hygiene passes.

## 2026-10-07 (EXP-018)

124tests pass including group multiplicity/workerweights/failed denominators/infinite-loss intervals/exposure hashes/optional CLI. Independent budget and code reviews passed. Frozen fullrun1152validoutputs/831groups/107637workers, no failures/retries/abstention. NAICS69.36%,CES72.14%,TNT83.85%; exactlossinfinite atalllevels from47/29/2trueclasszeros. Descriptive employerbootstrap2000seedEXP018 preservedinreport. Independent saved-row/bootstrap/cost review pending; fullmatchedpublicbenchmark, no untouchedholdout or causalrich-input claim.

EXP-018 independent final review passed:2,577checks, exactheadline/worker/coarsemetrics, allstrata/sourcehashes, receiptcost and independently reproducedNAICSbootstrapinterval. All2,000exact-lossreplicatesinfinite, retained. Exposure refers to original924-row suppliedbenchmark only, not a cleanunseen set. Finalrepo hygiene passes. Full publicbenchmark committed without unrelatedcoverage edits.

## EXP-019/020 infrastructure checks — 2026-10-07

Full source preparation88305unique packets;1152/1152benchmark packets identical, maximum request8120bytes, none beyond24000. Initial138tests passed; twelve journal tests pass after project-allocation/model-identity additions; ten repository-hygiene checks pass at paid-code commit ec6c6ed96211d0ffe1a503ec99d6481765d1d2a0. Independentreview cleared100-requestcanary:100valid/known-cost responses, expectedservedmodelonly, USD0.005604060. All1152priorbenchmark responses exactly revalidated/reused. Full continuation remains running.

CES refresh all377series returned/7540monthlyrows;580private partition/directtotal comparisons agree to3.64e-12thousand. Sixbuildtests cover requests/source snapshots, conserved probability mass, missingworker/gap/zero cells, revision/scope ambiguity, complete matched employment support and exclusion waterfall. Sevennew numerical tests cover recovered synthetic signal, missing wholemonths/genuinezeros, calendar adjustment, residual composition, explicit uninformative-state exclusions, stationarity/Q/finite/floor and convergence failure guards. Finalfullsuite and realfits/results review follow.

Pre-extraction complete suite153tests passed, including8numerical tests and synthetic28fit integration; repository hygiene10passed. Initial final-suite log capture overlapped a prior finishing test invocation and contains a sparse/overwritten prefix; rerun to a unique log for clean evidence before committing. No empirical fit accepted yet.

Finalconstrainedestimatorpre-extraction158tests passed:11numerical tests+synthetic30fit integration/accounting/figures+productionjournals+repo checks, log exp020_constrained_pipeline_tests.log. Independent mathematicalreview confirmedstationaryconstraint/cubicobjective solution andnoiterativeloadingrescale. Independentrecomputedpartial paidledger3.799930146;all18failedrequestsHTTP402creditexhaustion. No empiricalfactorfit orfinalsignalplot hasbeenverified; sourceclassificationis incomplete.

Recoveryhelpertestedwith13syntheticcases: project/runlocks, schema/frozenidentity/accounting, explicitfundingassertion, positiveDecimal/freecredit-response guards, exactliveHTTP402error-textwrapper andparsedreplay, andunchangedjobs/costs withdurableevent. No realjournalcleared orpaidrequestsent. Frozenrunnerhashunchanged; finalindependentreview/fullsuite pending.

Finalcredit-guard suite173tests passed(log exp019_020_credit_guard_final_tests.log), including15recoverycases and30fit syntheticintegration; tenrepositoryhygiene checks passed. Independentreview foundnoremaining codeblocker. Readonlyrecognition matched18/18actualsavedcrediterrors withlimit_sourceopenrouter_credits, nojournalwrites. CurrentjournalSHA6002247cfe9559bf3ba101a0934fdade5a5f29c6470fa83be8dd2e3a31f0d167 matchesstoredcampaignimplementationSHA exactly. Liveproductionfilesunchanged. Actualrecovery remainsunexecutedpendingfunding.

## EXP-019 funded resume and manual recovery infrastructure

Freecreditpreflight verified positiveUSD9.98859241 at2026-10-07T14:39:10UTC; auditedhaltclearance atcd5fbb47b644ab32ed992f1cecb9d21bef70948c preservedalljobs/caps. Originalcampaign resumed; fullsourceclassification notyetcomplete. Manualrecovery tests12pass/hygiene10pass (exp019_retry_tests.log,exp019_retry_hygiene.log); fullsuite184pass beforetheexplicitgatewayextension, then targetedgatewaytestadded. Recomputedrequest/fingerprint/rawpredictioncostchecks, persistentonce-onlyrecoveryregistration, andimmutableparent tested. Reviewer clearedcredit-onlyversion and the explicitreviewed502exception afterindependentlychecking actualsavederror/cap. No actualmanualrecoverycallsyet.

## EXP-019 completion and EXP-020 source support correction

Production+manualrecovery yielded88305completeduniqueIDs; primaryjournalcostreconciliation matchesUSD5.162167566inclusiveknown+oldunknowncaps; finalindependentreviewpending. Firstempiricalextract752d4b0 yielded28convergedintensityfits,2compositionfailures, savedimmutableexp020_warn_live. Source/architecturediagnosis:202/202OKworkersblank; requireatleastonedatedfinite nonnegativeworkerrecordinthe selectionwindow. Sevenwarn_signalstests pass (includingtwo newavailabilitytests), hygiene10pass; code-derivedstatecomparisonchecksOKonlynewexclusion(28/12states). No compositionfallback; correctedempiricalrerunawaitscodecommit.

Independent final classification review passed full 88,305-ID coverage, all completed statuses, 88,286 unchanged original predictions, 19 identical-request/pinned-model/raw-reparsed recovery lineages, and cumulative USD5.162167566 accounting. Source-worker state-eligibility correction was also reviewed and cleared before the 28/12-state rerun. Original failed factor outputs remain intact; corrected numerical results are not yet verified.

## EXP-020 final empirical verification

Corrected extraction at ed5b3ee2118570bb7d0c85a4817ce5cdd3a0ada7 exited0; all30fits converged. Independent review reproduced worker mass, denominators, masks/waterfalls, composition residual orthogonality and all common/subperiod K&L correlations; checked6source/76table/8figure hashes, AR/Q/R/orientation, and5432unchanged intensity values from the preserved failed attempt. Main28states/long12states; coverage remains an explicit assumption. Primary visually inspected all4PNGs. Full187tests passed after final source-support correction (exp020_final_tests.log). Evidence: output/reports/signals/exp020_independent_review.json and exp020_results.md. These are verified descriptive estimates, not verified forecast improvements.

Historical composition visualization: saved-factor redraw at23d244f exited0; source hash unchanged, historical248months/modern140months withcorrect endpoints, sixnewfigurehashes verified. StandalonePNG visually inspected; separate full-sample estimates explicitly labeled. Hygiene10checks passed. No refitting orpaidcalls.

## EXP-021 composition diagnostics

Full unittest discovery passed; source notice totals reconcile to matched saved rates. Separate direct arithmetic reproduced endpoint shares and decomposition; all saved hashes verified. See `output/reports/composition/exp021_verification.json` and `output/reports/logs/exp021_tests.log`. Agent review unavailable at thread limit; descriptive findings retain reporting/classification limitations.

## EXP-022 vacancy plots

Repository hygiene10tests passed. Exact FRED industry titles, monthly/NSA/rate metadata checked. Separate source arithmetic verified all20sector-panel comparisons, pool rates, direct rolling averages, normalization and hashes (`output/reports/vacancies/exp022_verification.json`). National geography mismatch explicitly labelled. First financial mapping superseded; checked results only.

## EXP-024 four groups

197tests passed. Independent raw notice probabilities and national FRED levels reproduce4group rows and vacancy rates; workers and employment conserved; all2351cells retained; direct smoothing/standardization and input/output hashes pass. Figure labels corrected. Verification: output/reports/vacancies/exp024_verification.json. Agent review unavailable at thread limit.

### EXP-025 implementation checks (2026-10-07)

Full suite201/201 passed before pilot; new origin truncation, exact K&L vintage/future rejection, calendar HAC and three-coordinate checks pass. Hygiene10/10. Full log: `output/reports/logs/exp025_tests.log`. Numerical real-data pilot and independent arithmetic review pending.

EXP-025 corrected checks:202/202 full tests passed, hygiene10/10; six actual-data pilot origins passed. Five entire factor paths unchanged by poisoning all future rate/group rows at1e-12 (real2009Jan origin). See `output/reports/exp025_future_poison.json` and checked pilot run folder. Full run arithmetic review pending.

EXP-025:918converged fits,13065forecasts,1131independently recomputed comparisons;159long/51modern matched origins. Source hashes/actuals/error identities/cutoffs/likelihood pass. Independent baseline reconstruction confirms early VAR instability; historical predictive-gain inference fails despite arithmetically correct outputs. Replication source check confirms shorter/expanding window, approximate separation and current-vintage macro deviations from K&L. Details in `output/reports/exp025_results.md`; checked figures visually inspected.

### EXP-026 historical extension (2026-10-07)

Full212tests pass; balanced/ragged July-start end-to-end and hygiene pass. Final raw-row verification recomputes every state-sector worker allocation and matched rate without build helpers, checks conserved mass, input/output/figure hashes, archive/employment masks,15converged fits, likelihood guards and posterior-error bounds. Maximum difference3.64e-12workers/2.27e-13rate. Default balanced outputs unchanged numerically. Saved evidence `output/reports/exp026_final_verification.json`; fixed-period K&L agreement diagnostics separately saved. Figures visually inspected. Early reference coverage only1–3states in some months, conditional archive zeros and retrospective selection remain limitations. No forecast validation claimed; separate-agent review unavailable due thread limit.

CES source lineage also independently verified:286FRED metadata/observation JSON hashes,6early BLS response hashes, raw output/parent/derived hashes and exact distinct-state supplement values. Evidence `output/reports/exp026_ces_lineage_verification.json`.

## EXP-027 — historical forecasting (2026-10-07)

Code8ef7f16/full numericalfdfe17b/plot18fd78f. Full215tests pass; all8forecast tests include quiet-year future poisoning, flow identity and137-month calendar window. Exact actual-source January2009 rates/group cells unchanged after deleting future rows (`output/reports/exp027_source_cutoff_check.json`). Independent `verify_forecast_run.py` checks source SHA256, forecast uniqueness, actuals/errors, all897calendar-HAC/RMSPE computations and810fit diagnostics/cutoffs/window counts: passed; ratio discrepancy6.7e-16. All864VAR roots<1 (max0.994339), no factor failures. Three macro-history failures apply to all core models. Figures visually inspected; recent four-group payroll gains do not imply broad unemployment/historical superiority. Separate reviewer agent unavailable at session thread limit. Full evidence in `output/reports/exp027_results.md`; frozen run/verification files retained.

## EXP-028 — count-scale reconstruction (2026-10-07)

Codea9cdda5;220tests pass;5new reconstruction tests and repository hygiene pass. Pilot24fits and full972fits converge; all1512VAR roots<1. `verify_forecast_run.py` independently checks2301evaluation rows, every reconstructed hat from saved state means/std/loadings, calendar differences, cutoff/convergence and nonnested contrast labels: passed, ratio discrepancy6.7e-16. All11076original-model rows match EXP-027 exactly including predictions/actuals/errors (`exp028_original_model_check.json`). Main report `output/reports/exp028_results.md`; current PNG/PDF plots inspected. Historical improvement does not generalize consistently to recent forecasts; current vintages/missing-history reconstruction and exploratory selection limits remain. Separate agent unavailable at thread limit.

## 2026-10-07 (EXP-029 hat-sector augmentation)

Code c33edcb93409d5cd4055071877c63c42a2d26dd1;221unittests and10hygiene checks passed. Pilot4origins/24fits/676forecasts independently verified. Full3237RMSPE/CW/DM comparisons verified,27612rows,972convergedfits; maxratio discrepancy6.7e-16. 19344original forecasts/162feature frames unchanged exactly;324nested training samples identical. All2160savedVARroots<1,max0.998531. Figures visually inspected. Reports: output/reports/exp029_verification.json, exp029_controls_check.json and exp029_results.md. Agent-thread limit blocked separate reviewer; arithmetic/provenance review ran independently. Source completeness and historical-release validity remain conditional.

## 2026-10-07 (EXP-030 full comparison redraw)

936baseline-relative RMSPE ratios independently recomputed from EXP-029 errors; max discrepancy9.99e-16; source hashes recorded. Both historical/recent plots visually inspected;10hygiene checks passed. No data or forecast changes. Evidence: output/reports/exp030_verification.json.

## 2026-10-07 (EXP-031 historical gain audit)

All27saved-error diagnostic ratios/counts match frozen EXP-029 evaluation. Persistence uses prior-calendar-month UNRATE and matching targets; no model fits. Absolute RMSPE and recession-concentration results: output/tables/forecasts/exp029_full/historical_gain_audit.csv. These are post-result descriptive checks, not confirmatory validation.

## 2026-10-07 (EXP-032 aggregate complementarity)

222unittests/10hygiene checks passed.108origins/25272forecasts/648convergedfits;3354RMSPE/CW/DM comparisons independently verified (source hashes/cutoffs, actuals/errors and reconstruction).19656prior forecasts/108features unchanged exactly;216nested training samples identical.1944stableVARfits,maxroot0.990218. Pilot234forecasts/6fits checked. Separate reviewer unavailable at thread limit. Evidence output/reports/exp032_{verification,controls_check,results}.*. Two combined-aggregate plots visually inspected; historical-release validity remains conditional.

## 2026-10-29 to 2026-12-01 (EXP-033 through EXP-041)

- **EXP-033 & EXP-034 (refresh & production classification):** 96,456 `2026-10-29` `warn-live` notices audited for coverage and classified with TypeSafe Jev 1.13 (`$5.73` cumulative spend); summary and hash provenance recorded in `output/reports/classification/exp034_refresh_summary.json`.
- **EXP-036 & EXP-037 (direct-VAR component hats & OSCAR 999-draw placebos):** 162 origins, 999 employer-block permutations on OSCAR (`output/tables/forecasts/exp036_full/`); `paper_numbers.json` self-check and full LaTeX build passed at EXP-037.
- **EXP-038 & EXP-039 (layoff breadth vs. scale):** State-panel mechanism (`exp038_full`) and national forecasting (`exp039_core`) stopped at Gate 2; code retired cleanly to commit `409e6a3` (`notes/code_retirement.md`).
- **EXP-040 & EXP-041 (bottom-up sector payroll forecasting & Stage 2B placebos):** EXP-040 Gate 1 stopped on `Agg+Own` null. EXP-041 Stage 1 (`exp041_stage1`), Stage 2A (`exp041_stage2a_bench`), and Stage 2B OSCAR placebos (`exp041_stage2b_placebo`) passed. Post-audit on 2026-12-02 identified two bugs (Bug 1: floating-point negative-mass failure dropping 143/499 placebo draws; Bug 2: `NaN -> 0.0` target coercion in `summarize_bottomup` affecting `recent_2022plus` `n` by 2–5 origins); both were fixed at `d292ebb`, `*_corrected.csv` companions generated for EXP-041 while keeping originals immutable, and EXP-042 re-ran clean 999-draw placebos.

## 2026-12-02 (Codebase cleanup, 1-factor DFM optimization & EXP-042 confirmatory checks)

- **Code hygiene & unit test suite:** `954663a` (code retirement & library consolidation), `d292ebb` (bug fixes & `@njit` 1-factor Kalman/EM `_kalman_1f`/`_maximize_1f`), `2137617`/`c16cf51` (ALFRED vintage infrastructure), `6e99267` (multi-sector placebo floating-point clamp). Full `.venv/bin/python -m unittest discover -s code/tests -v` passes (including 10/10 `test_repo_hygiene.py`, `test_dfm_em.py` `<= 1e-12` parity with dense Kalman/EM + logdet overflow immunity, `test_sector_placebo.py` 4/4, and `test_alfred_vintages.py` 2/2).
- **Cross-platform numerical parity (OSCAR Linux Xeon `_kalman_1f` vs. Mac Apple Silicon EXP-041 dense Kalman):** `two_way_Own_OLS` `max |Δ| = 3.71e-09` (1,749 rows), `two_way_Own_BVAR` `1.66e-09`, `four_group_Own_OLS` `1.74e-09`, `four_group_Own_BVAR` `1.63e-09`.
- **Standalone independent recomputation of EXP-042 (zero project evaluation imports; raw JSON/CSV/NPZ inputs only):**
  - **Check A (`exp018_full_scores.json` → `exp042_goods_services_scores.json`):** `0.00e+00` notice/worker accuracy discrepancy and `<= 2.78e-17` Brier discrepancy across all 3 partitions (`Goods_Services_all` `n=1,152`, `Goods_Services_private` `n=1,141`, `Four_Group_private` `n=1,141`).
  - **Check B (`exp042_placebo_twoway_999` & `exp042_placebo_fourgroup_999`):** `two_way` `0 / 161,838` failures (`999/999` complete); 30 recomputed cells match `placebo_summary.csv` to `<= 2.22e-16` (ratio), `0.00e+00` (`p_ratio`), `7.82e-13` (DM), `0.00e+00` (`p_dm` at `h=3,6`). `four_group` `2 / 647,352` sector-origin-draw failures (`998/997` complete); 30 recomputed cells match to `<= 2.22e-16` (ratio), `1.11e-16` (`p_ratio`), `6.11e-15` (DM), `5.55e-17` (`p_dm` at `h=3,6`).
  - **Check C (`exp042_warnlag1`, 45 cells):** `0` factor failures; `max |ratio diff| = 3.33e-16`, `max |DM diff| = 7.55e-14`.
  - **Check D (`exp042_alfred`, 45 final + 45 3rd-print cells):** `0` factor failures; ALFRED `USGOOD + CES0800000001 == USPRIV` verified exact (`0.0` gap across all 189 vintages); final realizations `max |ratio diff| = 3.33e-16`, `max |DM diff| = 7.28e-14`; 3rd-print realizations `max |ratio diff| = 2.22e-16`, `max |DM diff| = 6.31e-14`.
- **Large git-ignored output SHA-256 hashes:** Recorded in `notes/experiments/EXP-042-bottomup-robustness-and-placebos.md`.

## 2026-12-02 (EXP-043 paper and presentation revision)

- **Automated number self-check:** `code/run/make_paper_figures.py --label exp043` (with `code/lib/paper_bottomup.py`) wrote and self-checked **1,177** cited numbers in `output/tables/paper/exp043/paper_numbers.json` against frozen EXP-018, EXP-035, EXP-036, EXP-041, and EXP-042 source CSV/JSON files (0 discrepancies).
- **Test suite:** Full `.venv/bin/python -m unittest discover -s code/tests -v` passes (217 tests, including `test_paper_bottomup.py`, `test_make_paper_figures.py`, and 10/10 `test_repo_hygiene.py`).
- **LaTeX compilation & visual review:** `paper/final-paper.pdf` (22 pages) and `paper/presentation.pdf` (19 slides) compiled cleanly via `latexmk -pdf` with 0 errors, 0 undefined references/citations, 0 table overflows, and 0 overfull boxes in slides. All 6 new matplotlib figures and rendered PDF pages (`pdftoppm`) were visually inspected.
