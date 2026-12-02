# code/tests/lib/

Unit tests for the shared libraries in `code/lib/`.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `__init__.py` | test | Package marker so unittest discovery finds this folder | unittest |
| `test_dfm_em.py` | test | Exact parity (<= 1e-12) and logdet stability for optimized 1-factor DFM Kalman/EM | unittest |
| `test_alfred_vintages.py` | test | Origin-dated ALFRED vintage cutoffs and future-revision no-look-ahead | unittest |
| `test_var_model.py` | test | Masked OLS VAR equals statsmodels on contiguous data; exclusion mask and masked rows | unittest |
| `test_forecast_tests.py` | test | DM/HLN and Clark–West against hand calculations; sign convention | unittest |
| `test_forecast_pipeline.py` | test | Future source support poisoning, exact flows, rolling window, roots, K&L timing and calendar HAC | unittest |
| `test_warn_factors.py` | test | Recovery, constrained transition moments/objective/boundaries, bounded initialization, missing-month masks and guards | unittest |
| `test_warn_reconstruction.py` | test | Backtransform/sign/affine invariance, overflow, zeros and future/COVID cutoffs | unittest |
| `test_warn_components.py` | test | EXP-036 universe rules, placebo permutations, past-only subpanels, component no-look-ahead and accounting | unittest |
| `test_warn_composition.py` | test | Growth invariance, exact decomposition, genuine zeros, masks and fixed-geography guards | unittest |
| `test_warn_history.py` | test | Count/date masks, quiet-month support and benchmark-mass arithmetic | unittest |
| `test_sector_payroll.py` | test | Sector worker conservation, no-look-ahead poisoning, BVAR limits, bottom-up and Holm checks | unittest |
| `test_sector_placebo.py` | test | EXP-041 employer-block Goods/Services permutation conservation and reproducibility | unittest |
| `test_paper_bottomup.py` | test | Bottom-up paper tables and self-checked number resolution in `paper_bottomup.py` | unittest |
