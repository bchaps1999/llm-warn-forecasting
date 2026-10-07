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
- On branch `audit-fixes`: layout migrated (EXP-004); fixes and full rerun done (EXP-005). The T/NT gain over K&L mostly comes from adding a second aggregate WARN measure; the split adds ~2% at short horizons in 2008–17 only; no WARN gain after 2022. Independent review pending; paper text not yet updated (figures in `output/figures/paper/` now come from `2026-10-02_full`).
- Classification (EXP-001) is usable but its validation inputs are missing and the paper misreports its configuration.

- EXP-008: inventory of state coverage evidence and date usability in frozen LayoffData and warn-live sources; no state sample adopted yet.

- EXP-009 (2026-10-06): neutral establishment classification pipeline replaces prior tuning; 44 tests and independent review pass. Real preparation and historical scoring completed offline; live pilot and downstream adoption pending.

- [budget.md](budget.md): cumulative $10 paid-call budget and experiment allocations.

- EXP-010: live Jev/chat pilot completed on100 identical sparse K&L packets; reference matching and abstention reported separately. $5budget recorded; no model selected or downstream migration.

- EXP-015: Jev definitions comparison did not improve K&L benchmark accuracy (64% vs66%); separate fixed probability-mixture sensitivity improves loss on the exposed sample. Default remains label-only, no mixing adopted.

- EXP-019: complete frozen warn-live classification with reviewed concurrent/durable infrastructure and a cumulative USD10guard.
- EXP-020: modern/long state-panel reassessment, matched CES vintage snapshots and descriptive aggregate/sector/composition signals; source completeness remains a working assumption.
