# EXP-015 — Jev sector definitions and probability sensitivity

**Status:** completed and independently reviewed. **Purpose:** exploratory. **Date:** 2026-10-07.

## Question and frozen design

Can one fixed sector-definition profile improve Jev accuracy and proper scores against K&L ground truth? Separately, can a small, fixed amount of uniform uncertainty improve probability scores without changing NAICS classifications? K&L labels are accepted as the benchmark truth; independent label adjudication is not required. These 100 notices are an exposed benchmark, so improvements would not establish untouched test performance.

Use the same frozen EXP-010 packets and the EXP-014 probability-derived baseline. Jev 1.13 only, 20 sectors, no abstention, no reference labels or source industry codes in requests. The definitions profile changes only the choice criteria: each sector name gains a concise neutral activity description. Task, evidence and keys stay unchanged; no employer examples, 2019 shares or sequential prompt search. Preserve the default label-only profile. Provider drift and repeat variability remain confounded with the prompt change.

Predeclare epsilon 0, 0.01, 0.05 and 0.10 for q[k] = (1-epsilon)*p[k] + epsilon/20. This is explicit uniform regularization, not an empirical industry prior. Preserve original raw/operational vectors. Do not select a mixing strength by the best score on these labels or adopt it as calibration. For epsilon below one, NAICS argmax stays unchanged; grouped CES/TNT argmax can change because groups have unequal sector counts. Original rounding bounds do not describe mixed probabilities.

## Planned verification

Check masking, exact keys, unchanged default/task/evidence, profile and criteria in run/resume identity, simplex/mass/argmax preservation, positive support, invalid vectors/epsilon, failed-row coverage and immutable outputs. Pair all rows by ID, packet hash and reference. Report accuracy, exact and explicitly clipped log loss, Brier, zeros, coverage and notice/worker weighting at each level. Independently recompute a headline result and provenance. Run the full suite/hygiene before committing code and executing the paid comparison.

## Inputs, provenance and execution

Code commit for all substantive runs: `894ee9540fd7b9b09428da39a0ca6d817343bb36`.

- Bundle: `data/derived/classification/exp010_pilot`; packets SHA-256 `8c61b0227e20d6a8755f3b91092ca873664a36bad5ca58e771795eb66dedeacd`.
- Baseline: `output/tables/classification/exp014_jev_replay_numeric/predictions.csv`; SHA-256 `45ab96a5d53da981b8fcf3200a4830710ca54f65a8dba2c14f57d67921f5a8b6`.
- Pre-run request inspection: 100 packets, maximum 3,561 bytes below the 10,000-byte limit, zero network calls. This inspection used the uncommitted implementation; the actual classifier run followed the code commit. Dry requests SHA-256 `f2073e71ccbb04f2820444396e7f1ce90411ea1697b557a510db0823b68ed06c`.
- Definitions summarize the [Census 2022 NAICS manual](https://www.census.gov/naics/reference_files_tools/2022_NAICS_Manual.pdf), as broad sector cues rather than a detailed historical subsector crosswalk. No current employer facts were retrieved.
- The [public Jev pricing endpoint](https://openrouter.ai/api/v1/models/typesafe/jev-1.13/endpoints) was refreshed on 2026-10-07. Bytes match the EXP-013 snapshot `data/raw/openrouter/2026-10-07-jev-availability.json`, SHA-256 `556fab0c5da201c07d4eeafd32b48250fb3fa297b69ed0f9e62a7225ca8511ba`. Prompt price $0.042/million; completion $0. Entire advertised 32,000-token context costs $0.001344, below the $0.005 reservation.

The architecture review recommended a single criteria-only comparison and separate fixed-mixture diagnostics. The offline entry point reads and hashes one frozen score-report byte snapshot and reuses existing scorers. A redundant bundle/CSV evaluation route was removed before the milestone commit.

Allocate 100 attempts at $0.005 each ($0.500), with no separate preflight or retry. Existing reservations $3.045; maximum after this run $3.545 of $5. Allocation was recorded in budget.md before calls. No FRED retrieval, forecasting origins/horizons or heavy jobs.

Exact commands (first command is pre-commit request inspection; the rest ran at the code commit above):

```sh
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_pilot --output output/tables/classification/exp015_definitions_dry --split benchmark --backend jev --model typesafe/jev-1.13 --prompt-profile definitions --max-request-bytes 10000 --max-tokens 1600

.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_pilot --output output/tables/classification/exp015_jev_definitions --split benchmark --backend jev --model typesafe/jev-1.13 --prompt-profile definitions --execute --budget-usd 0.500 --max-call-usd 0.005 --max-requests 100 --max-request-bytes 10000 --max-tokens 1600 --max-attempts 1 > output/reports/logs/exp015_jev_definitions.log 2>&1
.venv/bin/python code/explore/audit_probability_adjustments.py --scores output/reports/classification/exp014_jev_scores_numeric.json --output output/reports/classification/exp015_baseline_sensitivity.json

.venv/bin/python code/build/classify/evaluate_classification.py --bundle data/derived/classification/exp010_pilot --predictions output/tables/classification/exp015_jev_definitions/predictions.csv --output output/reports/classification/exp015_jev_scores.json
.venv/bin/python code/explore/audit_probability_adjustments.py --scores output/reports/classification/exp015_jev_scores.json --output output/reports/classification/exp015_definitions_sensitivity.json
```

## Results

Both profiles produced 100/100 valid vectors with no abstention, covering 12,337 workers. All IDs, references and packet hashes agree.

| NAICS metric | Label-only baseline | Definitions |
|---|---:|---:|
| Accuracy | 66% | 64% |
| Worker-weighted accuracy | 68.485% | 66.718% |
| Brier | 0.47120045 | 0.50542455 |
| Worker-weighted Brier | 0.3926711064 | 0.4137758989 |
| Exact log loss | Infinite | Infinite |
| Log loss clipped at 1e-15 | 3.2603257554 | 3.6615448005 |
| Worker-weighted clipped loss | 2.2151975859 | 2.4240732530 |
| True-class zeros / workers | 7 / 554 | 8 / 611 |

Definitions corrected zero baseline errors, regressed two correct rows and changed three wrong labels to other wrong labels; 95 choices were identical. Hard CES accuracy fell from 72% to 70%; hard T/NT accuracy fell from 87% to 86%. No definitions-profile adoption.

Baseline uniform-mixture results (all retain 66% NAICS accuracy):

| Epsilon | Mean log loss | Weighted log loss | Brier | Weighted Brier |
|---|---:|---:|---:|---:|
| 0.01 | 1.3791486868 | 1.0122989438 | 0.4696137320 | 0.3917497278 |
| 0.05 | 1.2859269437 | 0.9682107386 | 0.4645546811 | 0.3893762673 |
| 0.10 | 1.2649016691 | 0.9748106789 | 0.4611284645 | 0.3893615633 |

At fixed 1% mixing, definitions mean log loss is 1.5035572958 versus baseline 1.3791486868. Baseline is better at every predeclared mixing setting. The change from infinite to finite loss mechanically gives zero-score classes positive support; the small Brier improvements are an additional observation. No mixing strength was selected and production probabilities remain unchanged.

New paid cost reported: $0.004734996 across 100 attempts, all with usage. Permanent reservation $0.500. Cumulative reported cost $0.079121444 plus the earlier unknown-cost preflight; cumulative reservations $3.545, leaving $1.455 unreserved. Offline sensitivity incurs no paid cost. Detailed hashes, transitions, scores and costs are in `output/reports/classification/exp015_summary.json`; full scores and sensitivity reports are retained separately.

## Checks, limitations and next action

Prompt-only tests and independent prompt review passed. The first full suite during implementation had one incorrect synthetic grouped-argmax fixture (already NT, still NT); the fixture was corrected. No empirical scores were affected. Final full suite: 101 tests passed, including hygiene, six sensitivity tests, profile isolation and changed-profile resume rejection. Independent final code review found no blockers. Independent saved-row review passed: all paired IDs, packet/reference hashes, accuracy transitions, Brier, exact/clipped loss, fixed-mixture scores and cumulative receipt accounting independently agree. Verifier source, reproduction command and hashes are retained in `output/reports/classification/exp015_reviewed.json`.

K&L is benchmark ground truth. The sparse, exposed sample and provider repeat/drift prevent a generalization or isolated prompt-effect claim. No probability-calibration claim, epsilon selection or downstream adoption.

For accuracy, the next useful experiment adds genuine location/site/activity evidence while masking labels and source industry codes, rather than searching more taxonomy prompts. For log loss, fixed regularization is promising but should be tested with separate employer-group evaluation before adoption.
