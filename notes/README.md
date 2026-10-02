# Research record

Entry point for the project's empirical record. [AGENTS.md](../AGENTS.md) says how to maintain it; [README.md](../README.md) describes the current layout and commands.

- [experiments.md](experiments.md): index of every substantive attempt, with detailed notes in `experiments/`.
- [decisions.md](decisions.md): empirical choices, their motivation and status.
- [data_inventory.md](data_inventory.md): sources, hashes, derived datasets and gaps.
- [validation.md](validation.md): checks that actually ran and their results.
- [code_retirement.md](code_retirement.md): removed and moved code, with restore commands.
- `templates/`: experiment and decision templates.

## Current state — 2026-10-02

- The paper's results (EXP-002) are not yet a valid basis for its claims. The EXP-003 audit found a COVID-gap bug in the VAR inputs, defective significance tests and a missing control (DEC-005); the T/NT gain appears only for 2008–17 origins.
- In progress on branch `audit-fixes`: layout migration (EXP-004), then fixes and a rerun (EXP-005).
- Classification (EXP-001) is usable but its validation inputs are missing and the paper misreports its configuration.

- EXP-008: inventory of state coverage evidence and date usability in frozen LayoffData and warn-live sources; no state sample adopted yet.
