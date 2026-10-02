# EXP-001 — LLM NAICS classification of WARN notices

**Status:** completed (retrospective backfill, 2026-10-02). **Purpose:** confirmatory for the paper's classification accuracy. **Date of runs:** 2025-11 (tuning log timestamps; test run 2025-11-16). **Owner/reviewer:** user; backfilled by primary agent.

## Question and plan

Can a low-cost LLM assign 2-digit NAICS sectors to WARN notices from company name, industry field and location well enough to build sector layoff series? Labels: K&L's hand-coded 2019 notices matched to LayoffData.com records on state, received date and workers (1,024 matched), split into 100 tuning and 924 test notices (`df.sample(n=100, random_state=42)` in `tune_model.py`).

Tuning ran sequentially on the 100 notices: prompt (10), model (7), batch size (5/10/20), temperature (0/0.5/1), top-p (0.1/0.5/0.95), carrying each stage's best forward.

## Exact inputs and execution

- Validation inputs `data/clean/warn_ind_validate.csv` and `data/clean/warn_ind_test.csv`: **missing** from the working tree; build route not documented.
- Tuning log: `code/build/enhance/results/tuning_results.csv` (26 rows). Test: `results/test_metrics.csv`, `results/test_predictions.csv` (924 rows). Paths before EXP-004.
- Full application: `apply_model.py` with the `idxmax` accuracy row of the tuning log → `data/clean/warn_clean_ind_enhanced.csv` (SHA-256 `c735bd1a…5470b56`).
- Code revision: before `ebc6608`; exact commit unknown.

## What happened

- Best tuning row: `google/gemini-2.0-flash-001`, prompt `bayesian_patterns.txt`, batch 20, temperature 0.0, top-p 0.5, 81/100 correct. Most stage differences are 1–2 notices out of 100.
- Test (n=924): 76.4% NAICS-2 accuracy.
- The paper's appendix reports a different configuration (Gemini 2.0 Flash **Lite**, `bayesian.txt`, batch 10, temperature 0.5, top-p 0.01) and lists 0.01 as a tested top-p value; the code tested 0.1/0.5/0.95.
- The prompts' prior distribution states it came from "500 WARN notices". Its source is not recorded. If drawn from the K&L 2019 labels it overlaps the test set.

## Verification and interpretation

- 2026-10-02, recomputed from `test_predictions.csv`: NAICS 76.4%, CES sector 80.5%, T/NT 88.3% (worker-weighted 89.2%), G/S 90.9%. Predicted tradable worker share 39.9% vs actual 34.9%: the classifier over-assigns tradable, mostly to Manufacturing (precision 0.78, recall 0.90).
- Validity is limited to 2019 notices in K&L's states. Accuracy in other years and states is untested.
- Open: restore or rebuild the validation inputs; document the prior source; correct the paper appendix.
