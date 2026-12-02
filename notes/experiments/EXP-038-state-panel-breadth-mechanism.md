# EXP-038 — State-panel mechanism: layoff breadth versus layoff scale

**Status:** planned. **Purpose:** confirmatory for the primary state-panel breadth-vs-scale contrasts below; secondary measures and subgroup checks exploratory. **Date:** 2026-12-01. **Owner/reviewer:** primary agent; architect design review completed before pre-registration; independent reviewer check after completion.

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

*Pending Phase 0 SA macro data pull and Phase 1 implementation.*

## What happened

*Pending.*

## Verification and interpretation

*Pending.*
