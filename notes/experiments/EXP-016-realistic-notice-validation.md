# EXP-016 — K&L references matched to realistic warn-live notice inputs

**Status:** planned. **Purpose:** exploratory. **Date:** 2026-10-07.

## Question and plan

User requests a new validation set from original labeled WARN data in K&L replication, matched when possible to warn-live notices, with all relevant available notice information simulating classification. K&L codes remain ground truth, never matching or model features. Use immutable local snapshots; no empirical industry priors, no abstention, Jev only. Build over available historical overlap rather than convenience-year selection. Original sparse benchmark is preserved.

Inspect K&L fields and date roles and warn-live raw-versus-derived evidence before finalizing match tiers. Accept only documented, unambiguous one-to-one correspondences with multiple notice anchors; keep unmatched/ambiguous/date-conflicting rows and every candidate tier for audit. No inference of identity from employer-level IDs or reference-label agreement. Broad exact-key candidates are diagnostics, not automatically validation rows. Sample deterministically without labels; keep employer groups separate and preserve sampled and full matched bundles.

Rich input should include original employer wording, supplied geography/affected-site information, available date roles/precision, workers/scope, layoff type/temporary/amendment details, and source-supported notice activity text when provenance is clear. Suppress K&L labels and warn-live derived NAICS/SIC/industry/enterprise enrichments. Never silently treat mailing or regional locations as establishments, invented dates as actual dates, or code-derived descriptions as independent notice text. Record field availability and evidence exclusions. User authorizes relevant notice data as part of this trial; no fresh model-supplied facts.

Prefer paired rich-versus-name/workers inputs on the same deterministic sample to isolate added evidence; choose a feasible trial size within remaining budget. At start cumulative permanent reservations$3.545, unreserved$1.455; known reported$0.079121444 plus earlier unknown cost. Tentative maximum200paidattempts at$0.005=$1.000; fresh pricing/actual request sizes and allocation must be recorded before sends. No subagent paid calls or heavy forecasts.

## Planned verification

Source SHA-256 and parsed counts; exact date/worker normalization; notice-role exclusions and conflicting dates; match uniqueness on both sides; duplicate/update notices; labels cannot change matches or sampling; masked raw text/provenance and packet leakage tests; split/employer separation; deterministic label-blind sample; field coverage and accepted/excluded match reconciliation. Code and design committed before substantive build/trial, immutable outputs. Full suite/hygiene and independent match/metric recomputation. Report NAICS/CES/TNT accuracy, exact/clipped loss, Brier, worker weights/coverage, paired gains/regressions, zeros, and generalization limits from matched-state/info selection.

## Inputs and execution

K&L state snapshots: `data/raw/kl_replication/Sections2_3/data/data_input/2021m12update2/state_WARN` (per-file hashes already in source manifest). Frozen warn-live export: `data/raw/warn_live/2026-10-06-bc03ef628e50.csv.gz`, SHA-256 `bc03ef628e502b638b7bac60396dde449cc2a66c4ad8e39053f6674393241e73`. No mutable source used for analysis. Read sibling warn-compliance instructions for research-record conventions. Source/schema inspections may precede implementation; exact commands, matching specification, code commit, output hashes and costs follow here.

## Results

Pending source audit and final design.

## Finalized design checkpoint

All K&L CSVs use UTF-8 and omit employer/site names. An initial source inspection accidentally globbed a Stata file, producing a decoding failure; no encoding fallback is adopted. Match all history on exact state/notice day/positive workers with global singleton partners and corroborated effective day; retain original candidate multiplicities even for later-excluded rows. Reject inferred/imputed date bases, known month-only K&L periods, chronology conflicts, explicit aggregate scope and unresolved version/amendment rows. K&L labels join only after link adoption.

Source-code audit of warn-live shows industry/NAICS/SIC export columns are derived outputs. Original classifier source fields live in current `notice_versions.fields_json.raw_extra`; raw_fields and documented Iowa/Louisiana arrays also preserve agency text. Freeze a read-only current-version sidecar filtered to the frozen October6export keys. Accept raw_extra only when state/employer/workers/notice/effective/current_version exactly agree; retain alignment failures. Original agency activity text can enter, explicit codes and derived projections cannot. Full source_details is never sent.

Partition by employer name/key union with a fixed seed, retain the full matched rich dataset, exclude all previously exposed sparse K&L employer groups, then sample one coded-reference notice per new test group by fixed hash. Label validity defines the evaluation cohort; sector values never match, rank or balance rows. Trial100rich plus100same-ID employer/worker ablation, label-only prompt, mandatory probabilities. Smaller feasible sample permitted without weakening matching rules. No fitted calibration or automatic smoothing/adoption.

Pre-build code review found optional prior exposure exclusion, missing historical Iowa raw-array support, and uncovered aggregate-scope enums. Resolved before freeze: prior bundle now required; new regression excludes all employer-key aliases of a prior name; actual run supplies the full924-row historical sparse bundle and records its verified metadata hash/count. Iowa plain12-cell and provenance-guarded10-cell archive layouts supported; unsupported layouts reported explicitly. Aggregate workforce_region/itemized_sites and inferred-date/version>1 guards covered by synthetic tests. Seven rich-evidence/preparation/source-snapshot tests pass; 32 matching tests pass. Full suite pending.

Final review additionally caught numeric codes under industry aliases; numeric-industry masking now covers all supported aliases, with parameterized regressions. Review fixes do not alter reference labels or use sector values to select links. Full test run before code milestone follows.

Final code milestone verification:118tests pass, including hygiene and all matching/source-evidence regressions. Schema accepts historical minimal bundles and versioned rich packets; source helper hash enters classifier resume identity. No paid calls yet. Full source build and raw snapshot extraction follow the committed revision.

## Offline execution checkpoint

Code commit `4c632c11122f35942f158bde9765405eceab0e05`; 118 tests passed. Commands (logs under output/reports/logs/exp016_*):

```sh
.venv/bin/python code/build/classify/build_match_candidates.py --warn-live data/raw/warn_live/2026-10-06-bc03ef628e50.csv.gz --full-history --output data/derived/classification/exp016_matches
.venv/bin/python code/build/classify/snapshot_notice_evidence.py --database /Users/brendanchapuis/Projects/warn-live/data/warn.sqlite --notice-export data/raw/warn_live/2026-10-06-bc03ef628e50.csv.gz --output data/raw/warn_live/2026-10-07-notice-source-evidence.json.gz
.venv/bin/python code/build/classify/prepare_classification.py --matched-bundle data/derived/classification/exp016_matches --raw-evidence data/raw/warn_live/2026-10-07-notice-source-evidence.json.gz --exclude-bundle data/derived/classification/exp009_kl_sparse_aa0e4e5 --sample-size 100 --seed EXP-016 --output data/derived/classification/exp016_validation
```

75,594 K&L rows and 88,305 frozen export rows yielded 56,554 candidate edges and 18,825 accepted corroborated pairs. Build ID `42392107d56e66ce40e95894c39aae34dcc4e3e157457a435015c428d69029f0`. Current read-only source sidecar has 88,302 records (three export keys absent), SHA256 `a8a417556fba8e78445cab2a57d95cae41e79b61fd918c96ebfc4f77db868988`; all accepted pairs align. This is retrospective source evidence, not an October6database image or historical real-time availability.

1,152 matched notices have valid references. After fixed employer partition and prior exposure exclusion, 94 new test groups remain; use all94 without relaxing rules. All trial notices are2019; CA62 of94,11states total. Rich inputs have location92, source fields85, streetaddress7 and independent agency industrytext5. Full selection/provenance/hash manifests reside in immutable matched/prepared bundles. Unsupported source containers are counted rather than guessed. No employer name exists in K&L to independently verify identity; corroborated dates/counts remain working linkage, not shared-ID proof. Worker scope is unknown on these accepted rows.

Both dry runs completed with zero network calls: trial_rich to exp016_rich_dry and trial_sparse to exp016_sparse_dry, split test, Jev1.13, maxrequests94, maxbytes24000, maxtokens1600. Largest requests4204rich/2005sparse bytes. Fingerprints f3f0dcb2d51a74939f9bc217c3c5ce52d3a1cd0560450538bf2fcb95dcbecb21 and5eb906ab84aae4053d107e698a20c7d50638c73cbba4fef0f7229d72d383906e. Pricing refreshed to the identical public endpoint hash `556fab0c5da201c07d4eeafd32b48250fb3fa297b69ed0f9e62a7225ca8511ba`: prompt$0.042/million, output0. Full32000token context charge$0.001344 below$0.005 bound. Independent matching review precedes paid execution.

## User-directed sampling correction

2026-10-07 user objects that exclusion/test partition unnecessarily reduces trial to94. Agreed: full1152validlabelmatches are the validationdataset; prior exposure is flagged, not automatically excluded. No supervised classifier is fit here. Add explicit all-labelled benchmark sampling acrosspartitions with one notice peremployer group, alongside reproducible new-test policy. Full labelledbenchmark bundle preservesallrows andpublicreference status. Original94pairedrun already underway, finishas initialdiagnostic; no replacement paidrun. Existing code/results remainimmutable.

## Initial paired execution

At code commit4d9e67c807a95f0111a909545aca8c82dd86318c both arms ran apply_model.py with --bundle exp016_validation/trial_{rich,sparse}, --output output/tables/classification/exp016_jev_{rich,sparse}, --split test --backend jev --model typesafe/jev-1.13 --execute --budget-usd .470 --max-call-usd .005 --max-requests94 --max-request-bytes24000 --max-tokens1600 --max-attempts1 (flags separate words in logs/config). Logs exp016_{rich,sparse}_live.log. evaluate_classification.py on each matching bundle/predictions.csv, --split test, saved output/reports/classification/exp016_{rich,sparse}_scores.json. Both94validprobabilityoutputs, nofailedrequests. Preliminary rich61/94 versus sparse59/94; Brier.489524vs.510479; exactlossinfiniteboth with9true-classzeros each. Clippedloss(1e-15)4.128131vs4.173904. Independent metric review pending. Do not infer broad improvement fromthissmall selectedsample.

Full reference-cohort check: all1152validlabeledmatches are2019, across12states (CA642, NY206, TX88, VA60, IA40, IN27, MO24, LA23, CT16, AL15, CO9, MD2). The source labels determine2019coverage; this is not a year restriction introduced by the matching or pilot procedure.

## Broader benchmark completed

Sampling revision code commit `66dc9d8039d63471c310ad8a0e9cab48f9543866`;120fulltests pass and independentcode review has no blockers. Exact rebuild command:

```sh
.venv/bin/python code/build/classify/prepare_classification.py --matched-bundle data/derived/classification/exp016_matches --raw-evidence data/raw/warn_live/2026-10-07-notice-source-evidence.json.gz --exclude-bundle data/derived/classification/exp009_kl_sparse_aa0e4e5 --sampling-policy all-labelled --sample-size 100 --seed EXP-016 --output data/derived/classification/exp016_benchmark
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp016_benchmark/labelled --output output/tables/classification/exp016_benchmark_dry --split benchmark --backend jev --model typesafe/jev-1.13 --max-request-bytes 24000 --max-tokens 1600 --max-requests 1152
```

Full labeledbenchmark1152rows/831employergroups retained; deterministic100group pilot has44prior-exposed rows, flaggedoutsideevidence rather thanexcluded. All1152requestsdry-runpass; zero networkcalls. Original94pairedtrial preservedwithoutreinterpretationasbroadholdout. Saved-rowindependentreviewpassed: rich4corrected/2regressed; exactlossinfiniteboth; reportedcost$.009034788. Files/sourcehashes/recomputationverifier in exp016_live_reviewed.json. Broaderbuildverification exp016_sampling_reviewed.json follows.

Final broader-benchmark independent review passed with no blockers: all1152references retained,831groups, label-independent100group sample across59dev/15calibration/26test original partitions;44exposureflags outside model inputs. Bundle hashes, reference masking and paired benchmark splits verified in `output/reports/classification/exp016_sampling_reviewed.json`. Full1152dryrun maximum4356bytes. No additional paidcalls.
