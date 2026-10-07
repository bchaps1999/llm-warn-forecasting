# EXP-009 — Establishment classification pipeline replacement

**Date:** 2026-10-06. **Status:** implementation checked; offline data run pending. **Purpose:** exploratory infrastructure and validation. **Owner:** primary agent; design and final review delegated.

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
