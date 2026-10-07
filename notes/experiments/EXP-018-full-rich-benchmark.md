# EXP-018 — Full matched K&L benchmark with frozen rich inputs

**Status:** planned. **Purpose:** exploratory benchmark. **Date:** 2026-10-07.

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
