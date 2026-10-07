# EXP-013 — Mandatory sector probabilities and proper scoring

**Status:** completed for implementation, protocol pilot and arithmetic validation; fresh establishment validation remains pending. **Purpose:** exploratory. **Date:** 2026-10-07. **Owner:** primary agent; independent design and implementation review planned.

User requests log loss alongside accuracy, probabilities for aggregation, and no model abstention. Replace the default request contract with 20 canonical NAICS sector probabilities plus argmax choice; weak evidence should yield uncertainty rather than a fabricated evidence rationale. Unknown is not a valid successful new prediction. Transport/schema errors remain failures, never forced defaults. Legacy replay is explicit and separate; old artifacts remain unchanged.

Model scores are uncalibrated. Chat distributions must satisfy the simplex; do not repair grossly inconsistent vectors. Jev's documented hundredth rounding may require a disclosed sum normalization within its precision bound; preserve raw scores/responses and transformation metadata. No test labels, industry priors, historical sector shares or model selection feedback enter requests.

Evaluate log loss, clipped log loss with explicit epsilon 1e-15 and zero-probability counts, unhalved multiclass Brier, hard accuracy, and worker-weighted equivalents. Proper scores use valid probability predictions only, with scored-row/worker coverage shown; missing/failures retain full accuracy denominators. Aggregate coarse probabilities by summing sectors. Fixed-bin reliability is descriptive only; no fitted calibration on exposed pilot. Expected worker shares and monthly sector totals accompany hard assignments, with excluded rows/worker mass explicit.

Planned checks: exact keys, finite nonnegative probabilities, sum and choice consistency; no abstention; empty evidence allowed without inventing support; strict chat and precision-bounded Jev transforms; numerical zero losses, hand-computed Brier/log loss and weights; coarse probability mass conservation, fixed bins, failure coverage; legacy replay separation, fingerprint/resume compatibility, budget admission, independent recomputation, repository hygiene.

Inputs: frozen EXP-010 100-notice pilot and one-notice preflight, exposed sparse K&L benchmark; EXP-012 candidate pool remains ineligible for validation until identity and label-unit audit. Code commit before substantive runs. Initial offline build/tests/dry runs/replay incur no paid charge. No FRED, forecast origins or horizons. Existing cumulative reservations $2.535 / $5; $2.465 unreserved, reported $0.070152224 plus one unknown earlier preflight. Any new live allowance must be recorded before calls.

## Execution and results

Pending.

Design review: freeze Jev rounding projection as Euclidean projection onto sum-one within closed max(0,r−0.005)..min(1,r+0.005) intervals, only for feasible hundredth-quantized scores. Retain raw values/sum, provider choice and transform. Tiny floating-point mass deviations normalize explicitly; gross chat invalidity remains a failed response. Deterministic taxonomy-order ties supply stored hard choices. Shared validator hash enters resume fingerprint; duplicate JSON and null choices rejected. Monthly publication uses existing tested no-replace publisher and saves unallocated-worker accounting.

Live follow-up allocation recorded before execution: at most 202 attempts, $0.005 each, total $1.010, within existing project cap. Same exposed EXP-010 packets. Preflight once per backend; stop that backend on invalidity. Request bytes≤5,000; max_tokens1,600; max_attempts1. Public pricing refreshed 2026-10-07 and saved immutably. No fresh accuracy/calibration claim from these exposed sparse inputs, no fitted calibration, and no paid classification of unverified EXP-012 candidates.

Pre-run implementation checks: full offline suite passed 85 tests, including mandatory contract, score arithmetic, legacy replay and hygiene. Logs `/tmp/warn-exp013-final-tests.log`. Independent review caught null-choice repair and a missing validator dependency hash; both fixed with regressions. Historical score alias removed to keep one shared validator. Commit before frozen-packet dry runs or live sends.

Final review found aggregate prediction-file replacement could mismatch totals and a later file hash. Fixed by hashing and parsing the same byte snapshot; concurrent-replacement regression checks the saved manifest identifies exactly the rows used. Missing aggregate choice is invalid/unallocated. No paid calls before the code milestone.

Live checkpoint at code `291a51fd0b9b48184a062dd35091c22a8cf1d05f`: 100-packet dry runs fit caps (Jev2,119 bytes, chat3,579 bytes). Jev one-notice preflight succeeded, reported $0.000039228. Chat preflight HTTP200 returned probabilities summing to1.11 and was correctly rejected; reported $0.000468. Chat backend stopped: no100-notice chat pilot, retry or score normalization. Jev100-notice pilot proceeds under its reserved $0.500. This is protocol failure, not permitted model abstention.

## Exact commands

All commands below ran at code commit `291a51fd0b9b48184a062dd35091c22a8cf1d05f` and exited0. A status-invalid response can still leave the runner process exit0; inspect predictions/receipts, not shell status alone.

```sh
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_pilot --output output/tables/classification/exp013_jev_dry --split benchmark --backend jev --model typesafe/jev-1.13 --max-request-bytes 5000 --max-tokens 1600
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_pilot --output output/tables/classification/exp013_chat_dry --split benchmark --backend chat --model openai/gpt-4.1-mini --max-request-bytes 5000 --max-tokens 1600
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_preflight --output output/tables/classification/exp013_jev_preflight --split benchmark --backend jev --model typesafe/jev-1.13 --execute --budget-usd 0.005 --max-call-usd 0.005 --max-requests 1 --max-request-bytes 5000 --max-tokens 1600 --max-attempts 1 > output/reports/logs/exp013_jev_preflight.log 2>&1
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_preflight --output output/tables/classification/exp013_chat_preflight --split benchmark --backend chat --model openai/gpt-4.1-mini --execute --budget-usd 0.005 --max-call-usd 0.005 --max-requests 1 --max-request-bytes 5000 --max-tokens 1600 --max-attempts 1 > output/reports/logs/exp013_chat_preflight.log 2>&1
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_pilot --output output/tables/classification/exp013_jev_pilot --split benchmark --backend jev --model typesafe/jev-1.13 --execute --budget-usd 0.500 --max-call-usd 0.005 --max-requests 100 --max-request-bytes 5000 --max-tokens 1600 --max-attempts 1 > output/reports/logs/exp013_jev_pilot.log 2>&1
.venv/bin/python code/build/classify/evaluate_classification.py --bundle data/derived/classification/exp010_pilot --predictions output/tables/classification/exp013_jev_pilot/predictions.csv --output output/reports/classification/exp013_jev_scores.json
```

The primary preflight guard command intentionally failed an assertion on chat's invalid response and stopped that backend. Jev's separate valid preflight authorized its pilot; no100-notice chat pilot ran. One Jev pilot response gives a nonmaximal choice (11=.29,81=.30), so it is invalid rather than silently changed. 99/100 valid probabilities, no model abstentions;66/100 correct NAICS including the failure in the denominator. On99valid responses, Brier0.46505702020202017; worker-weighted0.3831332051282051. Seven true-class probabilities are exactlyzero, so exact log loss is infinite; clipped loss at1e-15 is3.2648400486704894 (worker-weighted2.206889070188743). These are exposed sparse-packet diagnostics, not held-out establishment performance or calibration. All per-row probabilities/scores and fixed-bin reliability are saved.

Known reported new costs $0.004234224 over102paid attempts; permanent reservations $0.510. Cumulative reported $0.074386448 plus earlier unknown receipt retaining$0.01; cumulative reservations$3.045 of$5, unreserved$1.955. Synthetic replay reservations are not paid attempts or ledger charges. Summary/hashes: `output/reports/classification/exp013_summary.json`. Raw receipts/checkpoints remain local and untracked.

## Offline end-to-end arithmetic fixture

Two synthetic notices with workers10/30 and known labels31-33/23 test scoring and monthly allocation, not source validity. Inputs: `data/derived/classification/exp013_synthetic_inputs/source.csv` SHA1742b7d5a2a8ea1faf0a0f63745ac364fc33dc3cfabb7ce37be2f6a32e15e62b; replay SHAe4397f637b724978cfc9411881b8084058f3d339e5bc10ef2281d0093791fd45. These were generated offline from explicit fixture values, not actual notice observations.

```sh
.venv/bin/python code/build/classify/prepare_classification.py --source kl data/derived/classification/exp013_synthetic_inputs/source.csv id --output data/derived/classification/exp013_synthetic_bundle
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp013_synthetic_bundle --output output/tables/classification/exp013_synthetic_replay --split benchmark --backend jev --model synthetic-offline --execute --replay data/derived/classification/exp013_synthetic_inputs/replay.json --budget-usd 0.010 --max-call-usd 0.005 --max-requests 2 --max-attempts 1
.venv/bin/python code/build/classify/evaluate_classification.py --bundle data/derived/classification/exp013_synthetic_bundle --predictions output/tables/classification/exp013_synthetic_replay/predictions.csv --output output/reports/classification/exp013_synthetic_scores.json
.venv/bin/python code/build/classify/aggregate_classification.py --bundle data/derived/classification/exp013_synthetic_bundle --predictions output/tables/classification/exp013_synthetic_replay/predictions.csv --date-field received_date --output output/tables/classification/exp013_synthetic_aggregate
```

All exit0, zero network calls. Independent review recomputes logloss ln2, weighted1.5ln2; Brier.5625, weighted.84375; expected manufacturing32.5/construction7.5 vs hardmanufacturing40; all allocated workers sum40. Review `exp013_reviewed.json` includes exact verifier source/command and artifact hashes. This verifies arithmetic only. Existing K&L sparse packets lack dates/state and therefore cannot demonstrate a monthly empirical series; a verified dated notice universe remains needed. No historical forecast aggregates were overwritten or migrated.

Model scope: user chose “Keep Jev only for now” on2026-10-07. No DeepSeek calls or replacement chat pilot. Current catalog lists deepseek/deepseek-v4.1-flash; availability is not project validation. DEC-013 records this choice. Remaining empirical task is source-backed establishment validation and later calibration assessment on separate employer groups.

Independent live review passed: `output/reports/classification/exp013_live_reviewed.json` independently checks raw receipts, all100matching packets/labels/weights, per-row scores, totals and cost accounting. It verifies11rounded-vector projections and88unchanged valid vectors; each projection preserves its rounding interval and sum-one worker mass. Review hash54a71221841539ecfa362384a298d7e202027c0e10bad5effbb4164fb635df68. Exact verifier source and command retained in report. No unresolved review finding; existing outputs unchanged.

Synthetic regeneration specification: source columns `id,company,state,received_date,workers,actual_code`; rows `n1,Synthetic Alpha,OH,2020-01-15,10,31-33` and `n2,Synthetic Beta,OH,2020-01-16,30,23`. CSV writer uses the project's standard CRLF header/row serialization. Replay event for each row: HTTP200, model synthetic-offline, usage cost0, sector typedchoice31-33, key_evidence typedchoice none. All20sector probabilities zero except n1manufacturing1; n2manufacturing.75/construction.25. Fixture JSON serialized with project canonical sorted-key helper plus newline. These inputs are entirely synthetic.
