# code/tests/run/

Offline checks of adopted-analysis evaluation and paper-table logic on synthetic inputs.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `__init__.py` | test | Package marker | unittest |
| `test_evaluate_component_forecasts.py` | test | Placebo ranks on the real target set, accounting exclusion, Holm and EXP-036 decision rules | unittest discovery |
| `test_make_paper_figures.py` | test | Paper table building, n and agreement checks, LaTeX writer and cited-number self-check on synthetic frames | unittest discovery |
