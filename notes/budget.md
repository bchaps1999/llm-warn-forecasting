# Paid model-call budget

User authorization, 2026-10-06: “the budget for this project is $ 5”. This is a cumulative cap for future paid calls from this approval, not per run; previous offline EXP-009 incurred zero model charges. Only the primary agent sends requests.

## EXP-010 allocation and final execution ledger

Reserve up to $0.01 per attempted request, charged conservatively even on timeout or absent usage. Two one-notice preflights plus 100 notices per backend: 202 attempts, allocation $2.02; unallocated $2.98. One attempt per notice; no automatic retry. A failed preflight stops that backend pending diagnosis. Runs are serial. Do not spend unallocated funds in this experiment without recording another allocation first. Provider billing is not capped by an application reservation; checked request/price bounds give substantial headroom.

| Backend | Model | Allocated USD | Attempts | Reserved USD | Reported USD | State |
|---|---|---:|---:|---:|---:|---|
| Jev | typesafe/jev-1.13 | 1.01 | 101 | 1.01 | 0.003766224 | complete |
| Chat | openai/gpt-4.1-mini | 1.02 | 102 | 1.02 | 0.048243600 plus unknown first preflight | complete |

Prices retrieved 2026-10-06: Jev input $0.042/million, output $0; GPT-4.1-mini input $0.40/million, output $1.60/million. Request size <=4,096 bytes; chat output <=1,200 tokens. Jev serves decisions with 32,000 context limit. $0.01 exceeds even Jev's entire advertised input-context charge and conservatively bounds these chat inputs/outputs. Public snapshots in data/raw/openrouter; no account secrets retained. Price sources: [chat catalog](https://openrouter.ai/api/v1/models) and [dedicated Jev endpoint](https://openrouter.ai/api/v1/models/typesafe/jev-1.13/endpoints).

2026-10-06 protocol correction: allocate an additional $0.01 chat preflight after the first HTTP400 (missing usage counted as $0.01). Total allocation $2.03; unallocated $2.97. No paid Jev replay: parse its retained responses offline.

## EXP-010 final ledger

203 paid attempts; reported model costs $0.052009824. One HTTP400 preflight has no cost field: its full $0.01 allowance stays reserved; reported-cost sum does not imply that request was free. All other receipt costs were below $0.01. Permanent conservative reservations total $2.03, leaving $2.97 unreserved from the $5 project authorization. This is conservative admission accounting, not a claim that $2.03 was billed. No unallocated funds were used.

The offline Jev replay creates synthetic runner reservations but incurred no new model charge and is excluded from this ledger. Final per-run counts, receipt hashes, reported costs and unknown-cost flags: `output/reports/classification/exp010_summary_reviewed.json`. Live provider failover may produce error responses; do not infer zero billing from missing usage.

## EXP-011 allocation (before execution)

User 2026-10-06: continue. Reserve $0.505 for label/evidence-only chat follow-up: one preflight 0.005 plus 100 pilot attempts0.005each. Existing permanent reservations2.03; maximum after this experiment2.535 of5.00; unallocated2.465. Same GPT-4.1-mini rates checked in EXP-010; request <=4096bytes, output <=600tokens, conservative bound about0.0026/request. No new Jev requests or paid enrichment. Do not reuse old run budget as new funds.

## EXP-011 final ledger

101 additional paid attempts, all with reported usage: preflight $0.0001872, pilot $0.0179552, total $0.0181424. Reserve $0.505 permanently; cumulative reservations $2.535, unreserved $2.465. Cumulative known reported charges $0.070152224 across 304 paid attempts; one earlier unknown-cost preflight still retains $0.01. No paid Jev or extra evidence retrieval. Current hashes/costs: `output/reports/classification/exp011_summary_reviewed.json`; initial reports preserved with the correction in `exp011_provenance.json`.
