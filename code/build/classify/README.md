# code/build/classify/

Prepare, classify and evaluate notice-specific establishment industry. Preparation,
evaluation, dry runs and fixture replay are offline; only explicit model execution
makes paid OpenRouter calls. No empirical industry priors or tuning search.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `prepare_classification.py` | entry point | Freeze masked inputs, complete rich warn-live production or full/labelled/paired matched validation | manual |
| `apply_model.py` | entry point | Budgeted serial Jev/chat execution, dry run, replay, receipts and compatibility export | manual |
| `apply_production.py` | entry point | All-notice eight-worker execution with durable dual-budget ledger, canary resume and verified exact reuse | manual |
| `close_production_campaign.py` | entry point | Append a reconciled cumulative closure for a finished campaign to the project ledger | manual |
| `select_refresh_notices.py` | entry point | Select new or evidence-changed notices after a warn-live refresh and write their export rows | manual |
| `combine_predictions.py` | entry point | Merge earlier and refreshed predictions into one complete table with packet-hash checks | manual |
| `clear_credit_halt.py` | entry point | Free provider credits GET followed by audited credit-only halt clearance after explicit restored-funding assertion | manual |
| `evaluate_classification.py` | entry point | Score by reference pool/split with optional benchmark strata, confusion and employer-group sampling-stability intervals | manual |
| `build_match_candidates.py` | entry point | Audit K&L/LayoffData candidates or corroborate K&L/warn-live pairs | manual |
| `aggregate_classification.py` | entry point | Allocate hard and expected workers by explicit date role with accounting | manual |
| `snapshot_notice_evidence.py` | entry point | Freeze versioned original source fields from read-only warn-live SQLite | manual |
| `recover_credit_declines.py` | entry point | Exact-request sequential manual credit recovery and new complete prediction merge | manual |

Inputs use explicit adapters: `saved-test` for the sparse exposed K&L predictions,
`kl` for restored matched inputs with true notice IDs, `warn-live` for notice-keyed
exports, and `cleaned` for clean legacy rows carrying `notice_id`. K&L saved employer
IDs are not notice IDs; the sparse adapter assigns source-hash/row-index record IDs.
Its absent geography/dates remain absent. Source establishment labels in warn-live
are a separate diagnostic, not a representative final validation population.

Example offline preparation and scoring (output paths must be new):

```sh
.venv/bin/python code/build/classify/prepare_classification.py --source saved-test output/tables/classification/test_predictions.csv - --output data/derived/classification/kl_sparse
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/kl_sparse --output output/tables/classification/kl_dry --split benchmark
.venv/bin/python code/build/classify/evaluate_classification.py --bundle data/derived/classification/kl_sparse --predictions data/derived/classification/kl_sparse/historical_predictions.csv --output output/reports/kl_historical.json
```

The historical evaluation is a continuity check, not a new model accuracy result.
Use the same masked packet builder for every backend. A fresh benchmark on genuinely
uncoded notices requires independently established labels; richer text and calibrated
probabilities remain subsequent experiments.

Execution and dry runs select development packets by default. Use explicit
`--split benchmark` for exposed K&L, `--split calibration` or `--split test` for
frozen evaluation, and `--split all` for a deliberate production pass. Split
selection is part of the resumable run fingerprint. Dry runs save inspectable
requests; execute into a different output directory.

After the user restores account funding, the command
`clear_credit_halt.py --run RUN --funding-restored --reason TEXT` may clear only
a registered run's consecutive-failure halt when every failed event is HTTP402
with an Insufficient credits error whose `error.metadata.limit_source` is exactly
`openrouter_credits`. Actual live responses are outer JSON strings; parsed replay
and nested-error-string compatibility forms are also supported. Missing or other
limit sources cannot be cleared by restored account funding. Before clearance it loads the environment/.env
key and makes one free authenticated [OpenRouter credits GET](https://openrouter.ai/docs/api/api-reference/credits/get-credits)
with a 30-second timeout, requiring HTTP200 and finite numeric
`total_credits - total_usage > 0` using Decimal arithmetic. Unavailable/malformed
or nonpositive balances block clearance. Available credit and the check timestamp
are recorded; keys and raw headers are not. The library itself remains offline.
It holds the fixed project budget lock and
run lock, preserves every job/receipt/response/reservation/charge, and appends
`credit_recovery_events` in the SQLite metadata. It sends no model requests, refunds
no reservations and retries no failures. Resume the original unchanged production
command to process only pending notices; other halt types cannot use this helper.

Live execution requires `--execute`, `--budget-usd`, and `--max-call-usd`, with
`OPENROUTER_API_KEY` in the environment or project `.env`. Every attempt permanently
reserves the conservative per-call allowance, including retries and timeouts.
This is application admission control, not a provider-enforced billing cap. Never
choose an allowance smaller than the provider's possible request cost. Jev defaults
to `typesafe/jev-1.13`; chat requires an explicit model. No live model accuracy or
live API compatibility was verified in EXP-009. EXP-010 records the subsequent
live pilot and required schema/precision fixes.

Compatibility export writes a new source-preserving table by `notice_id`/`dedupe_key`
after checking the frozen source and prediction packet hashes, and retains the run
fingerprint with `predicted_naics_code` and `predicted_naics_label`. It does not overwrite historical
`warn_clean_ind_enhanced.csv` or automatically switch the forecasting sample.

Live protocol checks in EXP-010: chat schemas omit unsupported `uniqueItems` but
local evidence duplicates are rejected. Jev hundredth-valued probability outputs
are accepted within n*0.005 rounding error (21 choices: 0.895–1.105); other
precision and chat retain 1e-6 tolerance in legacy replay. Historical raw values
are never rewritten; the new probability contract below defines operational transforms. Paid receipts remain local; offline replay is not spending.

EXP-011 historically simplified chat outputs to sector choice and supporting evidence IDs.
That minimal contract remains available only for historical replay. New runs
use the mandatory probability contract below; raw typed scores remain preserved.

New prediction CSVs use deterministic notice-ID order. A completed resume keeps
identical checkpoint, receipt and prediction files byte-identical without updating
their modification times. EXP-011 documents the historical ordering discrepancy.

The separate LayoffData matching audit never creates trusted notice IDs or classification packets. Run offline with a new destination:

```sh
.venv/bin/python code/build/classify/build_match_candidates.py --kl-dir data/raw/kl_replication/Sections2_3/data/data_input/2021m12update2/state_WARN --layoffdata data/raw/warn_raw.csv --output data/derived/classification/exp012_match_candidates
```

Default dates are 2019-01-01 through 2019-12-31; adjust `--start-date` and `--end-date`. Known unsupported K&L notice-date roles are excluded, all surviving date roles remain unaudited, and original ambiguous Cartesian edges remain visible before effective-date guards. Separate references do not influence matching. Every link and reference-unit verification flag is false. Do not feed these snapshot row IDs to the `kl` classification adapter.

K&L `naics_2digit` references accept explicit sector names and numeric NAICS codes. Named references use an exact allowlist mapped to canonical codes; unknown names remain invalid. Raw values are retained and normalization never affects candidate keys or eligibility.

## Probability contract

New executions require probabilities for every canonical NAICS sector and a hard argmax choice; no unknown/abstention choice. Evidence may be empty when unsupported. Default `--contract probability`; `--contract legacy` is only for offline historical replay. Old outputs are preserved. Chat requires exact sector keys and simplex validity; malformed replies remain failures. Jev raw scores are retained separately from an operational vector: nonunit hundredth-rounded scores are projected within closed ±0.005 rounding intervals onto the simplex, with transformation metadata. This is a numerical convention, not calibration.

Evaluation adds natural-log loss (null plus an infinity flag for true-class zeros), explicitly clipped loss at 1e-15, unhalved multiclass Brier, notice/worker weighting, coverage, saved per-row scores and fixed-bin reliability. Proper scores condition on valid probabilities; failures remain in full accuracy denominators. CES/TNT probabilities sum NAICS mass before argmax. Existing hard-choice group metrics remain for continuity. No fitted calibration or industry priors; employer-clustered uncertainty remains deferred.

Probability-weighted aggregation is separate from the historical forecast build:

```sh
.venv/bin/python code/build/classify/aggregate_classification.py --bundle BUNDLE --predictions RUN/predictions.csv --date-field received_date --output NEW_DIR
```

Outputs contain hard/expected monthly sector totals and accounting for unallocated worker mass and absent dates/states/workers. Choose one explicit date role; no inference of reporting coverage, public availability or true zeros. No automatic switch to forecasting inputs.

EXP-014 Jev probability interpretation derives hard labels from the validated operational vector and preserves provider choice as diagnostics. Its disagreement does not reject an otherwise valid Jev distribution; chat and legacy retain their consistency checks. Quantization-aware loss bounds assume closed hundredth-rounding intervals and the full simplex; they are separate diagnostics, not smoothing or calibrated latent probabilities. Exact exported-vector log loss remains unchanged.

EXP-015 adds an optional fixed `--prompt-profile definitions` to `apply_model.py`, using concise neutral descriptions for all20sector criteria. Default remains `labels`; task, evidence and sector keys are unchanged. Profile and exact criteria enter run/resume identity. This is a bounded exploratory comparison against K&L ground truth, not automatic adoption.

`code/explore/audit_probability_adjustments.py` separately scores the fixed uniform-mixture grid from frozen evaluation reports. Mixing is explicit and label independent; it is not calibration or a 2019-share prior. NAICS argmax is unchanged, while grouped argmax can change. It does not overwrite predictions or feed production aggregation.

## Realistic matched validation

`apply_production.py --bundle BUNDLE --output NEW_RUN` freezes all requests in SQLite without network calls. Explicit `--execute` dispatches up to eight HTTP workers, with one exclusively locked SQLite WAL coordinator (`synchronous=FULL`). Default local allocation is `$9.5`, global ceiling `$10`, already-accounted prior spend `$0.172146246`, and per-call reservation `$0.0015`; explicit arguments freeze these settings. Amounts use conservative integer USD nanounits. Each reservation commits before sending; nonnegative finite reported cost (including known zero) replaces that cap even for failed responses, while unknown usage retains it. There is one attempt per notice and no hidden retry.

Start with `--max-requests 100`, inspect the canary, then increase that cumulative new-attempt pacing ceiling on the same run. It is excluded from request identity. Existing reserved/dispatched attempts become unresolved failures on restart, retain their caps and are never resent. Only pending notices can dispatch. Authentication failure, model mismatch, above-cap charges and repeated 429s stop new dispatch; cooldown also pauses admission. Atomic predictions/receipts snapshots are exported every 500 completions and at the end; SQLite holds raw response, prediction, receipt and settlement in one transaction. Snapshot artifacts may lag the journal between exports.

Freeze the actual expected provider version with `--served-model typesafe/jev-1.13-20260917`; only that exact version or the configured request alias is accepted, never arbitrary prefix upgrades. EXP-018 exact reuse additionally requires `--max-tokens 1600`. A durable consecutive-failure counter halts at `--failure-threshold 10` by default and resets only after a completed response. `--reset-rate-limit` explicitly clears only a rate-limit halt after its cooldown expires; it resumes pending notices and never retries previous 429s or unresolved attempts. Other systemic halts remain sticky for review.

Successful responses and exact reuse require a nonempty actual served-model field. Live execution holds the fixed project-wide `.production_budget.lock` beside `.production_budget.json` under `output/tables/classification/` for the full run. Registration freezes campaign identity, destination, ceiling and prior allocation once; a different directory or identity cannot create another allocation from the same static prior. Same-run canary/resume is allowed. Explicit `--project-ledger TEMP_PATH` is available for offline/dry-run tests only; live execution cannot bypass the fixed project ledger.

Successive campaigns (DEC-028): `close_production_campaign.py --identity ID --cumulative-usd TOTAL --evidence PATH` appends a closure with the reconciled cumulative project total (known costs plus retained unknown caps) and converts the ledger to schema v2. A new campaign registers only when every earlier campaign is closed, its destination is new, its `--prior-spend-usd` equals the latest closed total exactly and prior plus local budget fits the ceiling. Closed campaigns cannot resume or be recovered. After a warn-live refresh, `select_refresh_notices.py` chooses new notices and notices whose evidence changed beyond volatile register metadata; `prepare_classification.py` builds their bundle from the written export rows; `combine_predictions.py` keeps earlier predictions for the rest.

`--reuse-run PRIOR_RUN --reuse-bundle PRIOR_BUNDLE` admits only exact prior notice packet/request URL-body hashes with matching model/task/criteria/parser configuration, a reparsed raw response equal to checkpoint and CSV predictions, and nonnegative consistent reported usage already covered by prior spend. Legitimately changed production packets skip reuse and are classified anew; corruption of trusted prior packet/request hashes raises an error. Reuse records zero new charge and immutable lineage; employer names alone never authorize reuse. Reference CSVs are not model inputs. The historical serial runner is unchanged.

Rich production preparation uses `prepare_classification.py --source warn-live EXPORT.csv.gz - --raw-evidence SNAPSHOT.json.gz --seed EXP-019 --output NEW_DIR`. This freezes every unique export notice by its actual `dedupe_key`, with the identical rich evidence/alignment logic used for matched benchmark packets. No K&L match, date/state/scope/amendment eligibility or employer reuse filters apply. All references are unlabelled with blank industry codes; original date roles/precision, scope and amendment/version facts remain in packets. Use explicit `--split all` for a complete classification run and apply analysis eligibility later.

The production metadata records export/raw-evidence hashes and row counts, alignment statuses, field coverage/missing fields, unsupported containers and excluded source fields. A hashed `evidence_provenance.jsonl` preserves every row's field provenance. Standard source path/hash metadata supports compatibility export by `dedupe_key`. Invalid/duplicate notice IDs or malformed required evidence fail preparation without publishing; rows are never silently dropped. Publication is atomic and refuses existing destinations. Warn-live preparation without `--raw-evidence` retains the older masked adapter.

Optional evaluation `--diagnostics --bootstrap-replicates 2000 --bootstrap-seed EXP-018` adds public-benchmark diagnostics to the new report; default reports are unchanged. It samples G employer groups G times with replacement, preserving all notices and multiplicity per group draw. Notice/worker accuracy includes failed and missing predictions; Brier, clipped log loss and exact log loss condition on valid probabilities with explicit row/worker coverage. The 95% nearest-rank percentile intervals describe benchmark sampling stability, not population generalization. Infinite exact-loss replicates remain in percentile order with endpoint infinity flags and an infinity fraction; only undefined denominators are omitted, with their fraction recorded.

Diagnostics include notice/worker confusion counts, actual/predicted class balance and strata for packet state, admitted source fields whose normalized names start with `industry`, nonempty site/address fields, and checked prior employer-group exposure. Business-description fields do not count as Industry fields. Address presence does not verify an establishment role. `exposure.csv` is separately hash-checked and never added to model evidence; absent/unchecked prior information is reported as unchecked. All diagnostics use the same saved per-row scores and accuracy conventions as the evaluator.

`build_match_candidates.py --warn-live SNAPSHOT --full-history --output NEW_DIR` adds a conservative corroborated route: exact state/notice-day/positive workers, globally unique partners, and independently reported effective-day agreement. Known month-only, inferred, contradictory, amended and explicit aggregate-scope rows remain excluded. Every candidate and source row remains auditable; K&L labels never select links. This is a documented working correspondence rule, not a shared source-ID proof.

`prepare_classification.py --matched-bundle MATCHES --raw-evidence SNAPSHOT.json.gz --exclude-bundle PRIOR --sample-size 100 --seed SEED --output NEW_DIR` retains the default `--sampling-policy new-test`: one label-valid notice per new test employer group by fixed hash, excluding prior benchmark employers. Explicit `--sampling-policy all-labelled` selects one label-valid notice per employer group across all historical partitions, retaining prior groups with exposure flags; its paired `trial_rich`/`trial_sparse` use the `benchmark` split. The prior bundle is optional under all-labelled; omitted prior information is marked unchecked, not evidence of no exposure. Pass the actual prior bundle to record known exposure.

Both policies preserve historical partitions in `full/` and save every valid-reference row in `labelled/` with a `benchmark` split, including multiple notices per employer. This is a public K&L benchmark with no holdout claim. The sampled trials remain one notice per group. Hashed `exposure.csv` files and metadata record prior-employer and propagated employer-group exposure outside model packets. K&L reference values do not rank the sample; validity determines benchmark eligibility. Rich schema preserves observed dates/precision, location/site roles, workers/scope and filing context. Only allowlisted original source fields enter, with field provenance; exported industry/NAICS/SIC and parent enrichments are excluded. Historical minimal packets still load. Existing paid paired diagnostics remain separate frozen artifacts.

`snapshot_notice_evidence.py --database DB --notice-export CSV.gz --output NEW.json.gz` reads the local warn-live database without writing it. Raw source fields are admitted during preparation only after exact core-field/current-version agreement with the frozen export. This is retrospective notice evidence, not proof of historical posting availability.

`recover_credit_declines.py` provides explicit one-shot manual recovery after production finishes. It holds the fixed project/run locks, requires confirmed provider-credit rejections and retained original caps, and registers execution in a separate fixed recovery file before any send. Each identical request is dry-checked and its reply independently reparsed before the next notice. Additional caps must fit the cumulative project budget; original failures/caps remain. Existing destinations or registrations refuse execution rather than silently retrying. The merged predictions and original/recovery lineage are new local artifacts.
