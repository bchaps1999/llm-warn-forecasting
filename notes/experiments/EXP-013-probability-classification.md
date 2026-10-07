# EXP-013 — Mandatory sector probabilities and proper scoring

**Status:** planned. **Purpose:** exploratory. **Date:** 2026-10-07. **Owner:** primary agent; independent design and implementation review planned.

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
