# EXP-019 — Full warn-live rich-input classification

**Status:** planned. **Purpose:** exploratory production build. **Date:** 2026-10-07.

## Question and design

User authorizes scaling and classifying all notices within cumulative $10 budget. Freeze source `data/raw/warn_live/2026-10-06-bc03ef628e50.csv.gz` (88,305 unique dedupe IDs, SHA bc03ef628e502b638b7bac60396dde449cc2a66c4ad8e39053f6674393241e73); aligned raw-extra snapshot `data/raw/warn_live/2026-10-07-notice-source-evidence.json.gz` (SHA a8a417556fba8e78445cab2a57d95cae41e79b61fd918c96ebfc4f77db868988). Use unchanged Jev1.13 label-only criteria, source-only rich evidence, 20 probabilities/hard argmax, no industry priors/calibration/abstention. Classify every source row; downstream date/scope/amendment/coverage exclusions are recorded separately. Unknown workers are not fabricated. Preserve all prior data and predictions.

Existing serial runner rewrites every receipt/response/checkpoint at each attempt; it must be strengthened before an88k run. Production adapter must support rich inputs without K&L matching. Reuse only exact packet/request-identical completed results from EXP018 with frozen response/transform/provenance, never company-level answers or labels. Journal durable per-attempt reservations and responses; enforce global cumulative cost plus unknown/in-flight caps, bounded concurrency, no blind resending of unresolved attempts, stable resume identity, periodic atomic exports. No new matching/label repair.

## Planned checks

Export hash/rowcount/ID uniqueness; raw-extra alignment/missing/conflicts; benchmark-production packet/request equality; mask/code leakage; missing fields and request sizes; journal crash/timeout/resume/locking/settled budget/concurrent reservations; scaling batch replay tests; failure/missing worker accounting; reused/new prediction reconciliation; read-only source ingestion; classify current records without blanket excluding current_version>1. Classifier failures remain visible; no abstention or outcome-guided acceptance. Code committed before source build/live run. Independent infrastructure and final receipt/output reviews.

## Budget and execution

Authorized cumulative $10, prior accounted $.172146246, remaining $9.827853754. Approximate full-source cost at observed benchmark rates $5.2, not guaranteed. Exact per-call cap and production allocation must be recorded after current public pricing check and request inspection. No new sources or paid model calls yet. Code commits, exact commands, source/output hashes, attempt/reuse counts, failures/costs and verification follow.

Production adapter milestone: common rich_packet helper now constructs identical evidence for matched and unmatched source rows; allexportrows retained and allreferencesunlabelled. Full126tests pass beforecommit; no modelcalls. Historicalserialrunner unchanged. Scalingplan:8HTTPthreads/singleSQLitecoordinator WAL/FULL/lock, nano-dollarrollingaccountingknownplusunknown/inflightcaps, rawresponseandoutput durability, no blind ambiguousretry, exactrequestvalidatedreuse, periodicexports. Independentinfrastructurereview precedes paidlaunch.
