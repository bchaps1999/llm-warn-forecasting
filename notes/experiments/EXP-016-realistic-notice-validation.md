# EXP-016 — K&L references matched to realistic warn-live notice inputs

**Status:** planned. **Purpose:** exploratory. **Date:** 2026-10-07.

## Question and plan

User requests a new validation set from original labeled WARN data in K&L replication, matched when possible to warn-live notices, with all relevant available notice information simulating classification. K&L codes remain ground truth, never matching or model features. Use immutable local snapshots; no empirical industry priors, no abstention, Jev only. Build over available historical overlap rather than convenience-year selection. Original sparse benchmark is preserved.

Inspect K&L fields and date roles and warn-live raw-versus-derived evidence before finalizing match tiers. Accept only documented, unambiguous one-to-one correspondences with multiple notice anchors; keep unmatched/ambiguous/date-conflicting rows and every candidate tier for audit. No inference of identity from employer-level IDs or reference-label agreement. Broad exact-key candidates are diagnostics, not automatically validation rows. Sample deterministically without labels; keep employer groups separate and preserve sampled and full matched bundles.

Rich input should include original employer wording, supplied geography/affected-site information, available date roles/precision, workers/scope, layoff type/temporary/amendment details, and source-supported notice activity text when provenance is clear. Suppress K&L labels and warn-live derived NAICS/SIC/industry/enterprise enrichments. Never silently treat mailing or regional locations as establishments, invented dates as actual dates, or code-derived descriptions as independent notice text. Record field availability and evidence exclusions. User authorizes relevant notice data as part of this trial; no fresh model-supplied facts.

Prefer paired rich-versus-name/workers inputs on the same deterministic sample to isolate added evidence; choose a feasible trial size within remaining budget. At start cumulative permanent reservations$3.545, unreserved$1.455; known reported$0.079121444 plus earlier unknown cost. Tentative maximum200paidattempts at$0.005=$1.000; fresh pricing/actual request sizes and allocation must be recorded before sends. No subagent paid calls or heavy forecasts.

## Planned verification

Source SHA-256 and parsed counts; exact date/worker normalization; notice-role exclusions and conflicting dates; match uniqueness on both sides; duplicate/update notices; labels cannot change matches or sampling; masked raw text/provenance and packet leakage tests; split/employer separation; deterministic label-blind sample; field coverage and accepted/excluded match reconciliation. Code and design committed before substantive build/trial, immutable outputs. Full suite/hygiene and independent match/metric recomputation. Report NAICS/CES/TNT accuracy, exact/clipped loss, Brier, worker weights/coverage, paired gains/regressions, zeros, and generalization limits from matched-state/info selection.

## Inputs and execution

K&L state snapshots: `data/raw/kl_replication/Sections2_3/data/data_input/2021m12update2/state_WARN` (per-file hashes already in source manifest). Frozen warn-live export: `data/raw/warn_live/2026-10-06-bc03ef628e50.csv.gz`, SHA-256 `bc03ef628e502b638b7bac60396dde449cc2a66c4ad8e39053f6674393241e73`. No mutable source used for analysis. Read sibling warn-compliance instructions for research-record conventions. Source/schema inspections may precede implementation; exact commands, matching specification, code commit, output hashes and costs follow here.

## Results

Pending source audit and final design.

## Finalized design checkpoint

All K&L CSVs use UTF-8 and omit employer/site names. An initial source inspection accidentally globbed a Stata file, producing a decoding failure; no encoding fallback is adopted. Match all history on exact state/notice day/positive workers with global singleton partners and corroborated effective day; retain original candidate multiplicities even for later-excluded rows. Reject inferred/imputed date bases, known month-only K&L periods, chronology conflicts, explicit aggregate scope and unresolved version/amendment rows. K&L labels join only after link adoption.

Source-code audit of warn-live shows industry/NAICS/SIC export columns are derived outputs. Original classifier source fields live in current `notice_versions.fields_json.raw_extra`; raw_fields and documented Iowa/Louisiana arrays also preserve agency text. Freeze a read-only current-version sidecar filtered to the frozen October6export keys. Accept raw_extra only when state/employer/workers/notice/effective/current_version exactly agree; retain alignment failures. Original agency activity text can enter, explicit codes and derived projections cannot. Full source_details is never sent.

Partition by employer name/key union with a fixed seed, retain the full matched rich dataset, exclude all previously exposed sparse K&L employer groups, then sample one coded-reference notice per new test group by fixed hash. Label validity defines the evaluation cohort; sector values never match, rank or balance rows. Trial100rich plus100same-ID employer/worker ablation, label-only prompt, mandatory probabilities. Smaller feasible sample permitted without weakening matching rules. No fitted calibration or automatic smoothing/adoption.

Pre-build code review found optional prior exposure exclusion, missing historical Iowa raw-array support, and uncovered aggregate-scope enums. Resolved before freeze: prior bundle now required; new regression excludes all employer-key aliases of a prior name; actual run supplies the full924-row historical sparse bundle and records its verified metadata hash/count. Iowa plain12-cell and provenance-guarded10-cell archive layouts supported; unsupported layouts reported explicitly. Aggregate workforce_region/itemized_sites and inferred-date/version>1 guards covered by synthetic tests. Seven rich-evidence/preparation/source-snapshot tests pass; 32 matching tests pass. Full suite pending.

Final review additionally caught numeric codes under industry aliases; numeric-industry masking now covers all supported aliases, with parameterized regressions. Review fixes do not alter reference labels or use sector values to select links. Full test run before code milestone follows.

Final code milestone verification:118tests pass, including hygiene and all matching/source-evidence regressions. Schema accepts historical minimal bundles and versioned rich packets; source helper hash enters classifier resume identity. No paid calls yet. Full source build and raw snapshot extraction follow the committed revision.
