# EXP-004 — Layout migration to warn-compliance conventions

**Status:** completed. **Purpose:** infrastructure (no change to computations intended). **Date:** 2026-10-02. **Owner/reviewer:** implementer subagent; checked by primary agent.

## Question and plan

Move code, data and outputs into `code/{lib,build,explore,run,tests}`, `data/{raw,derived}`, `output/{figures,tables,reports}`; route all paths through `code/lib/project.py`; add headers, folder READMEs, a hygiene test and `requirements.txt`; retire `code/analysis/archive/`. Planned check: rebuild the deterministic build outputs and paper tables before and after the move and require byte-identical files.

## Exact inputs and execution

- Code: `c68dfdb` (before) → migration commit on `audit-fixes` (after).
- Commands before and after (renamed scripts run from `cwd=/tmp` to test path independence): clean, state and sector aggregation, `seasonal_adjust_series --mode all`, national aggregate, paper figures.
- Environment: the original `.venv/` and `venv/` disappeared during the run (~13:24; cause unknown, not deleted by any command the agent reports). A fresh Python 3.13.2 environment was resolved with late-2025 pins (`requirements.txt`) and `.venv/` was recreated from it.

## What happened

- 186 renames, 7 archive scripts and `run_pipeline.py` removed (see [code_retirement.md](../code_retirement.md)).
- `data/derived/clean/warn_clean.csv` and `warn_companies.csv` were overwritten by the regression rebuild and the old copies are lost: old SHA-256 `f83d4c62…` / `9e19f414…` (79,114 data rows), new `a4e86d23…` / `05db410d…` (79,116 rows). The rebuild is deterministic, so the old files were stale relative to current code and raw data. No aggregate, forecast or figure reads them; `apply_model.py` reads `warn_clean.csv`. `warn_clean_ind_enhanced.csv` (the classified file the aggregates use) is unchanged.
- Behaviour-preserving deviations: `plot_state_factor.py` still omits Wisconsin from its state map (flagged); `make_paper_figures.py` keeps its own NONTRADABLE order (asserts same members); `try_model.py` crash fixed incidentally by path changes.

## Verification and interpretation

- 15 CSV/TeX outputs byte-identical before vs after the move in the same environment.
- Against committed files: the 6 state/sector aggregates and paper CSVs identical; `warn_sa_series.csv` and `warn_national_aggregate.csv` differ by floating-point noise (max abs 3.6e-7, max rel 1.5e-9), attributed to library versions. The committed copies were restored, so `data/derived/aggregate/` holds the `c68dfdb` versions.
- Primary agent: hygiene test 10/10 OK in the recreated `.venv`; shared sector and state lists in `code/lib/` match the originals element by element and in order; diff of `run_forecasts.py` vs the original shows only imports, paths and header changes.
- Not run: FRED, BLS, LLM steps, `estimate_warn_factor.py`, `run_forecasts.py`.
