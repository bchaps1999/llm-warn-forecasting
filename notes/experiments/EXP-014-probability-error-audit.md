# EXP-014 — Probability protocol, quantization and reference audit

**Date:** 2026-10-07. **Status:** planned. **Purpose:** exploratory.

User asks to continue iterating, with Jev only, no abstention, proper scores and a cumulative $5 budget. Audit retained EXP-013 responses offline before spending again. Questions: does rejecting a valid probability vector because provider choice differs discard usable information; how much do hundredth-rounding zeros constrain interpretation of log loss; and are apparent sparse-benchmark errors distinguishable from reference/matching problems?

Design: no tuning to exposed labels, calibration fitting, smoothing, company-wide relabeling, model sweep or new paid calls. Hard predictions should derive from validated operational probabilities; provider choice is retained separately. Historical outputs remain immutable; any changed parsing gets a new contract/fingerprint and a new offline receipt replay. Architecture review precedes implementation. Quantization intervals use closed clipped raw±0.005 bounds; log-loss bounds enforce the full sum-one simplex. Infinite exported-score loss does not prove the latent provider assigned structural zero. Labels enter diagnostic scoring only, never response acceptance or transformation.

Reference audit: the seven zero-label examples include sector codes that are surprising given employer names. Company activity is not establishment truth; inspect provenance and historical matching logic rather than replace labels from intuition. Flag unresolved reference units and identity. Separate arithmetic verification from a valid empirical classifier benchmark.

Inputs: frozen EXP-010 pilot bundle, EXP-013 Jev checkpoint/receipts/predictions and score report, original saved benchmark and recorded historical code. Record hashes, exact commands and commit before substantive replay/audit outputs. No FRED, forecast origins/horizons or heavy jobs. Current reported project charges $0.074386448 plus earlier unknown receipt, reservations $3.045 of$5; $1.955 unreserved. This iteration has zero additional paid allocation.

Planned checks: valid vector with conflicting provider choice gets deterministic argmax and visible mismatch; malformed or unknown choices/vectors still fail; legacy behavior unchanged; rounded logloss intervals feasible and label independent; zero/nonzero endpoints and mass constraints; raw receipts preserved; all100 input/output keyed rows/provenance reconciled; full suite/hygiene; independent number/provenance recomputation. Reference audit cannot certify establishment labels from company names alone.

## Results

Pending.

Reference tracing checkpoint: EXP-001 describes matching state/received-date/workers but original matched inputs, join route and exact code revision are missing. Historical test_model.py at8148c46 merely exports labels already present in warn_ind_test.csv; it does not reconstruct upstream matching. Saved924rows have717employer IDs; repeated IDs can carry different sector references (Intel31-33/42, General Motors31-33/55). Exported actual_code/sector/industry internally agree, but this is not notice identity or establishment truth. No labels changed. The seven apparent errors cannot be settled from employer names. Treat these scores as exposed continuity diagnostics until independent references are verified.

Architecture reviewed protocol and rounded loss-bound design before implementation. New provider-choice diagnostics use full-simplex compatibility, not pairwise interval overlap. A valid distribution drives operational argmax irrespective of the separate provider choice; legacy/chat consistency checks remain. No paid requests or benchmark-based calibration.

Provider documentation checked2026-10-07: [OpenRouter Jev explanation](https://openrouter.ai/blog/insights/what-is-jev/) and [API tutorial](https://openrouter.ai/blog/tutorials/how-to-use-jev/) describe typed choices and probability outputs; examples display hundredths. They do not establish our proposed closed-interval rounding convention or calibration on WARN notices. Preserve that distinction in the diagnostics.

Pre-run validation: all 92 offline tests passed, including repository hygiene. Independent code review checked full-simplex bounds against 120 synthetic linear-programming cases; missing/invalid operational vectors are excluded from bounds and legacy choice-consistency behavior remains tested. Review blockers resolved before replay.
