# EXP-011 — Minimal chat output and establishment-evidence recovery

Date 2026-10-06; exploratory; status protocol tested; rematching feasibility audit in progress. Continues user-authorized rebuild and cumulative $5 budget.

Question: can a label/evidence-only chat response eliminate the synthetic-probability failures observed in EXP-010, and can we recover independent affected-establishment context for the existing matched K&L records without inventing notice identities?

Design: keep neutral task, taxonomy, model and exact 100 frozen pilot packets unchanged. Change only the chat output contract to choice and supporting evidence IDs; no generated confidence/probability vector. Preserve the old parser's optional-field support for historical replay; new chat replies record absent probabilities/confidence as absent. Jev raw outputs and old runs stay immutable. This is a single protocol correction evaluated on exposed records, not further prompt tuning or fresh model selection.

Offline evidence audit: search local project and sibling warn-live/warn-compliance files/history for original matched inputs and deployable site information. Examine keys/headers without printing secrets. Original benchmark lacks state/date. Never join by workers alone, infer missing geography from industry labels or merge company-name matches into notice identity. Distinguish candidate employer links from verified notice matches. Source codes stay outside strict requests; source-establishment labels remain a secondary diagnostic. Do not send extra data externally in this stage.

Planned checks: schema requests no synthetic scores; legacy replay unchanged; parser rejects duplicate/bad evidence and code; dry-run hashes/packet equality. Full tests and independent review. One live preflight then 100 same-packet calls if successful; max one attempt each, budgets $0.005 for preflight and $0.500 for pilot, max_call $0.005, 4,096 bytes, max_tokens 600. Checked GPT-4.1-mini rates from EXP-010 give conservative upper charge about $0.0026 at these limits. No new Jev calls. Recompute metrics with missing/failure/unknown denominators; compare protocol validity separately from classification accuracy, with unchanged historical/Jev context. Verify actual receipts/cost and global ledger independently.

Initial allowance: $0.505 allocated from $2.97 unreserved; unallocated $2.465. No FRED/forecast origins or horizons apply. Code commit before substantive runs; source data/derived/classification/exp010_pilot packets SHA-256 8c61b0227e20d6a8755f3b91092ca873664a36bad5ca58e771795eb66dedeacd. Exact commands, code commit, counts, hashes, null results and limits will be recorded below.

What happened: minimal chat contract implemented and tested; preflight and100-row live follow-up complete; results below.

## Offline checkpoint

Full unittest discovery: 48 passed, including 26 classification checks. New chat requests contain exactly choice/evidence_ids; old optional probability/confidence parsing remains available for immutable legacy receipts. No classification-task, taxonomy, evidence or temperature change. New chat responses store absent scores as absent. Corrected duplicate decision ID: classification DEC-009 (was mistakenly DEC-008); state-sample DEC-008 unchanged. Minimal output contract: DEC-010.

A targeted scout audit did not locate original matched K&L input CSVs in the inspected project paths/history. The saved benchmark lacks original state/date match keys; worker-only and company-only matching cannot recover a notice or affected establishment. No richer fields are attached and no extra source information is sent externally. Source compressed hash independently rechecked bc03ef628e502b638b7bac60396dde449cc2a66c4ad8e39053f6674393241e73; uncompressed contents hash de784a7be0cf3ad81300223869f792474f0a87e284cacb029cc1a7fe75c77be6. They are different byte streams, not an immutable-source change. Detailed search scope is recorded after scout clarification.

Independent preflight review: across all 100 frozen packets, task/taxonomy/evidence/temperature and Jev requests are unchanged. Maximum canonical chat request: 2,259 bytes. Old/new parsers reproduce identical saved results (chat 85 accepted / 15 rejected; Jev 100 accepted). Cost bounds and cumulative allowance independently checked.

Search scope: targeted filenames/current tracked list and Git history for data/classification predictions in this project; bounded filenames and data history in warn-compliance; `rg --files --hidden` with environment/cache exclusions and filename filters under `/Users/brendanchapuis/Projects/warn-live`, followed by export/projection/provenance documentation reads. No original matched input surfaced within those scopes. No large-export linkage search, exhaustive content/history scan, whole-disk search or new notice match was performed. A preliminary 2019 date-field count was withdrawn as an unvalidated heuristic and is not used. The scout first reported the decompressed-content hash as the file hash, corrected before reporting.

WARN-live paths inspected: warnlive/store/export.py; warnlive/enrich/notice_quality.py; warnlive/enrich/site_address.py; docs/notice-quality-handoff-2026-09-24.md; docs/2019-warn-address-availability.md. Source-backed affected-site address/city, site role/basis, date basis and source locators may be usable for its own notice-keyed corpus. Its projection omits site fields when multiple affected sites cannot be resolved; generic location may mix employer mailing and site roles. These facts do not establish a link to sparse K&L benchmark rows. Keep the K&L continuity test sparse until the original match keys are recovered; a fresh independent reference audit is a separate design choice.

## Paid follow-up and core results

Codecommit `db78b542a66b5ef4fc899083e41e517e4190cd8f`. Commands exited0; live stdout/stderr logged to output/reports/logs/exp011_chat_{preflight,pilot}.log.

```sh
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_pilot --output output/tables/classification/exp011_chat_dry --split benchmark --backend chat --model openai/gpt-4.1-mini --max-request-bytes 4096 --max-tokens 600
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_preflight --output output/tables/classification/exp011_chat_preflight --split benchmark --backend chat --model openai/gpt-4.1-mini --execute --budget-usd 0.005 --max-call-usd 0.005 --max-requests 1 --max-request-bytes 4096 --max-tokens 600 --max-attempts 1
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_pilot --output output/tables/classification/exp011_chat_pilot --split benchmark --backend chat --model openai/gpt-4.1-mini --execute --budget-usd 0.500 --max-call-usd 0.005 --max-requests 100 --max-request-bytes 4096 --max-tokens 600 --max-attempts 1
.venv/bin/python code/build/classify/evaluate_classification.py --bundle data/derived/classification/exp010_pilot --predictions output/tables/classification/exp011_chat_pilot/predictions.csv --output output/reports/classification/exp011_chat.json
```

Same100reference IDs and packets as EXP-010:100well-formed replies;71/100NAICS correct;3unknown;0failures/missing;97covered. Conditional accuracy71/97 =73.20%; CES75%; T/NT87%; worker-weighted NAICS64.59% across12,337workers. No new chat confidence/probabilities generated or inferred.

EXP-010 chat conditional accuracy61/84 =72.62%; validity85/100. EXP-011 fixes output validity, without claiming a meaningful increase in underlying classification knowledge from this small exposed sample. Historical75/100uses a different task and missing full original inputs; it is same-row continuity context only. Jev42/100with51unknown is unchanged cached context, not rerun. Neither source label auditing nor verified establishment evidence has been added.

EXP-011reported cost0.0181424USD (preflight0.0001872 +pilot0.0179552);100-noticepilot previously0.047752USD. Cumulative reported project costs0.070152224USD plus one unknown-cost receipt retaining0.01allowance. Permanent conservative reservations2.535 of5.00; unreserved2.465. These reservations are not billed charges. Final ledger/report `output/reports/classification/exp011_summary.json`.

No FRED retrieval, origins/horizons or heavy forecasts apply. Original raw source and frozen bundle hashes unchanged. All previous outputs remain immutable; requests, receipts and checkpoints stay local and untracked. Independent review recomputed all final counts and costs and found no metric or protocol regression. The later ordering discrepancy is documented below. Next: conclude whether a NEW matched notice sample can be rebuilt from raw sources; do not conflate it with recovery of the old924IDs.

Result SHA-256 `output/reports/classification/exp011_chat.json`: `9cc8a150c53193581806dc6303b7a4d40ecdf193a2dc09a85ae8519ff4655b9a`; summary `f4002920344ae0d29fdcba19a4064a5acce399a2798037d6ed946bff3b4a1cf3`.

## Provenance correction — completed resume ordering

Independent review found that the primary's no-network resume check rewrote EXP-010 chat predictions.csv from receipt/insertion order to the checkpoint's lexicographic ID order. The same check reordered EXP-011's CSV after its first summary. This contradicts a blanket byte-immutability claim for those CSVs; checkpoints, individual keyed rows, responses and numerical results are unchanged. The earlier no-op check asserted checkpoint bytes and no sends, but omitted CSV/receipt byte checks. Original reports stay immutable; a separate correction report links their historical hashes to current files and reconstructs the initial receipt-order byte stream without resending anything.

Correction: deterministic sorted-ID prediction serialization plus skip writes of identical artifact bytes. A regression starts notices in reverse ID order, then checks bytes and modification times for checkpoint/receipts/predictions on completed resume, with no added transport calls. New code hash changes deliberately prevent resuming an old run under changed implementation; no old paid output is rerun or repaired. All final live counts/costs came from db78b54; this serialization fix is a later code milestone.

Independent fix review verified the two reconstructed receipt-order hashes match frozen reports, the current hashes match lexical ordering, checkpoints are unchanged and all keyed rows are equal. The serialization fix passed 49 tests; reverse input ordering regression verifies all artifact bytes and modification times on completed resume.

Append-only correction artifacts: `output/reports/classification/exp011_provenance.json` reconstructs both historical receipt-order hashes and confirms equality of all keyed rows. `exp011_chat_reviewed.json` rescores the current CSV; `exp011_summary_reviewed.json` links the original summary hash and current files. Evaluation command above repeated with output `exp011_chat_reviewed.json` under code commit `7ceb3e0eeff1a6ae2ab1f803a23ac1826819bf15`; exit 0, all metrics unchanged. The temporary provenance generator initially failed an import before writing any outputs, then used `classification_data.PREDICTION_FIELDS` and completed without network access.
