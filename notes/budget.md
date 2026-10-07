# Paid model-call budget

User authorization, 2026-10-06: “the budget for this project is $ 5”. This is a cumulative cap for future paid calls from this approval, not per run; previous offline EXP-009 incurred zero model charges. Only the primary agent sends requests.

## EXP-010 allocation (before execution)

Reserve up to $0.01 per attempted request, charged conservatively even on timeout or absent usage. Two one-notice preflights plus 100 notices per backend: 202 attempts, allocation $2.02; unallocated $2.98. One attempt per notice; no automatic retry. A failed preflight stops that backend pending diagnosis. Runs are serial. Do not spend unallocated funds in this experiment without recording another allocation first. Provider billing is not capped by an application reservation; checked request/price bounds give substantial headroom.

| Backend | Model | Allocated USD | Attempts | Reserved USD | Reported USD | State |
|---|---|---:|---:|---:|---:|---|
| Jev | typesafe/jev-1.13 | 1.01 | 0 | 0 | 0 | preflight pending |
| Chat | openai/gpt-4.1-mini | 1.01 | 0 | 0 | 0 | preflight pending |

Prices retrieved 2026-10-06: Jev input $0.042/million, output $0; GPT-4.1-mini input $0.40/million, output $1.60/million. Request size <=4,096 bytes; chat output <=1,200 tokens. Jev serves decisions with 32,000 context limit. $0.01 exceeds even Jev's entire advertised input-context charge and conservatively bounds these chat inputs/outputs. Public snapshots in data/raw/openrouter; no account secrets retained.

2026-10-06 protocol correction: allocate an additional $0.01 chat preflight after the first HTTP400 (missing usage counted as $0.01). Total allocation $2.03; unallocated $2.97. No paid Jev replay: parse its retained responses offline.
