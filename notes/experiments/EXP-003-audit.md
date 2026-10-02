# EXP-003 — Project audit of build, forecasts, tests and paper

**Status:** completed. **Purpose:** exploratory (audit). **Date:** 2026-10-02. **Owner/reviewer:** primary agent.

Paths below are pre-restructure (commit `c68dfdb`); see [code_retirement.md](../code_retirement.md) for the move map.

Code revision: `ebc6608` plus uncommitted working tree (forecasting_exercise.py rewritten,
figures moved to `results/analysis/figures/paper/`). Forecast outputs dated 2025-12-12.
Checks re-ran from saved outputs only; the forecasting exercise was not re-executed.

## Verified
- Headline numbers reproduce from `results/analysis/forecasts/forecast_errors.csv`:
  mean 0–6 SSUR improvement 12.0% (K&L + T/NT) vs 7.3% (K&L); 4.7 pp gap; 6.3 pp at h=5;
  DM p-values vs K&L at h=1–5 = 0.019, 0.023, 0.050, 0.070, 0.081.
- All 38 models share the same 167 origins (120 in 2008–17, 47 in 2022–25).
- Full-sample rebuilt WARN_hat vs K&L published factor (2025-11-14): level corr 0.987,
  first-difference corr 0.965 (0.844 over 2008–17), mean ratio 1.07.
- Test-set classification (n=924): NAICS-2 accuracy 76.4%, CES sector 80.5%, T/NT 88.3%,
  G/S 90.9%. Predicted tradable worker share 39.9% vs actual 34.9% (over-assigns tradable).

## High-priority issues
1. **COVID gap in VAR inputs** (`forecasting_exercise.py:388-394, 530`). COVID months are
   dropped before `calc_labor_flows`, so Jan-2022 differences and flow rates use Dec-2019 as the
   lag: d_uspriv(Jan22) = −1,111k vs a 2017–19 SD of 71k (~16 SD), find rate uses U(Dec19),
   and VAR lags of Jan/Feb 2022 are 2019 values. WARN diffs (`d_KL_WARN_hat`, sector diffs) also
   span the gap. Affects every 2022+ vintage. Fix: compute transforms on the full calendar, then
   drop rows whose value or lags (t−1, t−2) touch 2020–21.
2. **Gain comes entirely from 2008–17.** For 2022–25 origins, K&L + T/NT is no better than K&L
   (e.g. h=1: 0.977 vs 0.954; h=5: 0.936 vs 0.924). The paper doesn't say this.
3. **Split vs second-level confound.** `Agg` and `Agg_Tradable_NonTradable` alone are ≈1.00–1.04
   of baseline at every horizon; K&L + any one extra WARN series (Tradable only, Goods only,
   NonTradable only) captures most of the gain. Missing control: K&L + `d_warn_agg` (total
   CES-weighted aggregate). Without it, the "sectoral composition" interpretation isn't supported.
4. **Significance stars** (`generate_paper_figures.py`):
   - Stars on Panels B and C use SSUR p-values (`calculate_significance_*` only uses `pred_ur`).
   - p-values are two-sided but labelled "significantly better"; no sign check.
   - HAC lag uses `h=max(1,horizon)` but horizon k is a (k+1)-step forecast, so one lag too few.
     Fixing lags with one-sided p-values makes the K&L-vs-T/NT p-values smaller, not larger.
   - Models are nested; Clark–West is the standard test. Under CW, T/NT vs K&L is significant
     at h=0–9.
   - The best model was chosen ex post from 38 specifications on the same evaluation sample;
     report this and consider a reality-check/MCS or a held-out period.
5. **Paper ≠ code for the LLM configuration.** Tuning log and test metrics show
   `google/gemini-2.0-flash-001` (not Flash Lite), prompt `bayesian_patterns.txt` (not
   `bayesian.txt`), batch 20, temperature 0.0, top-p 0.5 (best row 81%); paper says Flash Lite,
   batch 10, temp 0.5, top-p 0.01, and lists top-p 0.01 as a tested grid value (code tests
   0.1/0.5/0.95). Stage differences are 1–2 notices out of 100, which is noise.
6. **Prompt priors provenance.** Priors in prompts claim "500 WARN notices" (0.2% granularity).
   If drawn from the K&L 2019 labelled data, they overlap the test set. Document the source.
   `data/clean/warn_ind_validate.csv` and `warn_ind_test.csv` are missing, so validation can't
   be rerun.

## Medium
- Paper says Δln private employment; code uses level difference of USPRIV (thousands).
- Paper's T/NT list omits Professional & Business Services and lists Retail/Transportation
  separately, but code uses the CES super-sector "Trade, Transportation, and Utilities"
  (wholesale included) as non-tradable.
- Coverage: NY ends 2020-08, IL starts 2020-01 in this panel (K&L have IL from 1989); 2000–07
  sector aggregates rest on ~5–12 states. Report n_states by month.
- Look-ahead that isn't pseudo-real-time: state active windows from full-sample first/last
  notice; CES employment weights (current vintage, last month forward-filled); FRED current
  vintage; LayoffData snapshot includes late-filed notices. Footnote covers only FRED.
- Silent failure paths: `seasonal_adjust_series` returns the input on exception, but `sa_func`
  has already log-transformed it in place, so a failure passes logs downstream; DFM/VAR failures
  return None with no logging.
- Mining & Logging numerator includes NAICS 11 (Agriculture) but CES denominator doesn't.
- `aggregate_sector_data.py` step 7 applies `get_supersector` to NAICS labels, so only labels
  that happen to match CES names (e.g. Manufacturing, Construction) survive in the state
  supersector file. The forecasts don't use it; check other callers.
- Intro says sectoral data give "no improvements for employment"; results show small gains.
- `run_pipeline.py` calls deleted `code/analysis/plot_model_comparison.py` and doesn't run the
  forecasting or paper-figure scripts.

## Housekeeping
- No README; data/ ignored with no manifest or retrieval route; no lock file; two venvs.
- LaTeX build files tracked in git and duplicated at the repo root; `final-paper.pdf` deleted in
  `paper/` but present at root. Ignore `*.aux,*.log,*.bbl,*.blg,*.fls,*.fdb_latexmk,*.synctex.gz,
  *.run.xml,*-blx.bib,*.out,*.nav,*.snm`.
- Large uncommitted change set; commit as a milestone once the issues above are triaged.
