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

## Production infrastructure milestone

Prepared88305 unique rich source-only packets at code0fa71885d813d4be82afa28e84c57d637c904c7b. Checks:1152/1152 benchmark packets identical; maximum canonical request8120bytes,0 above24000byte guard. Worker count missing1813; raw alignment86337 aligned/1965 conflicts/3absent, conflicting raw extras excluded.

Single locked SQLite WAL/FULL coordinator,8 HTTP workers, durable reservation before dispatch, raw response/prediction/usage atomic settlement. No automatic ambiguous resends; exact prior request+parser+receipt+reparsed output reuse only. Served version pinned to typesafe/jev-1.13-20260917. Unchanged labels prompt/1600tokens/probability contract. Known reported nonnegative usage settles reservations, unknown holds cap. Ten consecutive failures or auth/model/cost violations halt;429cooldown.

Allocation: cumulative USD10 approved; prior accounted USD0.172146246, local rolling allowance9.5 and per-request cap0.0015. Canary100 new attempts, then same frozen run resume pending up to88305totalattempts. Existing1152 benchmark predictions may reuse atzero new cost only after exact verification. No employer cache or label leakage. Implementer reports138 offline tests pass; primary and independent review before paid launch.

Independent infrastructure review cleared100-request canary after fixed project-wide persistent registration prevents duplicate production allocation, and successful/reused responses require allowed served-model identity. Primary reruns journal tests and repository hygiene before commit. Full initial suite138passed; project-lock/model guard tests added afterwards. No paid calls yet.
