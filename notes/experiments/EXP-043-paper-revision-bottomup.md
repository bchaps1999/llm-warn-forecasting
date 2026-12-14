# EXP-043 — Paper and presentation revision around bottom-up Goods/Services payroll forecasting

**Status:** completed. **Purpose:** confirmatory presentation/synthesis (zero new forecasts, zero paid calls; all figures, booktabs tables, and cited numbers generated from frozen EXP-018, EXP-033, EXP-035, EXP-036, EXP-041, and EXP-042 outputs with automated `paper_numbers.json` self-check). **Date:** 2026-12-02. **Owner/reviewer:** primary agent; automated `paper_numbers.json` self-check plus full visual PDF inspection.

## Question and plan

User approval (2026-12-02, "go for it") following closure of EXP-042 (`719eca6`). Linked decision: `DEC-036`.

Revise `paper/final-paper.tex` and `paper/presentation.tex` (previously at EXP-037) around the verified bottom-up Goods/Services payroll forecasting finding (EXP-041 + EXP-042), while preserving the paper's 5-section JAE structure, crisp authorial voice, transparent reporting of the EXP-036 direct-VAR tradable null and 2022–26 neutral period, and exact K&L vintage characterization.

### Deliverables
1. Extend `code/run/make_paper_figures.py` (keeping all existing EXP-037 functions and tests intact) with bottom-up Goods/Services classification, benchmark, 999-draw placebo, $T-2$ lag, ALFRED vintage, and 4-group/10-way appendix builders writing to **new** folders `output/figures/paper/exp043/` and `output/tables/paper/exp043/`, with every cited number registered and self-checked in `paper_numbers.json`.
2. Update `paper/references.bib` (adding `banbura2010large` for the Minnesota-prior BVAR).
3. Revise `paper/final-paper.tex` and `paper/presentation.tex` pointing `\papertable` to `exp043/` and figures to `paper/exp043/` (plus `coverage/exp033/coverage_map.png`).
4. Compile both PDFs with `latexmk -pdf`, check zero LaTeX/BibTeX errors, zero undefined references, and zero material overfull boxes, and visually inspect rendered PNG pages via `pdftoppm`.

### Planned checks
1. `code/tests/run/test_make_paper_figures.py` extended for bottom-up table functions + full `code/tests` & `test_repo_hygiene.py` pass.
2. `paper_numbers.json` self-check passes with 0 discrepancies against frozen source CSVs/JSONs.
3. Every numerical claim in `paper/final-paper.tex` and `paper/presentation.tex` audited against `output/tables/paper/exp043/`.
4. Rendered PDF pages visually inspected for typography, figure legibility, table margins, and page breaks.

## Exact inputs and execution

- **Frozen inputs (all hashes recorded in `output/tables/paper/exp043/paper_numbers.json`):** `exp036_full`, `output/reports/classification/exp018_full_scores.json`, `output/reports/classification/exp042_goods_services_scores.json`, `output/tables/signals/exp035_hat_components/series.csv`, `output/reports/exp036_supplementary_comparisons.csv`, `output/tables/paper/exp037/admitted_states.csv`, `exp041_stage1`, `exp041_stage2a_bench`, `exp042_placebo_twoway_999`, `exp042_placebo_fourgroup_999`, `exp042_warnlag1`, `exp042_alfred`, and `data/raw/fred/2026-12-01-sector-ces/sector_ces_monthly.csv`.
- **Figure & table generation command:**
  ```sh
  .venv/bin/python code/run/make_paper_figures.py \
    --forecast-run exp036_full \
    --scores output/reports/classification/exp018_full_scores.json \
    --hat-series output/tables/signals/exp035_hat_components/series.csv \
    --supplementary output/reports/exp036_supplementary_comparisons.csv \
    --admitted-states output/tables/paper/exp037/admitted_states.csv \
    --gs-scores output/reports/classification/exp042_goods_services_scores.json \
    --bu-bench exp041_stage2a_bench \
    --bu-stage1 exp041_stage1 \
    --bu-twoway-placebo exp042_placebo_twoway_999 \
    --bu-fourgroup-placebo exp042_placebo_fourgroup_999 \
    --bu-warnlag exp042_warnlag1 \
    --bu-alfred exp042_alfred \
    --sector-ces-snapshot 2026-12-01-sector-ces \
    --label exp043
  ```
- **LaTeX build:** `latexmk -pdf -interaction=nonstopmode final-paper.tex` and `presentation.tex` (pdfLaTeX + BibTeX via `biblatex` authoryear).

## What happened

- Added `code/lib/paper_bottomup.py` (with unit test `code/tests/lib/test_paper_bottomup.py`) and wired optional bottom-up CLI flags into `code/run/make_paper_figures.py` while keeping all EXP-037 functions and tests intact.
- Generated `output/figures/paper/exp043/` (7 new bottom-up/classification figures—including `bottomup_vs_macro` relative to the macro-only VAR without WARN—plus retained EXP-036/037 figures, vector PDF + 300-DPI PNG) and `output/tables/paper/exp043/` (booktabs `.tex` fragments, full CSVs, and `paper_numbers.json` with **1,249 cited numbers written and self-checked** against frozen sources).
- Added `banbura2010large` to `paper/references.bib` for the Minnesota-prior BVAR(2) dummy-observation estimator.
- Revised `paper/final-paper.tex` (23 pages; tightened high-level abstract, plain-prose model labels with zero internal variable/code names) and `paper/presentation.tex` (20 slides) around the verified bottom-up Goods/Services payroll story, retaining the EXP-036 direct-VAR tradable null and 2022–26 neutral results transparently and correcting the EXP-037 description of K&L's archived series.

## Verification and interpretation

- **Automated self-check:** `paper_numbers.json` self-check resolved all **1,249** cited values directly from frozen source CSV/JSON files with 0 discrepancies (`<= 1e-12`).
- **Tests:** Full 217-test suite passed on initial build; after adding `figure_bottomup_vs_macro` and its unit test, `test_paper_bottomup.py` (2/2), `test_make_paper_figures.py` (9/9), and `test_repo_hygiene.py` (10/10) all passed.
- **LaTeX & visual inspection:** Both `paper/final-paper.pdf` and `paper/presentation.pdf` compiled cleanly with 0 errors, 0 undefined references/citations, and 0 table overflows. All new matplotlib PNGs and rendered PDF pages (`pdftoppm`) were visually inspected.
