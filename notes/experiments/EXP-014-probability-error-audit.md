# EXP-014 — Probability protocol, quantization and reference audit

**Date:** 2026-10-07. **Status:** completed offline and independently reviewed. **Purpose:** exploratory.

User asks to continue iterating, with Jev only, no abstention, proper scores and a cumulative $5 budget. Audit retained EXP-013 responses offline before spending again. Questions: does rejecting a valid probability vector because provider choice differs discard usable information; how much do hundredth-rounding zeros constrain interpretation of log loss; and are apparent sparse-benchmark errors distinguishable from reference/matching problems?

Design: no tuning to exposed labels, calibration fitting, smoothing, company-wide relabeling, model sweep or new paid calls. Hard predictions should derive from validated operational probabilities; provider choice is retained separately. Historical outputs remain immutable; any changed parsing gets a new contract/fingerprint and a new offline receipt replay. Architecture review precedes implementation. Quantization intervals use closed clipped raw±0.005 bounds; log-loss bounds enforce the full sum-one simplex. Infinite exported-score loss does not prove the latent provider assigned structural zero. Labels enter diagnostic scoring only, never response acceptance or transformation.

Reference audit: the seven zero-label examples include sector codes that are surprising given employer names. Company activity is not establishment truth; inspect provenance and historical matching logic rather than replace labels from intuition. Flag unresolved reference units and identity. Separate arithmetic verification from a valid empirical classifier benchmark.

Inputs: frozen EXP-010 pilot bundle, EXP-013 Jev checkpoint/receipts/predictions and score report, original saved benchmark and recorded historical code. Record hashes, exact commands and commit before substantive replay/audit outputs. No FRED, forecast origins/horizons or heavy jobs. Current reported project charges $0.074386448 plus earlier unknown receipt, reservations $3.045 of$5; $1.955 unreserved. This iteration has zero additional paid allocation.

Planned checks: valid vector with conflicting provider choice gets deterministic argmax and visible mismatch; malformed or unknown choices/vectors still fail; legacy behavior unchanged; rounded logloss intervals feasible and label independent; zero/nonzero endpoints and mass constraints; raw receipts preserved; all100 input/output keyed rows/provenance reconciled; full suite/hygiene; independent number/provenance recomputation. Reference audit cannot certify establishment labels from company names alone.

## Results

Final numeric replay: all100valid vectors, no abstentions, 12,337workers; NAICS66%, CES72%, T/NT87% hard-label accuracy. Allprior99valid vectors/hard labels unchanged. Rescued169-worker row uses81 (0.30) vs provider11 (0.29); true reference31-33 receives0.06. Provider11 can tie81 under the assumed rounding box.

Seven true-class zeros /554workers still make exact NAICS log loss infinite. Brier0.47120045 (worker-weighted0.3926711064); clipped1e-15 log loss3.2603257554 (weighted2.2151975859), explicitly a sensitivity score. Conditional rounding bounds cover100rows: NAICS average lower1.1720388727 with infinite upper; weighted lower0.8772217261 with infinite upper. T/NT bounds[0.2512627967,0.2991084530], weighted[0.1993210982,0.2374147814]. The quantization assumption cannot establish calibration or resolve labels.

Provenance and machine-readable metrics: `output/reports/classification/exp014_summary.json`; corrected scores:`exp014_jev_scores_numeric.json`. Original EXP013 files and first EXP014 replay remain unchanged. No empirical dated aggregation or forecast run. Next priority is reconstructing/verifying notice-level reference matches before tuning or scaling paid classification.

Reference tracing checkpoint: EXP-001 describes matching state/received-date/workers but original matched inputs, join route and exact code revision are missing. Historical test_model.py at8148c46 merely exports labels already present in warn_ind_test.csv; it does not reconstruct upstream matching. Saved924rows have717employer IDs; repeated IDs can carry different sector references (Intel31-33/42, General Motors31-33/55). Exported actual_code/sector/industry internally agree, but this is not notice identity or establishment truth. No labels changed. The seven apparent errors cannot be settled from employer names. Treat these scores as exposed continuity diagnostics until independent references are verified.

Architecture reviewed protocol and rounded loss-bound design before implementation. New provider-choice diagnostics use full-simplex compatibility, not pairwise interval overlap. A valid distribution drives operational argmax irrespective of the separate provider choice; legacy/chat consistency checks remain. No paid requests or benchmark-based calibration.

Provider documentation checked2026-10-07: [OpenRouter Jev explanation](https://openrouter.ai/blog/insights/what-is-jev/) and [API tutorial](https://openrouter.ai/blog/tutorials/how-to-use-jev/) describe typed choices and probability outputs; examples display hundredths. They do not establish our proposed closed-interval rounding convention or calibration on WARN notices. Preserve that distinction in the diagnostics.

Pre-run validation: all 92 offline tests passed, including repository hygiene. Independent code review checked full-simplex bounds against 120 synthetic linear-programming cases; missing/invalid operational vectors are excluded from bounds and legacy choice-consistency behavior remains tested. Review blockers resolved before replay.

First replay ran at code commit 1f5103b8edfb50201bb5f8dd77cd985960145b33, using label-free receipt extraction. All100 valid /66 correct /12,337workers; previously invalid169-worker vector accepted with operational81 vs provider11. First bounds cover90rows because strict decimal hundredth detection rejects10 floating serialization artifacts (e.g.0.6900000000000001). Inspection found all10 within1e-16 of exact hundredths, not genuinely finer precision. Preserve first replay/report. Planned correction: explicit1e-12 probability-unit numerical tolerance around nearest hundredth, raw values unchanged, reject genuine finer precision; tests and code commit before separate numeric replay.

## Exact replay commands

Receipt extraction: Python JSON-load EXP013checkpoint; `{r['id']: [r['response']] for r in checkpoint['receipts']}`; assert100uniqueIDs; canonical sortedJSON to `data/derived/classification/exp014_replay_inputs/replay.json`. Provenance records original checkpoint/receipts/predictions/replay hashes, original config/fingerprint and code commit. No labels enter extraction.

```sh
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_pilot --output output/tables/classification/exp014_jev_replay --split benchmark --backend jev --model typesafe/jev-1.13 --execute --replay data/derived/classification/exp014_replay_inputs/replay.json --budget-usd 0.500 --max-call-usd 0.005 --max-requests 100 --max-request-bytes 5000 --max-tokens 1600 --max-attempts 1
.venv/bin/python code/build/classify/evaluate_classification.py --bundle data/derived/classification/exp010_pilot --predictions output/tables/classification/exp014_jev_replay/predictions.csv --output output/reports/classification/exp014_jev_scores.json
```

Replay allowance$0.500 is a synthetic admission setting, not a paid allocation or new reservation in the project ledger. Historical usage costs remain in copied receipts; do not count them again. No network/model requests occurred.

Numerical correction validated: all93offline tests pass, including inclusive tolerance boundaries, just-outside tolerance, genuine extra precision and strict[0,1]checks. This correction changes diagnostic availability only; raw and operational vectors remain unchanged.

Final replay uses code commit db4b95cbdf78fd26c44c177f0e488e92ce60aef4. Exact commands match the first replay above with output directory `output/tables/classification/exp014_jev_replay_numeric` and score destination `output/reports/classification/exp014_jev_scores_numeric.json`. Source paths/SHA-256, original run config/fingerprint and both replay hashes are recorded in exp014_summary.json. No FRED retrieval or forecast origins/horizons.

Primary preservation check: SHA-256 of all original checkpoint/receipt/prediction sources still matches extraction provenance. All100 first/final replay raw probabilities, operational probabilities, hard choices and statuses are byte-identical by keyed CSV field; numerical correction affects diagnostic availability only.

Next bounded experiment should verify a label-free set of candidate notice identities using state/date/workers and original source context, then adjudicate whether each reference code describes the affected establishment. Keep ambiguous matches and company-only codes explicit; do not select matches by agreement with model output or change labels based on employer intuition. Only verified matches can support a fresh evaluation. No new model call is necessary for that audit.

Independent result review passed at code commit db4b95c: all99priorvectors/choices unchanged, rescuedrow35 diagnostics, all100 row/group bounds and aggregate scores independently recomputed, source hashes and copied responses unchanged, no new paid-call evidence. Full verifier/reproduction command/source hashes retained in `output/reports/classification/exp014_reviewed.json`. No unresolved code/arithmetic review blockers; notice identity and reference-unit validity remain research limitations.

2026-10-07 interpretation correction after user clarification: accept K&L industry labels as ground truth for benchmark accuracy and proper scores. The earlier claim that reference quality is the main limitation was too categorical; it is not a demonstrated defect or a prerequisite for classification iteration. Keep exposed-sample limits and verify row correspondence when adding context, without independently replacing K&L labels. EXP-015 proceeds on that basis.
