# Research record

Entry point for the project's empirical record. [AGENTS.md](../AGENTS.md) says how to maintain it; [README.md](../README.md) describes the current layout and commands.

- [experiments.md](experiments.md): index of every substantive attempt (EXP-001 through EXP-043), with detailed notes in `experiments/`.
- [decisions.md](decisions.md): empirical choices (DEC-001 through DEC-036), their motivation and status.
- [data_inventory.md](data_inventory.md): sources, hashes, derived datasets and gaps.
- [validation.md](validation.md): checks that actually ran and their results.
- [code_retirement.md](code_retirement.md): removed and moved code and pruned legacy outputs, with restore commands.
- [budget.md](budget.md): cumulative $10 paid-call budget and experiment allocations ($5.73 total spent).
- `templates/`: experiment and decision templates.

## Current state — 2026-12-02

- **Data & classification (EXP-018, 019, 033, 034, 042 Check A):** All 96,456 notices in the frozen `2026-10-29` `warn-live` snapshot are classified into 20-sector NAICS probability vectors with TypeSafe Jev 1.13 (`$5.73` cumulative cost). On matched K&L notices, hard accuracy is 69.4% (NAICS), 72.1% (CES), 78.6% (4-group private), 83.9% (tradable/nontradable), and **87.6% notice / 89.4% worker** (Goods/Services private CES, `n = 1,141`, Brier `0.190` / `0.164`).
- **Aggregate & direct-VAR sectoral forecasts (EXP-036, EXP-037):** Origin-rebuilt aggregate count-scale `AggHat` lowers 2009–17 unemployment RMSPE by 11–21% vs. macro-only VAR (and 4.5–8.5% vs. K&L's archived series, with vintage caveat). Adding `TradHat` or `CloseHat` directly to the aggregate VAR fails 999-draw OSCAR random-split placebos ($p = 0.16\text{–}0.61$). `paper/final-paper.tex` and `paper/presentation.tex` currently reflect EXP-037.
- **Breadth vs. scale (EXP-038, EXP-039):** Within states (EXP-038), `ln(Firms/E)` predicts payroll drops while `ln(AvgSize)` is zero; nationally (EXP-039), `AggHat` strictly dominates and encompasses `FirmHat`. Stopped at Gate 2; breadth code retired to Git history (`409e6a3`).
- **Bottom-up industry payroll forecasts & confirmatory checks (EXP-040, EXP-041, EXP-042 — ALL PASS):** Forecasting Goods and Services monthly job changes (`d_emp_j`, thousands) separately with own-sector WARN-hats (`two_way_Own`) and aggregating bottom-up beats `direct_Agg` by 8.0–9.2% in 2009–17, beats Minnesota BVAR, `AR+ICSA`, and `Trailing12m`, and passes all four EXP-042 confirmatory checks (independently recomputed `<= 3.3e-16`):
  - **999-draw clean placebos (`exp042_placebo_twoway_999`, `0` failures):** 2009–17 OLS `p_ratio = 0.004 / 0.035` (`h = 3, 6`), BVAR `p_ratio = 0.002 / 0.016` (`p_dm = 0.001 / 0.001`); post-Great Recession 2011–17 BVAR **`p_ratio = 0.001`** (`h = 3`) & `0.031` (`h = 6`); 2022+ clean null (`0.51 / 0.40`). `four_group` (`998/997` comp) retains `h=3` signal (`p_ratio = 0.026`, `p_dm = 0.002` OLS) but is strictly weaker than Goods/Services.
  - **Uniform $T-2$ WARN lag (`exp042_warnlag1`):** 2009–17 `0.894` (`p = 0.048`) / `0.837` vs. `direct_Agg`, beats `two_way_Agg` (`0.913`, `p = 0.0004`).
  - **Origin-dated ALFRED real-time CES (`exp042_alfred`):** 2009–17 `0.922` (`p = 0.030`) / `0.902` (`p = 0.0024`) final (`0.925 / 0.931` 3rd-print); 2011–17 `0.867` (`p = 0.00004`) / `0.848` (`p = 0.00026`) final (`0.887 / 0.866` 3rd-print).
- **Paper & presentation (EXP-043):** `paper/final-paper.tex` / `.pdf` (22 pages) and `paper/presentation.tex` / `.pdf` (19 slides) are revised around the verified EXP-041/EXP-042 bottom-up Goods/Services payroll story, backed by `output/{figures,tables}/paper/exp043/` (`1,177` self-checked numbers in `paper_numbers.json`).
- **Next:** Author review of `paper/final-paper.pdf` and `paper/presentation.pdf` for journal submission polish.
