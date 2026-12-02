# code/tests/lib/

Unit tests for the shared libraries in `code/lib/`.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `test_warn_reconstruction.py` | test | Backtransform/sign/affine invariance, overflow, zeros and future/COVID cutoffs | unittest |
| `test_warn_factors.py` | test | Recovery, constrained transition moments/objective/boundaries, bounded initialization, missing-month masks and likelihood/convergence guards | unittest |
| `__init__.py` | test | Package marker so unittest discovery finds this folder | unittest |
| `test_var_model.py` | test | Masked OLS VAR equals statsmodels on contiguous data; exclusion mask and masked rows | `.venv/bin/python -m unittest discover -s code/tests -v` |
| `test_forecast_tests.py` | test | DM/HLN and Clark–West against hand calculations; sign convention | `.venv/bin/python -m unittest discover -s code/tests -v` |
| `test_warn_composition.py` | test | Growth invariance, exact decomposition, genuine zeros, masks and fixed-geography guards | unittest |
| `test_vacancies.py` | test | Conserved retail transfer, missing denominators and exact group code partition | unittest |
| `test_forecast_pipeline.py` | test | Future source support poisoning, exact flows, rolling window, roots, K&L timing and calendar HAC | unittest |
| `test_warn_components.py` | test | EXP-036 universe rules, placebo permutations, past-only subpanels, component no-look-ahead and accounting | unittest discovery |
| `test_warn_history.py` | test | Count/date masks, quiet-month support and benchmark-mass arithmetic | unittest |
| `test_warn_breadth.py` | test | Real-notice false-split/false-merge fixtures for `firm_id_clean`, firm-level HHI, workplace counties and sector breadth | unittest |
| `test_state_panel.py` | test | Two-way FE OLS slopes/cluster SEs vs statsmodels and COVID-gap Driscoll–Kraay lag isolation | unittest |
| `test_breadth_forecasts.py` | test | EXP-039 no-look-ahead (T and T-2), cell-mask parity, Baseline/Agg invariance and direct flow outputs | unittest |
| `test_sector_payroll.py` | test | EXP-040 Goods/Services worker conservation, no-look-ahead poisoning, future-panel guard and Holm adjustment | unittest |
| `test_sector_placebo.py` | test | EXP-041 Stage 2B employer-block Goods/Services permutation conservation and reproducibility | unittest |
