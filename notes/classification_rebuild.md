# Establishment-industry classification rebuild

Implementation plan EXP-009, 2026-10-06 at the user's request. Incorporate in the WARN series rebuild; EXP-010 records the initial paid pilot. Both this project and warn-compliance have an OPENROUTER_API_KEY configured; use this project's key without copying or logging credentials. The user approved a cumulative $5 budget, tracked in notes/budget.md.

## Target and evidence

Classify the activity of the affected establishment at the notice date, at NAICS two-digit / CES sector level. Preserve enterprise industry as a separate annotation. A warehouse operated by a retailer must be classified from its actual activity under the applicable NAICS rules, not a blanket warehouse or retailer heuristic. Contractor and client-site notices require distinguishing the employer's activity from the client's.

Reuse the design, not ownership-specific rules, from warn-compliance:
- code/linkage/lib/dossier_schema.R: versioned notice evidence packets, evidence IDs, model-facing fields separated from internal metadata, fingerprints and explicit truncation.
- code/linkage/lib/review_backends.R: interchangeable Jev and chat JSON backends, typed choices, evidence selection and validated responses. Local default Jev model is typesafe/jev-1.13 and its endpoint is /api/alpha/decisions; verify current availability and API contract before execution.
- code/linkage/lib/pipeline_core.R and net_executor.R: cost guards, resumability, receipts and replay. Do not import sibling modules in a way that couples release versions.
- notes/validation_labelling_protocol.md: independent reference construction, archived sources, blinded double coding and freezing before scoring. Adapt the target from ownership to establishment activity.

A packet contains the original employer/site name, supported affected-site geography, notice date and its role, non-label-revealing notice text, and identified public evidence about site activity. Enterprise SIC/NAICS is explicitly marked enterprise evidence. Avoid presenting a mailing address as the affected site. Preserve conflicting evidence and permit unknown / insufficient evidence. No Infogroup information or derivatives enter external model requests.

## Reference sets and leakage

Start with warn-live naics_level=establishment, then audit naics_basis and actual source semantics. Level alone is not proof of an independent reference label: employer-derived or inferred codes may share the classifier's evidence or errors. Primary continuity benchmark is the already exposed K&L matched sample. Agency-reported establishment codes are a secondary diagnostic only; states with coded notices may provide richer information. Independently reviewed uncoded deployment notices would supply a genuinely fresh reference set. Report all pools separately.

Freeze development, calibration and final test sets before tuning. Group related employers, sites, amendments and parent families where known into one split. Stratify across states, years, sectors and notice sizes; add a later-year or held-out-state stress test. Record missing geography, excluded ambiguous records and selection probabilities. Label availability is selective; performance on coded states is not automatically performance on all notices.

The initial common schema excludes all industry fields and free text, not just reference NAICS/SIC. Mask derived sector names and any text copied from the reference code in benchmark requests. Richer source text is a later audited experiment. Separate two tasks: (1) classify missing-code notices from deployable non-label evidence; (2) preserve trusted supplied codes in production. Score task 1 without the supplied code even though task 2 uses it. Public retrieval may uncover the code; prohibit retrieving the reference-bearing source in the strict masked benchmark, or report that run as source recovery rather than independent classification.

Audit a stratified sample of source labels blind to model predictions. Double-code a subset and adjudicate disputed establishment/enterprise cases before key freeze. Keep ambiguous references outside primary accuracy denominators and report them explicitly.

## Pilot and scalable implementation

1. Inventory reference eligibility and sample sizes; freeze a source release and hash it.
2. Build reference split and masked packets; test leakage and employer overlap mechanically.
3. Compare existing classifier, a simple source-text baseline, Jev typed choices and a chat JSON backend on identical packets. Start without network enrichment to isolate model improvements.
4. Test bounded site-evidence enrichment on uncertain cases; archive and reuse evidence, record per-notice cost, and compare on a fresh set.
5. Calibrate returned probabilities on the calibration set; treat Jev probabilities as model outputs, not validated sector probabilities. Evaluate abstention thresholds and retain unknown mass. Do not silently redistribute unknown workers or automatically invert a confusion matrix.
6. Freeze configuration and run final test once; scale only after accuracy, calibration, costs and provenance pass review.

Record NAICS-2, CES and T/NT accuracy; macro-F1, per-class precision/recall; worker-weighted errors and aggregate share bias; coverage versus accuracy under abstention; Brier/log scores where distributions are available; state/year breakdowns and employer-clustered uncertainty. Preserve all responses, schema versions, prompt hashes, model identifiers, usage/cost receipts and failed calls. Cache by packet plus model/schema/config fingerprint. Production outputs keyed by dedupe_key include industry, classification unit, evidence basis, probabilities if calibrated, abstention, evidence IDs and version.

Use one dossier per notice or unambiguously identical site/activity packet. Cache reusable employer evidence without assigning one industry to all company establishments. Costs and concurrency are configurable; retries count toward caps. Unknown is a usable output, not a compulsory human queue.

## Implemented scope and next checkpoint

EXP-009 implements strict masked packets, deterministic employer-group hash splits, typed backends, offline replay, conservative request reservations, resumable receipts and core scoring. The initial splits are not stratified. Blinded source-label audits, state/year stress tests, enrichment, calibrated probabilities, per-class precision/recall and clustered uncertainty remain further work. The frozen warn-live source has 88,305 rows, including 10,534 source/establishment candidates; these are eligible diagnostics, not audited ground truth. EXP-010 completed a bounded sparse-input pilot; EXP-011 simplifies chat output and audits recovery of establishment evidence. No full classification run is authorized by this design note alone.

## Simplified model selection (user, 2026-10-06)

Remove all empirical industry priors and manufacturing defaults. Do not tune prompt variants, batching, temperature or top-p. One neutral establishment task and a bounded Jev/chat comparison on identical packets; calibration/abstention changes use a separate development/calibration set, not benchmark performance. The first implementation preserves optional model probabilities but does not claim they are calibrated or use them as layoff weights.

The saved K&L predictions contain 924 rows and 717 distinct employer IDs, with no state/date. Assign source-hash/row-index record IDs for this sparse benchmark only, grouping employers together. These are not recovered notice IDs. Restoring full matched inputs needs the original match file. Do not join by worker counts alone.

OpenRouter official contract checked 2026-10-06: https://openrouter.ai/blog/tutorials/how-to-use-jev/ (typed Decisions endpoint, optional probabilities/confidence; confidence is concentration, not accuracy). EXP-010 verified live transport, fixed provider schema/response-precision issues, and preserved all receipts. The pilot does not establish establishment-level accuracy.
