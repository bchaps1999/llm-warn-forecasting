# EXP-018 — Full matched K&L benchmark with frozen rich inputs

**Status:** completed. **Purpose:** exploratory benchmark. **Date:** 2026-10-07.

User authorizes all1152validlabels after clarifying no untouchedtestset. Evaluate every labeledrow from immutable exp016_benchmark/labelled;831employer/keyuniongroups,12states,2019only. K&Ltruth stays outside evidence. Freeze Jev1.13,label-onlyprompt,20probabilities/argmax,noabstention,nopriors,no fittedcalibration/smoothing. Rerun allrowsuniformly rather thancombiningpilots. No model selection or prompt changes from this result.

## Checks and design

Bundle/sourcehashes and correspondence already independentlyverified in EXP016. All1152packetsdryrun pass, max4356bytes. Planned NAICS/CES/TNTaccuracy,proper scores, failed-row andworkermass denominators, probabilityzero counts, confusion/classbalance. State/sourceactivity/streetaddress/prior-exposure breakdowns. Employercluster bootstrap2000replicates, fixedseedEXP-018,95percentilebounds; resample groupswithreplacement and retain allnotices/countweights. Exactlogloss infinityreportedexplicitly, notdiscardedreplicates. Intervalsdescribe resamplingstability ofthisselectedpublicbenchmark, not unobserved-label validation/generalization. No claim that richerinputs improve relative to differentpilotcohorts. Independentkeymetric,cost,group/provenance recomputation beforefinalreport.

## Budget reconciliation

Historicalconservative allocations preserved. Under userapproved reconciliation, completed receipts with validreportedusage are finalized atreportedcost; unknowncost retainsfullcap. All794liveattempts independentlyidentified fromexecutecheckpoints; knowncost$.094079744,unknownallowance$.01; accounted$.104079744,available$4.895920256. No reset of$5total. Allocate$1.728=1152attempts at$.0015 each; publicJev32000context cost$.001344 belowcap,output0. CurrentpublicendpointSHA556fab0c5da201c07d4eeafd32b48250fb3fa297b69ed0f9e62a7225ca8511ba. Inflightdurablereservations unchanged; no retries/extrapreflight. Budgetsourcehashes in exp018_budget_reconciliation.json; independentreviewbeforepaidexecution.

## Execution

Input data/derived/classification/exp016_benchmark/labelled, originalsource/manifesthashes in EXP016andexp018provenance. Existingmodelcode from4bc6628; finalexecutioncommit recorded afterplancommit. Log output/reports/logs/exp018_full_live.log.

```sh
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp016_benchmark/labelled --output output/tables/classification/exp018_jev_full --split benchmark --backend jev --model typesafe/jev-1.13 --execute --budget-usd 1.728 --max-call-usd .0015 --max-requests 1152 --max-request-bytes 24000 --max-tokens 1600 --max-attempts 1
```

Dry command identicalwithout--execute/budget/callcap, outputexp018_full_dry; no networkcalls. Full source evidence is retrospective; corroborateddates/workers are workingidentitymatches withoutK&L employername/sharedagencyID proof. Results andactualchecksfollow.

Live execution began at `e9c55a6e54e4c117c55454318cb2789e50de8769`; frozen input/config hashes recorded before completion in `output/reports/classification/exp018_frozen_run.json`. Independent budget review passed before sends. Classification executor, source schema, taxonomy and probability transform remain unchanged; optional evaluation diagnostics are being added separately and will be committed/tested before scoring.

Evaluation milestone:124tests passed (including four new diagnostics tests); independent code review and synthetic recomputation found no blockers. Bootstrap retains infinity and reports undefined/infinite fractions; default evaluator reports unchanged. Evaluation code committed before full scoring.

## Completed execution and results

All1,152outputs completed with valid20sectorvectors; nofailed/missing/abstainedrows, no retries or halt. 831employergroups;107,637workers. Paidrunusede9c55a6; evaluationcodef98fedc. Exact evaluation command:

```sh
.venv/bin/python code/build/classify/evaluate_classification.py --bundle data/derived/classification/exp016_benchmark/labelled --predictions output/tables/classification/exp018_jev_full/predictions.csv --output output/reports/classification/exp018_full_scores.json --split benchmark --diagnostics --bootstrap-replicates 2000 --bootstrap-seed EXP-018
```

HardNAICSaccuracy69.3576%, CES72.1354%, TNT83.8542%; workerweighted71.0072%,74.1780%,86.3857%. Coarsehardlabels map NAICSargmax; probabilityscores aggregatevectors beforecoarseargmax, which can differ. NAICSBrier.4501348351; clippedloss(1e-15)2.3308783144;47zeroactualprobabilities causeinfinite exactloss. CES29zeros/TNT2zeros alsoinfinite; no floor/mixture adopted. Employerbootstrap NAICSnoticeaccuracy95nearest-rankinterval65.4784–72.9087%; descriptive group-resamplingstability only.

Prior-exposed529notices:76.9376% accuracy; notobservedinpriorbundle623:62.9213%. SourceIndustrypresent63:88.8889%; absent1089:68.2277%. Street/siteaddresspresent241:79.2531%; absent911:66.7398%. Strata are nonrandom and differ in state/company mix; no causal source-text or exposure effect. StateNAICSaccuracy varies; CA642rows64.0187%, NY206rows78.6408%. Smallerstatesreportedwithcounts, no rankingclaims. Allstrata preserved in output/tables/classification/exp018_naics_strata.csv.

Reportedcost$.068066502, all1,152receiptswithcost; cumulativeknown$.162146246 plus$.01earlierunknownallowance =>accounted$.172146246, remaining$4.827853754. Historicaladmissioncaps remainrecorded; finalizedcompletedreportedusage replacesinflightcaps underapprovedreconciliation. Output/receipthashes in exp018_execution_summary.json. Independent resultsreviewfollows.

## Interpretation and next action

Fullbenchmark makes the smallerpilot's76% estimate less representative ofthiscohort. There is no untouchedtestset or causalrich-inputgainclaim. Keepfrozenclassifier andfullbenchmark as reference; subsequent prompt/calibration changes need separateevaluation evidence. Zero/overconfidentprobabilities and unequalavailableactivity information are main limits. No newpaidcalls/modelsearch undertaken afterthisfullrun.

## Independent verification completed

All2,577checks passed with no blockers. Independently recomputed allheadline/worker/coarsemetrics, 1,152validrows/831groups/107,637workers, source/evidence/exposurestrata and costs fromretainedsource rows; NAICSbootstrapaccuracy interval65.478424–72.908672% exactly reproduced from2,000multinomial employer-groupdraws. All2,000exactNAICSloglossreplicates areinfinite; none discarded. Saved hashes/verifier in output/reports/classification/exp018_reviewed.json. Exposureflags mean membershipin suppliedoriginal924-row referencebundle, notabsenceofsubsequentpilot exposure. No clean-test interpretation. Independent receiptaccounting agrees$.172146246totalaccounted/$4.827853754remaining. Full suite124tests andfinalrepohygienepassed. No source/model prompt change, new rawsource, fittedcalibration oradditionalpaidrun.
