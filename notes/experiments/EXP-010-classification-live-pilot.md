# EXP-010 — Live masked classification pilot

Date 2026-10-06; exploratory; status completed (exploratory pilot only). User authorized $5 cumulative project budget, recorded in AGENTS.md and notes/budget.md.

Question: do the Jev and chat backends work live, and what descriptive classification accuracy/abstention do they deliver on identical sparse K&L evidence? This is an exposed continuity diagnostic, not fresh holdout evaluation.

Design: one neutral task, no prompt/hyperparameter search or priors. Jev typesafe/jev-1.13 and chat openai/gpt-4.1-mini; 100 rows from distinct frozen employer name/ID/family groups. Pick the lowest SHA-256 EXP-010/parent-row/company rank per frozen employer group, then lowest 100 ranks. Selection uses no industry labels or previous predictions. Source CSVs retain labels privately; existing saved-test adapter masks all except company/workers. The same frozen pilot bundle goes to both backends. A separate one-row preflight repeats the first pilot employer solely to verify live transport/schema; those preflight results are excluded from scored 100. Preserve all failure/unknown mass.

Input: saved output/tables/classification/test_predictions.csv, SHA-256 14e03ef83eed400ce195d9ec76c6181bc600bf5231ac666268eefffa6b929d6f. Sampling CSVs and parent row-number manifest: data/derived/classification/exp010_sources_grouped/. Model pricing/availability snapshots: data/raw/openrouter/2026-10-06-model-pricing.json and 2026-10-06-jev-availability.json. General model catalog lacks Jev; its dedicated endpoints API returns availability and prices; undocumented decisions/models GET returned404 without charge. Initial sandbox GET failed DNS; escalated public GET succeeded.

Execution plan: prepare preflight and pilot bundles, commit code/instructions/design before paid execution; preflight each backend serially then only proceed after its valid response and cost check. Max one attempt per row, max $0.01 allowance, request <=4096 bytes, chat max_tokens1200; preflight budgets0.01 each and pilot budgets1.00 each. Total allocated2.02 of5.00. Background logs under output/reports/logs; durable receipts store exact raw responses locally.

Planned checks: exact packet equality across backends, no reference fields sent; live typed response validation; usage/cost and served model; zero duplicate paid attempts on resume; NAICS/CES/TNT accuracy, coverage, workers, macro-F1 and share bias on identical100 rows; old predictions rescored on same rows; independently recompute at least one count and cumulative costs from receipts. No FRED or forecast origins apply. Report tiny-sample uncertainty and employer-weighted selection; worker accuracy is descriptive, not deployment-representative. Save metrics and hashes; do not select a model or change a prompt from this pilot alone.

What happened: paid preflights and both 100-row runs completed; one schema error fixed, Jev precision replayed offline. Final results below.

Initial sampling attempt used names only (782 groups), then corrected before any paid calls to reuse the full frozen name/ID/family union (715 groups). The first exp010_sources/ attempt remains untracked and was never executed. Selected row numbers and both source hashes are frozen in the corrected sampling.json.

## Live protocol corrections (before scoring)

Jev preflight succeeded (cost0.000039228; served typesafe/jev-1.13-20260917). Chat preflight returned400: uniqueItems is unsupported in this provider's structured-output schema. Remove that request keyword; retain local duplicate validation. Failed attempt has no usage: reserve0.01 rather than claim zero cost. Allocate one additional preflight0.01; total2.03, unallocated2.97.

Jev main100 completed, but some responses were rejected by the sum-to-one tolerance: provider probabilities are quantized to hundredths. Accept Jev's explicit hundredth-valued probabilities within the mathematical n*0.005 rounding bound, without changing any value; retain stricter1e-6 for other precision/chat. Bounds, exact choice keys and winning-choice consistency remain required. Reparse all paid Jev receipts through the corrected parser in a new offline replay run; preserve the original run and its failures. These are protocol fixes, not changes to task, labels or model selection.

Precision range explicitly reviewed: 21 values rounded to0.01 permit sums0.895–1.105 (21*0.005). It is a protocol precision allowance, not a claim of exact normalization. Added1.01 and boundary acceptance/rejection tests; full suite 45 passed.

## Exact execution and artifact record

Design/budget commit `83cb3901cb2f945f03285e5dc4357a4e6b52adb5`; live-protocol fix commit `1926491fa4a5a886649b72e1c437cdfcc8e1e888`. Jev paid requests and the first rejected chat preflight used 83cb390; corrected chat and offline Jev replay used 1926491. Prompt, taxonomy and evidence did not change.

Offline preparation (code 83cb390 design recorded before paid calls; preprocessing code unchanged from aa0e4e5):

```sh
.venv/bin/python code/build/classify/prepare_classification.py --source saved-test data/derived/classification/exp010_sources_grouped/preflight.csv - --output data/derived/classification/exp010_preflight
.venv/bin/python code/build/classify/prepare_classification.py --source saved-test data/derived/classification/exp010_sources_grouped/pilot.csv - --output data/derived/classification/exp010_pilot
```

Paid execution commands, with stdout/stderr redirected to matching `output/reports/logs/<run_name>.log` (all exited0; prediction status also checked independently):

```sh
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_preflight --output output/tables/classification/exp010_jev_preflight --split benchmark --backend jev --execute --budget-usd 0.01 --max-call-usd 0.01 --max-requests 1 --max-request-bytes 4096 --max-attempts 1
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_preflight --output output/tables/classification/exp010_chat_preflight --split benchmark --backend chat --model openai/gpt-4.1-mini --execute --budget-usd 0.01 --max-call-usd 0.01 --max-requests 1 --max-request-bytes 4096 --max-attempts 1
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_pilot --output output/tables/classification/exp010_jev_pilot --split benchmark --backend jev --execute --budget-usd 1.00 --max-call-usd 0.01 --max-requests 100 --max-request-bytes 4096 --max-attempts 1
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_preflight --output output/tables/classification/exp010_chat_preflight_fixed --split benchmark --backend chat --model openai/gpt-4.1-mini --execute --budget-usd 0.01 --max-call-usd 0.01 --max-requests 1 --max-request-bytes 4096 --max-attempts 1
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_pilot --output output/tables/classification/exp010_chat_pilot --split benchmark --backend chat --model openai/gpt-4.1-mini --execute --budget-usd 1.00 --max-call-usd 0.01 --max-requests 100 --max-request-bytes 4096 --max-attempts 1
```

Jev original paid checkpoint SHA-256 `49cb31b9309fd38a5ad0b66c06ef8d59c3eb1c4811418d9619d747a16209882b`. A one-off read-only transform mapped every receipt ID to `[receipt.response]`, frozen at `data/derived/classification/exp010_jev_replay.json`, SHA-256 `95514a4da47d5ea8c97b7e6f8c562c2e84ca6968a88229de7b0ec3481b2da8ee`. All100 events replayed with no network; original93valid/7invalid results remain immutable.

```sh
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_pilot --output output/tables/classification/exp010_jev_replayed --split benchmark --backend jev --execute --replay data/derived/classification/exp010_jev_replay.json --budget-usd 1.00 --max-call-usd 0.01 --max-requests 100 --max-request-bytes 4096 --max-attempts 1
.venv/bin/python code/build/classify/evaluate_classification.py --bundle data/derived/classification/exp010_pilot --predictions output/tables/classification/exp010_jev_replayed/predictions.csv --output output/reports/classification/exp010_jev.json
.venv/bin/python code/build/classify/evaluate_classification.py --bundle data/derived/classification/exp010_pilot --predictions data/derived/classification/exp010_pilot/historical_predictions.csv --output output/reports/classification/exp010_historical.json
```

Live commands exited0 even for a failed prediction: a complete execution is not the same as a successful prediction. The HTTP400 preflight was checked before further chat calls. Replay reservations are synthetic accounting inside the replay runner and are excluded from the project spending ledger.

Pilot source SHA-256 `5f3e3ecec4e8b385fd1a4b8a3116f031739921f43b40ae760d708271ef77c816`; 100 rows, 100 distinct frozen parent employer groups, 12,337workers. Pilot packet SHA-256 `8c61b0227e20d6a8755f3b91092ca873664a36bad5ca58e771795eb66dedeacd`; reference SHA-256 `e6c6d2ee6c5b8d54db1aec305babce10739dfae7767746f819a6409b96c0ae28`. References are not sent to either model.

## Results and interpretation

| Output | NAICS correct/all | Covered | Explicit unknown | Invalid | Worker accuracy |
|---|---:|---:|---:|---:|---:|
| Historical saved predictions | 75/100 | 100 | 0 | 0 | 73.33% |
| Jev, uniformly replayed with precision correction | 42/100 | 49 | 51 | 0 | 53.03% |
| GPT-4.1-mini | 61/100 | 84 | 1 | 15 | 56.29% |

Jev conditional NAICS accuracy42/49 =85.71%; chat61/84 =72.62%. CES accuracy historical79%, Jev44%, chat66%; T/NT91%,47%,78%. Missing and failed predictions remain in every primary denominator. Both live backends were given identical masked packets. The historical model had a different task/prompt and its full original validation inputs are missing; the historical row is continuity context, not a controlled model comparison.

All100 Jev paid responses served typesafe/jev-1.13-20260917. All100 chat responses served openai/gpt-4.1-mini. Chat's15 invalid outputs violate sum-to-one validation; retained as failures without rescaling or selectively rescuing their sector choices. No prompt, threshold or model was chosen on the basis of reference results. Future chat work should consider omitting generated probability vectors when only a label/evidence decision is needed; this is a proposed change, not run in this experiment.

The evidence is only employer name and workers; Jev often abstains rather than infer an establishment's activity. The results do not establish establishment-level accuracy, forecast usefulness, or a definitive model ranking. Improving independent affected-site evidence and auditing fresh reference labels is the next research step. Source-coded warn-live notices were not sent to models in this pilot.

Known reported cost$0.052009824 across203 paid attempts; one failed HTTP400 preflight has unknown cost and retains its0.01reservation. Total conservative allocation/reservations2.03; unreserved budget2.97. Replay cost excluded. See notes/budget.md and finalsummaryJSON.

Verification: full suite 45 passed; after boundary-test extension,23 classification and10 hygiene tests passed. Live resume invoked with network transport patched to raise if called:100 attempts unchanged, zero new sends, byte-identical checkpoint. Independent review recomputed Jev42/100, covered49/100, unknown51/100 and6,542/12,337worker accuracy; verified100 distinct parent groups and exact replay preservation. Final independent review verified chat61/100, unknown1, invalid15, covered84; identical100IDsets; paid203 attempts/costs and hashes. Chat invalid sums range1.03–1.90 and remain failures. The reviewed summary explicitly distinguishes historical continuity from a controlled comparison; its predecessor is preserved.

```sh
.venv/bin/python code/build/classify/evaluate_classification.py --bundle data/derived/classification/exp010_pilot --predictions output/tables/classification/exp010_chat_pilot/predictions.csv --output output/reports/classification/exp010_chat.json
```

Final small artifacts: output/reports/classification/exp010_{jev,chat,historical,summary}.json; per-run predictions.csv under output/tables/classification/. Raw receipts/checkpoints stay local and untracked, with hashes in summary. Original paid outputs remain unchanged; no full-data classification or forecasting migration was performed.

Final reviewed report: `output/reports/classification/exp010_summary_reviewed.json`, SHA-256 `049fe5c4a4e32ff86f0d2937d555cee1559094d838bcf4b7dfe156273c1cd619`. Reported charges plus the unknown-cost allowance total $0.062009824; the more conservative permanent request reservations remain $2.03.

Exact label-free rank: `SHA256(f"EXP-010|{one_based_parent_row}|{company}")`. Parent groups come from EXP-009 splits.csv. Selected parent row indices (frozen order): `[506, 84, 136, 117, 531, 115, 463, 269, 238, 230, 808, 42, 87, 554, 379, 912, 258, 859, 908, 246, 523, 644, 829, 260, 279, 313, 668, 157, 664, 818, 272, 474, 584, 185, 878, 748, 423, 271, 86, 670, 166, 471, 905, 280, 304, 726, 194, 541, 5, 917, 921, 10, 712, 597, 824, 763, 884, 700, 412, 772, 178, 416, 696, 381, 282, 866, 221, 754, 341, 685, 611, 482, 796, 600, 434, 727, 633, 96, 552, 138, 659, 25, 774, 617, 77, 261, 49, 12, 766, 283, 869, 694, 103, 922, 151, 128, 767, 268, 588, 311]`.
