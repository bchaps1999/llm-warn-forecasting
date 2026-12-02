# Experiment index

EXP-001 and EXP-002 were **backfilled from saved artifacts on 2026-10-02**. Backfill records what the saved files show; it does not mean the runs were repeated. Open an entry before every substantive attempt, including failed and abandoned ones.

| ID | Stage / question | Result | Verification status |
|---|---|---|---|
| [EXP-001](experiments/EXP-001-llm-classification.md) | LLM NAICS classification: tuning on 100 K&L-labelled 2019 notices, test on 924, apply to full WARN file | Test accuracy 76.4% (NAICS-2), 80.5% CES sector, 88.3% T/NT; config `gemini-2.0-flash-001`, `bayesian_patterns.txt`, batch 20, temp 0.0, top-p 0.5 | Retrospective. Test metrics recomputed from saved predictions; validation inputs missing; prompt-prior source unknown |
| [EXP-002](experiments/EXP-002-forecast-exercise-2025-12.md) | Pseudo-real-time DFM + VAR forecasts, 38 specifications, origins 2008–17 and 2022–25 | K&L + T/NT: 12.0% mean RMSPE gain over baseline at h=0–6 vs 7.3% for K&L | Retrospective. Headline arithmetic reproduced from saved errors; COVID-gap bug and test errors found in EXP-003 |
| [EXP-003](experiments/EXP-003-audit.md) | Audit of build, forecasts, tests and paper | 6 high-priority issues; gain is 2008–17 only; missing K&L + total-aggregate control | Saved outputs only; forecasts not rerun |
| [EXP-004](experiments/EXP-004-layout-migration.md) | Layout migration to the warn-compliance conventions | 186 renames, 8 removals; original venvs lost, recreated from new `requirements.txt` | 15 rebuilt outputs byte-identical before/after; hygiene test passes |
| [EXP-005](experiments/EXP-005-forecast-fixes-rerun.md) | Fixed COVID gap, KL_Agg control, corrected tests; rerun | T/NT gain over K&L mostly from adding total aggregate (h=5: KL_Agg 0.946 of K&L; split adds ~2%, 2008–17 only); no WARN gain after 2022, where the bug had flattered WARN | 2008–17 reproduces EXP-002; one ratio independently recomputed; independent review pending |
| [EXP-006](experiments/EXP-006-flow-decomposition.md) | Does the sector gain come through separations or job finding? (saved VAR flow forecasts) | Planned, after EXP-005 review | — |
| [EXP-007](experiments/EXP-007-closure-event-study.md) | County event study of WARN closures: pass-through and tradable → non-tradable spillovers (warn-live + QCEW) | Moved to separate project `warn_event_study/` (proposal written 2026-10-02) | — |

| [EXP-008](experiments/EXP-008-state-coverage-inventory.md) | State-period coverage inventory using LayoffData and warn-live; defensible sample options | Abandoned 2026-11-01; superseded by EXP-023/EXP-033; uncommitted code preserved on branch `exp008-leftovers` | No inventory run |
| [EXP-009](experiments/EXP-009-classification-rebuild.md) | Replace prior-based tuning with evidence-based establishment classification; Jev/chat, masked references and grouped splits | Replaced prior tuning; 924 K&L and 88,305 warn-live rows prepared offline | 44 tests pass; independent review complete; no paid calls or new-model accuracy |

| [EXP-010](experiments/EXP-010-classification-live-pilot.md) | Live Jev/chat comparison on identical masked K&L employer sample | 100-row pilot: Jev42%/49%coverage; chat61%/84%coverage; 15 chat invalid outputs | Exploratory/exposed sparse inputs; reported$0.052 plus unknown preflight; conservative$2.03 reservations |

| [EXP-011](experiments/EXP-011-classification-evidence-followup.md) | Label/evidence-only chat protocol; recover independent matched-notice context | Complete: 100 valid responses; 71 correct; 3 unknown | Sparse exposed inputs; append-only provenance correction; $0.0181424 reported |

| [EXP-012](experiments/EXP-012-notice-match-candidates.md) | Offline new K&L/LayoffData candidate matching audit | Built: 1,237 diagnostic candidates across 23 states | Exact typed keys; 54 ambiguous groups; identity and reference units unverified |

| [EXP-013](experiments/EXP-013-probability-classification.md) | Mandatory probability outputs, proper scores and expected-worker aggregation | Implemented: Jev99/100valid,66correct; chat stopped at invalid preflight | Proper scores, no abstention, separate expected totals; exposed sparse sample |

| [EXP-014](experiments/EXP-014-probability-error-audit.md) | Offline protocol, rounding-zero and reference-provenance audit | Replayed:100valid,66correct; rounded-loss bounds and reference audit | 93tests; zero new paid calls; fresh validation pending |

| [EXP-015](experiments/EXP-015-classification-improvements.md) | Fixed sector definitions and label-independent probability sensitivity | Definitions64% vs66%; fixedmixture loss sensitivity built | 101tests; groundtruthK&L; no automatic adoption |

| [EXP-016](experiments/EXP-016-realistic-notice-validation.md) | Match original K&L labels to warn-live and test realistic notice inputs | Planned | Conservative identity matching, label-blind sample, Jev-only bounded trial |

| [EXP-017](experiments/EXP-017-broader-rich-benchmark.md) | Broader100-employer rich-input public K&L benchmark, exposure flagged | 76% NAICS /81% CES /94% TNT; NAICS exactloss infinite | Independent saved-row metrics, strata, hashes and costs passed |

| [EXP-018](experiments/EXP-018-full-rich-benchmark.md) | Frozen rich-input evaluation of all1152matched K&L labels, employer-group uncertainty | 69.4% NAICS /72.1% CES /83.9% TNT; 47NAICSzeros | Budget/code checks and independent metrics/bootstrap/provenance/cost review passed |

| [EXP-019](experiments/EXP-019-production-classification.md) | Scalable full warn-live rich-input classification, cumulative $10 cap | Complete; independently verified | 88305valid;19manualrecoveries;USD5.162accounted |
| [EXP-020](experiments/EXP-020-warn-live-signals.md) | Reassess states and build comparable aggregate/sector factors and plots | Complete; independently verified | 28/12states;30convergedfits;187tests;descriptiveplots |

| [EXP-021](experiments/EXP-021-tradable-share-decline.md) | Diagnose raw WARN composition, employment structure and coverage behind the declining factor | Completed | Verified accounting and timing comparisons;194tests; reporting/classification limits remain |

| [EXP-022](experiments/EXP-022-sector-vacancies.md) | Compare sector WARN layoffs and vacancy signals with explicit geography | Completed | User-selected national fallback;20comparisons independently recomputed; explicit geography mismatch |

| [EXP-023](experiments/EXP-023-historical-state-options.md) | Reassess historical state support versus starting year | Source screen completed |12states2006;15states2008;18states2009;22states2010; ragged inclusion needs coverage audit |

| [EXP-024](experiments/EXP-024-four-industry-groups.md) | Four fixed industry groups vs national JOLTS vacancies | Completed | Exact4groups;2351cells conserved;197tests; national geography explicit |

| [EXP-025](experiments/EXP-025-rebuilt-forecast-comparison.md) | Rebuilt panels and per-origin factors vs macro and archived K&L | Completed with limitation |918fits/1131comparisons verified; early VAR instability blocks historical claims; K&L forecast-window/flow/vintage differences documented |

| [EXP-026](experiments/EXP-026-historical-warn-reconstruction.md) | Extend own warn-live signals to1996 with a ragged archive panel | Completed; descriptive |40archives/362months/15converged fits; independent raw-rate checks; sparse early coverage |

| [EXP-027](experiments/EXP-027-historical-forecast-rerun.md) | Origin-rebuilt historical WARN and rolling-window forecast comparisons | Completed; exploratory |810converged fits/897verified comparisons; stable VARs; recent four-group payroll gain, limited historical/unemployment gains |

| [EXP-028](experiments/EXP-028-warn-hat-reconstruction.md) | Reconstruct a count-scale common component and test level/change predictors | Completed; exploratory |972fits/2301verified comparisons; historical unemployment gain; recent results mixed; original forecasts unchanged |

| [EXP-029](experiments/EXP-029-hat-sector-forecasts.md) | Incremental sector composition beyond WARN-hat change and level | Completed; exploratory | Recent four-group payroll gain; historical/unemployment nulls;3237comparisons verified |

| [EXP-030](experiments/EXP-030-full-forecast-figures.md) | Full baseline-relative forecast plots including hat-sector models | Completed |936baseline ratios checked; full historical/recent PNG/PDF figures |

| [EXP-031](experiments/EXP-031-historical-gain-audit.md) | Diagnose large historical baseline-relative gains | Completed; exploratory |27ratios verified; weak long-horizon baseline and recession concentration |

| [EXP-032](experiments/EXP-032-combined-warn-forecasts.md) | K&L and rebuilt WARN-hat complementarity, then sector augmentation | Completed; exploratory | Combination beats K&L but worsens own changes; sectors worse;3354comparisons checked |
| [EXP-033](experiments/EXP-033-warn-live-refresh-coverage.md) | Freeze 2026-10-29 warn-live export and map state x year coverage and closure/layoff labels | Completed: 96,456 notices (8,151 new); ~20 states carry closure/layoff labels; 6–11 fully labelled every year depending on start | Hashes passed; 4,368 state-year cells match the register exactly |
| [EXP-034](experiments/EXP-034-refresh-classification.md) | Classify new and evidence-changed notices after the 2026-10-29 refresh (DEC-028) | Completed: 10,544/10,544 valid; USD0.564; combined 96,456 predictions | Receipt costs, packet hashes and retained-row identity checked |
| [EXP-035](experiments/EXP-035-hat-component-series.md) | Headline, T/NT and closure/layoff series as separate WARN-hat components (descriptive) | Completed: 15-state headline/T-NT and 6-state closure hats 2006–2026; tradable at lows, mass layoffs near closures since 2022 | Accounting exact; all fits converged; panels and hats independently recomputed |
| [EXP-036](experiments/EXP-036-component-hat-forecasts.md) | Do origin-fitted tradable and closure WARN-hats beat the own aggregate hat and placebo splits? | Completed: null; tradable unemployment gains (2–3%, naive CW p 0.005–0.02) no better than random splits (placebo p 0.16–0.34); closure null | 999 draws on OSCAR; 8 primary rows independently recomputed (≤1e-14); provenance and alignment checked |
| [EXP-037](experiments/EXP-037-paper-revision.md) | Revise the paper around the tradable WARN-hat (two benchmarks, T/NT accuracy) and retire legacy code (DEC-031) | Completed: 14-page revised paper; T/NT accuracy 83.9%; aggregate hat 11–21% better than VAR at 3–6 months; tradable split no better than random splits | Reviewer verified every number and recomputed key ratios, T/NT accuracy and placebo p from saved rows; 4 wrong and 7 overstated sentences fixed |
| [EXP-038](experiments/EXP-038-state-panel-breadth-mechanism.md) | State-panel mechanism: holding total WARN workers fixed, does employer/spatial breadth predict worse state payrolls and unemployment than layoff scale? (DEC-032) | Completed (Gate 1 passed): `ln(Firms/E)` strongly predicts payroll drops in 2006–19 ($t=-4.25$) and 2022–26 ($t=-2.99$) and 2006–19 UR rises ($t=+2.00$); `ln(AvgSize)` dead zero everywhere; `1/HHI` and `Counties` corroborate ($p \le 0.021$) | Real-notice `firm_id_clean` audit (3/3), `state_panel` vs `statsmodels` (2/2), hygiene (10/10); full panel incl. zeros, SA outcomes, DK & two-way SEs |
| [EXP-039](experiments/EXP-039-national-breadth-forecasts.md) | National pseudo-real-time forecasts: firm-breadth WARN-hat vs worker-count WARN-hat, labor flows, $T-2$ lag and ALFRED vintages (DEC-032) | Completed (Gate 2 stop — falsified): `AggHat` beats and encompasses `FirmHat` (`Firm/Agg` 1.044–1.112 on UR; `Agg+Firm` vs `Firm` 0.907, boot $p<0.001$; `Firm` adds 0 to `Agg`); `Agg` works via separations (`ln_sep`) | 159 shared origins; pilot matched `exp036_full` to 8.9e-9; 40 unit/hygiene tests pass; stopped at Gate 2 per DEC-032 |
| [EXP-040](experiments/EXP-040-sector-payroll-forecasts.md) | Gate 1 sector-payroll forecasts: do origin-fitted Goods/Services (primary) and four-group (exploratory) WARN-hats improve own-sector CES payroll growth beyond aggregate WARN-hat? (DEC-033) | Completed (Gate 1 stop — primary null): `Agg+Own` vs `Agg` null on all 4 primary cells (Goods 0.9996/0.9800, Holm $p \ge 0.42$; Services 1.0071/1.0037); exploratory `Own` (`ServicesHat` alone) beats `Agg` on Services (`0.921` hist, `0.857` 2011–17 DM $p=0.030$) | 159 shared origins; 972/972 factor fits converged; exact FRED SA additivity (0.0 gap); 4 primary cells independently recomputed ($\le 4.8\text{e-}15$); 14 unit/hygiene tests pass |
| [EXP-041](experiments/EXP-041-bottomup-payroll-forecasts.md) | Bottom-up `Own`-only payroll forecasting across 2-way (Goods/Services), 4-way, and 10-way CES supersectors in level differences (`d_emp_j`), tough payroll benchmarks (BVAR, AR+ICSA) and OSCAR random-split placebos (DEC-034) | Completed (PASS): `two_way_Own` beats `direct_Agg` (`0.920`/`0.908`), Minnesota BVAR (`0.891`/`0.915`), `AR+ICSA`, and 356 complete random-split placebos in both OLS (placebo $p = 0.0056$/$0.0392$) and BVAR ($p = 0.0056$/$0.0252$, DM $p = 0.0028$/$0.0056$); holds in 2011–17 and 2022+ (`0.987–0.998`) | OSCAR jobs 9955307/9955308; cross-platform parity $\le 1.3\text{e-}8$; primary placebo ranks independently recomputed ($\le 4.5\text{e-}17$); 143/499 draws had $\ge 1$ origin fit failure (356 complete); post-audit `2022+` $n=49/46$ correction saved (`d292ebb`); 213 tests pass |
| [EXP-042](experiments/EXP-042-bottomup-robustness-and-placebos.md) | Submission-readiness confirmatory checks for bottom-up payroll forecasting: Goods/Services classification accuracy, clean 999-draw random-split placebos (2-way & 4-way), uniform $T-2$ WARN publication lag, and origin-dated ALFRED CES vintages (DEC-035) | Planned | — |
