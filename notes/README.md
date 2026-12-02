# Research record

Entry point for the project's empirical record. [AGENTS.md](../AGENTS.md) says how to maintain it; [README.md](../README.md) describes the current layout and commands.

- [experiments.md](experiments.md): index of every substantive attempt (EXP-001 through EXP-041), with detailed notes in `experiments/`.
- [decisions.md](decisions.md): empirical choices (DEC-001 through DEC-034), their motivation and status.
- [data_inventory.md](data_inventory.md): sources, hashes, derived datasets and gaps.
- [validation.md](validation.md): checks that actually ran and their results.
- [code_retirement.md](code_retirement.md): removed and moved code and pruned legacy outputs, with restore commands.
- [budget.md](budget.md): cumulative $10 paid-call budget and experiment allocations ($5.73 total spent).
- `templates/`: experiment and decision templates.

## Current state — 2026-12-02

- **Data & classification (EXP-018, 019, 033, 034):** All 96,456 notices in the frozen `2026-10-29` `warn-live` snapshot are classified into 20-sector NAICS probability vectors with TypeSafe Jev 1.13 (`$5.73` cumulative cost). On 1,152 matched K&L notices (EXP-018), hard accuracy is 69.4% (NAICS), 72.1% (CES), and 83.9% (tradable/nontradable).
- **Aggregate & direct-VAR sectoral forecasts (EXP-036, EXP-037):** Origin-rebuilt aggregate count-scale `AggHat` lowers 2009–17 unemployment RMSPE by 11–21% vs. macro-only VAR (and 4.5–8.5% vs. K&L's archived series, with vintage caveat). Adding `TradHat` or `CloseHat` directly to the aggregate VAR fails 999-draw OSCAR random-split placebos ($p = 0.16\text{–}0.61$). `paper/final-paper.tex` and `paper/presentation.tex` currently reflect EXP-037.
- **Breadth vs. scale (EXP-038, EXP-039):** Within states (EXP-038), `ln(Firms/E)` predicts payroll drops while `ln(AvgSize)` is zero; nationally (EXP-039), `AggHat` strictly dominates and encompasses `FirmHat`. Stopped at Gate 2; breadth code retired to Git history (`409e6a3`).
- **Bottom-up industry payroll forecasts (EXP-040, EXP-041 — PASS):** EXP-040 showed `Agg+Own` fails because `AggHat` injects noisy Goods shocks into Services. EXP-041 showed pure `Own`-only bottom-up aggregation (`two_way_Own` Goods/Services in thousands `d_emp_j`, and `four_group_Own`) beats `direct_Agg` by 8.0–9.2% in 2009–17, beats Minnesota BVAR, `AR+ICSA`, and `Trailing12m`, holds in 2011–17 and 2022+, and passes OSCAR employer-block random-split placebos in both OLS ($p = 0.0056 / 0.0392$) and BVAR ($p = 0.0056 / 0.0252$).
- **Next:** Fix verified bugs in `sector_placebo.py` and `sector_payroll.py`, optimize `dfm_em.py`, and run confirmatory checks (EXP-042: clean 999-draw placebos, Goods/Services classification accuracy, $T-2$ WARN lag, and ALFRED real-time CES vintages) before revising the paper.
