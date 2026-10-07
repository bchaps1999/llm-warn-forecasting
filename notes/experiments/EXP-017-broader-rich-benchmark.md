# EXP-017 — Broader rich-input K&L benchmark

**Status:** completed. **Purpose:** exploratory. **Date:** 2026-10-07.

User: continue after removing unnecessary exposure/partition exclusions. Run the frozen100-employer rich sample from EXP-016 across all original partitions;44prior-exposed employers remain flagged outside evidence. K&L labels are ground truth; no model fitting, sector priors, smoothing or abstention. This is a public benchmark, not a fresh holdout. No new sparse arm: remaining conservative budget supports100attempts. Do not compare accuracy across different samples as a causal evidence effect.

Inputs: data/derived/classification/exp016_benchmark/trial_rich (immutable metadata/packet/reference/exposure hashes); source hashes and matching review in EXP-016. Code before trial:0902bb535d3c79cb262f0a7ca8c39da7da3f5843. Planned checks: bundle hashes,100unique employer groups, probabilities/schema and failed-row denominators, NAICS/CES/TNT accuracy and worker weights, exact/clipped log loss and Brier, zeros, prior-exposure strata, industry-text availability, independent saved-row and receipt recomputation.120tests passed at previous unchanged code milestone.

Dry run apply_model.py: --bundle data/derived/classification/exp016_benchmark/trial_rich --output output/tables/classification/exp017_rich_dry --split benchmark --backend jev --model typesafe/jev-1.13 --max-request-bytes24000 --max-tokens1600 --max-requests100 (flags separate words).100packets fit; max4356bytes; fingerprint575385f31cd211cce578c90312707a31e97a122a761159959547b738480ebd9c. Zero network calls. Publicpricing refreshed unchanged SHA556fab0c5da201c07d4eeafd32b48250fb3fa297b69ed0f9e62a7225ca8511ba. Input$0.042/million/output0; fullcontext$0.001344 below$.005 allowance.

Live command planned:
```sh
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp016_benchmark/trial_rich --output output/tables/classification/exp017_jev_rich --split benchmark --backend jev --model typesafe/jev-1.13 --execute --budget-usd .500 --max-call-usd .005 --max-requests 100 --max-request-bytes 24000 --max-tokens 1600 --max-attempts 1
```

Log output/reports/logs/exp017_rich_live.log. No retries, extra preflight or model sweep. Source correspondence lacks employer/sharedID proof and retrospective source evidence is not historical real-time availability. All reference-cohort notices are2019. Results/review follow.

## Execution and preliminary results

Live command above ran at code commit `1366ab7c8a2c84b2d83d2faf1e64639b51c46dcb`;100completed outputs, nofailures/retries/abstentions. Exact scoring command:
```sh
.venv/bin/python code/build/classify/evaluate_classification.py --bundle data/derived/classification/exp016_benchmark/trial_rich --predictions output/tables/classification/exp017_jev_rich/predictions.csv --output output/reports/classification/exp017_rich_scores.json --split benchmark
```

100notices/8710workers;76NAICS,81CES,94TNTcorrect. Workerweightedaccuracy80.17%,87.05%,96.52%. NAICS Brier.37376025; clippedloss(1e-15)2.5377426766, exactlossinfinite due5true-classzeros. CES2zeros/exactinfinite; TNT0zeros/exactloss.1961131044. Original94pairedsample is different; these accuracy levels do not identify improvement from added evidence. Sectorconfusions are dispersed, with two retail→wholesale and twohealthcare→otherservices cases; no single obvious taxonomy repair dominates. High-confidence errors and zero probabilities remain important. No error-specific prompt rule or probability transform adopted.

Reported live charge$.005923512 across100receipts, allcostsavailable. Cumulativeknowncharge$.094079744 across794paidattempts plus originalunknowncost. Permanentconservative reservations$4.985, unreserved$.015. No new source/modelcall afterthisrun. Independentlyreviewed stratification and source/output hashes follow.

## Independent verification

Review passed with no blockers: saved-row calculations, bundle/provenance hashes, denominator accounting and all100receipts reconcile. `output/reports/classification/exp017_reviewed.json` includes verifier; exp017_provenance.json preserves exactexecution hashes. Prior-exposed34/44correct(77.27%); outside suppliedpriorbundle42/56(75%). Sourceindustrypresent5/5; absent71/95. These small nonrandom strata are descriptive and do not identify exposure or source-text effects. No model was fit on these labels, no smoothingadopted. Nextaccuracy work should improve source-supported activity information; nextprobabilitywork should address zero/overconfident scores with prespecified probability treatment and separate calibration/evaluation evidence, rather than error-specific prompt rules. Furtherpaidwork must respect only$.015unreserved under currentconservativeledger.
