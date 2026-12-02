# EXP-038 — State-panel mechanism: layoff breadth versus layoff scale

**Status:** completed (Gate 1 passed). **Purpose:** confirmatory for the primary state-panel breadth-vs-scale contrasts below; secondary measures and subgroup checks exploratory. **Date:** 2026-12-01. **Owner/reviewer:** primary agent; architect design review completed before pre-registration; independent reviewer check pending (Phase 4).

## Question and plan

User-approved plan (DEC-032, 2026-12-01): test in an in-sample state-month panel whether—holding aggregate macro shocks and total WARN workers fixed—broader employer and spatial layoff diffusion (`10 × 100` vs. `1 × 1,000`) predicts worse subsequent state private payroll growth and state unemployment changes than concentrated mega-layoffs. This is a predictive state-month mechanism check motivating the national forecasting exercise (EXP-039), not a state-level forecasting horse race and not a causal county event study (which belongs to sibling project `warn_event_study/`).

### Data and sample

- **Notices:** Frozen EXP-033 snapshot `data/raw/warn_live/2026-10-29-7f7df8c/warn_notices.csv.gz` with EXP-034 classifications `data/derived/classification/exp034_combined/predictions.csv`, `non_warn` universe (DEC-030), and the 75 register `known_source_gap` assertions (`data/derived/forecast_sources/exp036/coverage_limits.json`).
- **State macro outcomes (new dated pull):** Seasonally adjusted (SA) state CES Total Private employment and SA state LAUS unemployment rate from FRED/BLS, stored in an immutable dated folder under `data/raw/` and recorded in `data/source_manifest.csv` (also filling the missing `2025-09..2026-08` CES months for NJ, PA, GA, WV).
- **Admissible state-months:** All states and months inside each state's archive reference span and active calendar years, outside asserted `known_source_gap` years, without unmasked amendment/unresolved-scope/missing-worker cells, and excluding COVID (`2020-01..2021-12` predictors and targets). **Crucially, zero-WARN admissible state-months (`Firms = 0, Workers = 0`) are retained**, fixing the ~25% selection truncation of the preliminary diagnostic.
- **Periods:** Historical `2006-01..2019-12` (primary) and recent `2022-01..2026-09` (reported separately and tested formally via a pooled `2022+` interaction term).

### Firm identifier (`firm_id_clean`)

- **Primary:** Deterministic, contemporaneous string normalization computed solely from `employer_name` on the notice (zero 2026 external entity-resolution look-ahead). Before running any outcome regressions, audit the largest divergence cases against `normalized_name` and `employer_key` across states (checking both false splits and false merges) and lock a real-example test fixture in `code/tests/`.
- **Sensitivities:** `employer_key`, unstripped `normalized_name`, and workplace `county_fips` (`county_role == 'workplace'`).

### Specifications

Forward outcomes at horizons $h \in \{3, 6\}$ months (primary; $h \in \{1, 12\}$ secondary):
- Payroll growth: $\Delta_h \ln E_{s,t+h} = 100 \times (\ln E_{s,t+h} - \ln E_{s,t})$.
- Unemployment change: $\Delta_h u_{s,t+h} = u_{s,t+h} - u_{s,t}$.

Primary regression (all admissible state-months, SA outcomes, state FE $\alpha_s$, year-month FE $\delta_t$, lags $k \in \{0, 1\}$ of monthly outcome change $\Delta y_{s,t-k}$):
1. **Exact breadth/scale split (Spec A):**
   $$\Delta_h y_{s,t+h} = \alpha_s + \delta_t + \gamma I_{s,t} + \beta_{\text{breadth}} \big(I_{s,t} \cdot \widetilde{\ln}(\text{Firms}_{s,t}/E_{s,t})\big) + \beta_{\text{scale}} \big(I_{s,t} \cdot \widetilde{\ln}(\text{AvgSize}_{s,t})\big) + \sum_{k=0}^{1} \phi_k \Delta y_{s,t-k} + \varepsilon_{s,t+h}$$
   where $I_{s,t} = \mathbf{1}\{\text{Firms}_{s,t} > 0\}$ and $\widetilde{\ln}$ is centered on the positive-WARN sample mean.
2. **Fixed-total-rate diffusion horse race (Spec B & C):** Replace the two terms with $I_{s,t}\cdot\widetilde{\ln}(\text{Workers}_{s,t}/E_{s,t})$ plus either $I_{s,t}\cdot\widetilde{\ln}(1/\text{HHI}_{s,t})$ (Spec B) or $I_{s,t}\cdot\widetilde{\ln}(\text{Counties}_{s,t})$ (Spec C).
3. **Zero-free & secondary checks:** $\operatorname{asinh}(\text{Firms}/E)$ vs. $\operatorname{asinh}(\text{Workers}/E)$; quarterly aggregated state panel; NSA CES + `state × cal-month` FEs (`2006–2019`); `SectorBreadth` ($1/\text{HHI}$ across 18 private NAICS expected shares); $y_{s,t+h} - y_{s,t-1}$ timing check; `employer_key` and `normalized_name` sensitivities.
4. **Inference:** Driscoll–Kraay SEs (Bartlett lag $\max(h, 6)$) primary, with two-way `(state, year-month)` clustered SEs reported alongside.

### Decision rule (Gate 1, fixed now)

Primary contrasts: 2 outcomes (SA payrolls, SA unemployment) × 2 horizons ($h = 3, 6$) = 4 cells on `2006–2019`. Breadth-dominates-scale passes **Gate 1** if, in Spec A, $\beta_{\text{breadth}}$ has the expected adverse sign (negative for payrolls, positive for unemployment) with Driscoll–Kraay $p < 0.05$ (two-sided) at $h = 3$ or $h = 6$ for at least one outcome, $|\beta_{\text{breadth}}| > |\beta_{\text{scale}}|$ in standardized (1-SD) terms, and the fixed-total-rate diffusion check (Spec B `1/HHI` or Spec C `Counties`) corroborates the same sign. Also inspect whether the `2022–2026` divergence persists once zeros and SA parsimonious FEs are used. If Gate 1 fails, pause and reassess with the user before running EXP-039.

### Planned checks

1. Unit tests for `firm_id_clean` (real-notice false-split / false-merge fixture) and `state_panel.py` (exact match against `statsmodels` on synthetic two-way FE + Driscoll–Kraay / two-way clustered data).
2. Zero-WARN share and state coverage audit before regressions; verify no COVID months enter predictors or targets.
3. Repo hygiene test (`code/tests/repo/test_repo_hygiene.py`).

## Exact inputs and execution

- Source manifest: `data/derived/forecast_sources/exp036/sources.json` (SHA-256 verified against `warn_notices.csv.gz`, `predictions.csv`, `coverage_limits.json`).
- State SA macro snapshot: `data/raw/state_macro/2026-12-01/state_macro_sa.csv` (SHA-256 `14432e8e5d0b81f986086531857c872874c3ef0f647c0d2d602bfebe49439491`, 32,793 rows, 51 jurisdictions, `2000-01`..`2026-10`; pulled via `code/build/get_state_macro.py`).
- Code revision: `cf6fa95` (clean committed tree; `.venv` Python 3.13.2).
- Exact command: `.venv/bin/python code/run/run_state_panel.py --source-manifest data/derived/forecast_sources/exp036/sources.json --state-macro data/raw/state_macro/2026-12-01/state_macro_sa.csv --output output/tables/state_panel/exp038_full`
- Outputs: `output/tables/state_panel/exp038_full/{results.csv, sample_audit.json, configuration.json}` (688 regression rows).

## What happened

Admissible full-panel sample (retaining zero-WARN state-months):
- `2006–2019`: 4,834 state-months across 45 states (1,376 zero-WARN = 28.5%; 3,458 positive-WARN).
- `2022–2026`: 2,155 state-months across 46 states (558 zero-WARN = 25.9%; 1,597 positive-WARN).

Primary `2006–2019` results (`firm_id_clean`, SA outcomes, state + year-month FEs, 2 outcome lags, Driscoll–Kraay lag $\max(h,6)$ and two-way `(state, ym)` SEs):

| Outcome | $h$ | Spec | Term | Coef | 1-SD Coef | DK $t$ | DK $p$ | Two-way $t$ | $N$ (states) |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| SA Payrolls | 3 | A (split) | `ln(Firms/E)` | −0.0534 | −0.0342 | −4.04 | 0.0001 | −3.37 | 4,723 (45) |
| SA Payrolls | 3 | A (split) | `ln(AvgSize)` | −0.0023 | −0.0017 | −0.26 | 0.792 | −0.19 | 4,723 (45) |
| SA Payrolls | 6 | A (split) | `ln(Firms/E)` | −0.1110 | −0.0713 | −4.25 | <0.0001 | −3.85 | 4,611 (44) |
| SA Payrolls | 6 | A (split) | `ln(AvgSize)` | +0.0043 | +0.0033 | +0.37 | 0.713 | +0.25 | 4,611 (44) |
| SA Payrolls | 6 | B (fixed total) | `ln(1/HHI)` | −0.0482 | −0.0355 | −2.36 | 0.019 | −1.88 | 4,611 (44) |
| SA Payrolls | 6 | C (fixed total) | `ln(Counties)` | −0.1038 | −0.0858 | −4.51 | <0.0001 | −2.50 | 4,433 (44) |
| SA LAUS UR | 3 | A (split) | `ln(Firms/E)` | +0.0154 | +0.0099 | +2.00 | 0.047 | +2.25 | 4,723 (45) |
| SA LAUS UR | 3 | A (split) | `ln(AvgSize)` | −0.0016 | −0.0012 | −0.44 | 0.662 | −0.49 | 4,723 (45) |
| SA LAUS UR | 6 | A (split) | `ln(Firms/E)` | +0.0324 | +0.0208 | +1.96 | 0.052 | +2.44 | 4,611 (44) |
| SA LAUS UR | 6 | B (fixed total) | `ln(1/HHI)` | +0.0343 | +0.0253 | +2.96 | 0.0036 | +2.19 | 4,611 (44) |
| SA LAUS UR | 6 | C (fixed total) | `ln(Counties)` | +0.0377 | +0.0311 | +2.32 | 0.021 | +1.84 | 4,433 (44) |

Key findings on sensitivities and `2022–2026`:
- **2022–2026 SA Payrolls (516-FE artifact resolved):** `ln(Firms/E)` is −0.0547 at $h=3$ (DK $t=-4.61$, $p<0.0001$; two-way $t=-3.52$) and −0.0739 at $h=6$ (DK $t=-2.99$, $p=0.0043$), while `ln(AvgSize)` is null (−0.0066, $p=0.48$ at $h=3$; −0.0039, $p=0.71$ at $h=6$). The pooled `2022+` interaction terms are null ($p=0.22$–$0.61$). The earlier exploratory `AvgSize` signal in 2022–2026 was entirely an artifact of 516 `state × cal-month` FEs and zero-selection.
- **2022–2026 SA LAUS UR:** Neither `Firms/E` nor `AvgSize` predicts higher state unemployment post-2022 (`ln_firms_e_x_post` negative, $p=0.038$ at $h=6$), consistent with the post-2022 hiring-slowdown regime.
- **Quarterly panel:** Confirms payroll dominance in both periods (`2006–2019` $h=6$: `ln(Firms/E) = -0.1516`, $p<0.0001$, `AvgSize = -0.0041`, $p=0.87$; `2022–2026` $h=6$: `ln(Firms/E) = -0.1360`, $p=0.0001$, `AvgSize = -0.0268`, $p=0.30$).
- **Cross-industry breadth (`SectorBreadth`):** Null across all primary cells ($p=0.19$–$0.87$).
- **Entity-definition invariance (`2006–2019`, $h=6$, Spec A payrolls):** `firm_id_clean` −0.1110 ($t=-4.25$), `employer_key` −0.1116 ($t=-4.31$), `normalized_name` −0.1035 ($t=-4.39$); `AvgSize` null in all three ($p>0.68$).

## Verification and interpretation

- Automated checks: `test_warn_breadth.py` (3/3 real-notice false-split/false-merge and HHI/county/sector invariants), `test_state_panel.py` (2/2 exact match to `statsmodels` FE OLS + cluster SEs to 1e-9 / 1e-6 and COVID-gap DK lag isolation), `test_repo_hygiene.py` (10/10).
- **Gate 1 decision rule applied as written:** **PASS.** In `2006–2019` Spec A, `ln(Firms/E)` has the adverse sign with DK $p \le 0.047$ at $h=3$ for both payrolls ($p=0.0001$) and unemployment ($p=0.047$) and $p<0.0001$ at $h=6$ for payrolls; standardized $|\beta_{\text{breadth}}| \gg |\beta_{\text{scale}}|$ (0.071 vs. 0.003 at $h=6$ payrolls; 0.021 vs. 0.002 at $h=6$ unemployment); and both fixed-total-rate diffusion checks (`1/HHI` and workplace `Counties`) corroborate with $p \le 0.021$ at $h=6$ for both outcomes. Moreover, payroll breadth dominance holds identically in `2022–2026`.
- **Next action:** Present Gate 1 checkpoint to user and, upon approval, proceed to Phase 2 (EXP-039 national breadth forecasts).
