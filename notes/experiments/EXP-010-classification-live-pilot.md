# EXP-010 — Live masked classification pilot

Date 2026-10-06; exploratory; status planned. User authorized $5 cumulative project budget, recorded in AGENTS.md and notes/budget.md.

Question: do the Jev and chat backends work live, and what descriptive classification accuracy/abstention do they deliver on identical sparse K&L evidence? This is an exposed continuity diagnostic, not fresh holdout evaluation.

Design: one neutral task, no prompt/hyperparameter search or priors. Jev typesafe/jev-1.13 and chat openai/gpt-4.1-mini; 100 rows from distinct frozen employer name/ID/family groups. Pick the lowest SHA-256 EXP-010/parent-row/company rank per frozen employer group, then lowest 100 ranks. Selection uses no industry labels or previous predictions. Source CSVs retain labels privately; existing saved-test adapter masks all except company/workers. The same frozen pilot bundle goes to both backends. A separate one-row preflight repeats the first pilot employer solely to verify live transport/schema; those preflight results are excluded from scored 100. Preserve all failure/unknown mass.

Input: saved output/tables/classification/test_predictions.csv, SHA-256 14e03ef83eed400ce195d9ec76c6181bc600bf5231ac666268eefffa6b929d6f. Sampling CSVs and parent row-number manifest: data/derived/classification/exp010_sources_grouped/. Model pricing/availability snapshots: data/raw/openrouter/2026-10-06-model-pricing.json and 2026-10-06-jev-availability.json. General model catalog lacks Jev; its dedicated endpoints API returns availability and prices; undocumented decisions/models GET returned404 without charge. Initial sandbox GET failed DNS; escalated public GET succeeded.

Execution plan: prepare preflight and pilot bundles, commit code/instructions/design before paid execution; preflight each backend serially then only proceed after its valid response and cost check. Max one attempt per row, max $0.01 allowance, request <=4096 bytes, chat max_tokens1200; preflight budgets0.01 each and pilot budgets1.00 each. Total allocated2.02 of5.00. Background logs under output/reports/logs; durable receipts store exact raw responses locally.

Planned checks: exact packet equality across backends, no reference fields sent; live typed response validation; usage/cost and served model; zero duplicate paid attempts on resume; NAICS/CES/TNT accuracy, coverage, workers, macro-F1 and share bias on identical100rows; old predictions rescored on same rows; independently recompute at least one count and cumulative costs from receipts. No FRED or forecast origins apply. Report tiny-sample uncertainty and employer-weighted selection; worker accuracy is descriptive, not deployment-representative. Save metrics and hashes; do not select a model or change a prompt from this pilot alone.

What happened: pending.

Initial sampling attempt used names only (782 groups), then corrected before any paid calls to reuse the full frozen name/ID/family union (715 groups). The first exp010_sources/ attempt remains untracked and was never executed. Selected row numbers and both source hashes are frozen in the corrected sampling.json.

## Live protocol corrections (before scoring)

Jev preflight succeeded (cost0.000039228; served typesafe/jev-1.13-20260917). Chat preflight returned400: uniqueItems is unsupported in this provider's structured-output schema. Remove that request keyword; retain local duplicate validation. Failed attempt has no usage: reserve0.01 rather than claim zero cost. Allocate one additional preflight0.01; total2.03, unallocated2.97.

Jev main100 completed, but some responses were rejected by the sum-to-one tolerance: provider probabilities are quantized to hundredths. Accept Jev's explicit hundredth-valued probabilities within the mathematical n*0.005 rounding bound, without changing any value; retain stricter1e-6 for other precision/chat. Bounds, exact choice keys and winning-choice consistency remain required. Reparse all paid Jev receipts through the corrected parser in a new offline replay run; preserve the original run and its failures. These are protocol fixes, not changes to task, labels or model selection.

Precision range explicitly reviewed: 21 values rounded to0.01 permit sums0.895–1.105 (21*0.005). It is a protocol precision allowance, not a claim of exact normalization. Added1.01 and boundary acceptance/rejection tests; full suite45passed.
