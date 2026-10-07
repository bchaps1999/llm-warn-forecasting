# EXP-009 — Establishment classification pipeline replacement

**Date:** 2026-10-06. **Status:** offline implementation and data checks complete; live pilot pending budget. **Purpose:** exploratory infrastructure and validation. **Owner:** primary agent; design and final review delegated.

## Question and plan

Replace empirical-prior prompting and sequential hyperparameter tuning with one evidence-based, resumable pipeline supporting typed Jev and chat decisions. Classify affected establishment activity, allow abstention, preserve unknown mass. K&L matched notices remain the primary exposed continuity benchmark; agency-supported establishment codes in warn-live are a separate diagnostic, not a representative test population.

Reference input is separate from allowlisted model packets. Mask all supplied industry/NAICS/SIC and reference-derived text in the strict benchmark. Group split by employer family when available, employer otherwise; exposed K&L records never become a fresh confirmatory holdout. Freeze manifests and detect duplicate keys. No paid calls until a pilot budget is approved.

## Planned verification

- Masking tests with planted labels and metadata; stable packet/config cache fingerprints.
- Employer-group disjoint development/calibration/test splits; exposed benchmark stays separate.
- Validate typed replies, unknown, invalid codes, malformed probability distributions and evidence IDs.
- Offline mocked chat/Jev runs, failures, resume and cost guards; no network on dry run.
- Score abstention coverage, NAICS/CES/TNT accuracy, worker-weighted accuracy and sector-share bias separately by reference provenance.
- Run real saved K&L rows through packet preparation and historical prediction scoring without representing them as fresh model predictions.
- Remove old executable tuning/classification code and prior prompts after replacement checks; keep historical outputs immutable; update indexes and retirement log.

## Inputs and execution

Current code base 8148c46 with unrelated coverage-inventory work dirty at task start. Preserve that work. K&L source validation inputs are missing; saved test_predictions.csv exists and has 924 exposed rows with sparse company/worker inputs. Never reconstruct absent state/site information from labels. Full validation requires restored matched notice inputs or an explicit sparse-input diagnostic.

## What happened

Implemented masked packets, employer identity/family splits, Jev/chat backends, replay, durable retry receipts, explicit split selection, source/packet-validated exports and core scoring. Removed superseded tuning code and empirical-prior prompts. Ordinary builds no longer invoke paid classification or merge old predictions into fresh clean data.

`.venv/bin/python -m unittest discover -s code/tests -v`: 44 tests passed, including 22 classification checks. The initial suite failed one missing index entry, corrected before the passing run. Independent review found three issues (employer_key grouping, stale export acceptance and retry resume); all were corrected and regression-tested. The reviewer independently checked all 88,305 frozen rows: zero employer-key split overlap. No external model calls or charges. Official API documentation was retrieved read-only; live behavior remains unverified.

## Verification and interpretation

Per-class precision/recall, probability scores, state/year breakdowns and clustered uncertainty remain deferred; the initial evaluator reports the metrics listed above. Offline transport tests cannot establish live Jev API compatibility or empirical accuracy.


## Recorded offline execution

Code commit: `aa0e4e5a2ad248e6f10b75349fe18fa9aee16a42`. The only remaining working-tree changes during execution were preserved unrelated coverage work and generated outputs. No FRED data, origins or forecast horizons apply to these classification checks. No model accuracy claims arise from a dry run.

Commands, from the repository root (each exited 0):

```sh
.venv/bin/python code/build/classify/prepare_classification.py --source saved-test output/tables/classification/test_predictions.csv - --output data/derived/classification/exp009_kl_sparse_aa0e4e5
.venv/bin/python code/build/classify/prepare_classification.py --source warn-live data/raw/warn_live/2026-10-06-bc03ef628e50.csv.gz - --output data/derived/classification/exp009_warn_live_aa0e4e5
.venv/bin/python code/build/classify/evaluate_classification.py --bundle data/derived/classification/exp009_kl_sparse_aa0e4e5 --predictions data/derived/classification/exp009_kl_sparse_aa0e4e5/historical_predictions.csv --output output/reports/classification/exp009_kl_historical_aa0e4e5.json
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp009_kl_sparse_aa0e4e5 --output output/tables/classification/exp009_kl_jev_dry_aa0e4e5 --split benchmark
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp009_kl_sparse_aa0e4e5 --output output/tables/classification/exp009_kl_chat_dry_aa0e4e5 --split benchmark --backend chat --model dry-run-placeholder
```

The chat model name is deliberately a dry-run placeholder, not an adopted model. Both backends serialized 924 requests without sending them. Maximum request sizes: Jev 2,099 bytes; chat 3,706 bytes. The current default request count is 100; a live run against this whole bundle would stop at that admission limit. Dry runs inspect all selected packets and do not imply permission to execute them.

K&L source SHA-256: `14e03ef83eed400ce195d9ec76c6181bc600bf5231ac666268eefffa6b929d6f`. It contains 924 exposed rows, 717 distinct historical employer IDs, no state/date, and 94,875 workers. Historical predictions reproduce 706/924 = 76.4069% NAICS accuracy; CES 80.5195%; T/NT 88.3117%; worker-weighted NAICS 76.7020%. Reviewer independently recomputed the NAICS counts and worker result from saved rows. These are the old model's results, not results of Jev or the new task.

warn-live source SHA-256: `bc03ef628e502b638b7bac60396dde449cc2a66c4ad8e39053f6674393241e73`. All 88,305 parsed notices prepare successfully (88,714 physical lines minus header; multiline fields explain the difference). Source/establishment candidates: 10,534 across CO, GA, IL, IN, KY, MD, MS, SC, WI. Candidate splits: development 6,490; calibration 1,968; test 2,076. All-notice splits: 52,229 / 18,360 / 17,716. These are deterministic group hash splits, not stratified samples.

An independent primary read-only CSV/JSON check joined source dedupe_key to saved splits and asserted each nonempty employer_key has one split; zero keys crossed. It asserted every saved packet field belongs to the strict allowlist. Saved audit: `output/reports/classification/exp009_offline_checks_aa0e4e5.json` with source counts, state counts and bundle hashes. A separate reviewer independently checked grouping across the same full frozen source.

Bundles retain source and output hashes in metadata.json; data/derived stays untracked. Dry-run requests contain source notice fields and stay local/untracked; summary.json and small audit reports are retained in Git. All original predictions and forecast artifacts remain unchanged.

Open problems: original matched K&L notice inputs are missing; sparse benchmarking cannot test the added establishment evidence. Source-coded states are selective and reference semantics still need blinded auditing. No live API compatibility, comparative model accuracy or calibration is established. Next: approve a budget and choose a bounded, identical-packet Jev/chat pilot; audit fresh labels before a confirmatory evaluation. Aggregation and forecast migration remain a later stage.

Output SHA-256 `output/reports/classification/exp009_kl_historical_aa0e4e5.json`: `2bf3f1d2c2273e016deaf8acf0c31ad49ca70721cc4ece21d66d4c0225cd5b59`.

Output SHA-256 `output/reports/classification/exp009_offline_checks_aa0e4e5.json`: `a6cbb8f7713e80de5d615d134cef2f6373114d189ae87f313b52e9c2f79f253d`.
