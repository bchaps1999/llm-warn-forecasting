# EXP-026 — Reconstruct K&L historical WARN support from warn-live

**Status:** planned. **Purpose:** exploratory. **Date:**2026-10-07. **Owner/reviewer:** primary; delegation attempted, session thread limit.

## Question and plan

Identify the strongest supported reconstruction of K&L's full WARN history, particularly July1996 onward, using the complete frozen warn-live notice export and existing replication inputs. Reassess a ragged state panel rather than requiring annual support to2025. Separate authentic K&L monthly/archived factor replication, independent warn-live count reconstruction, and any explicitly labelled combined-source history. No forecast tuning, paid calls, source mutations or synthetic sector allocation.

Inspect K&L's actual XLSX state universe/start/end/missing masks and original construction rules. Compare notification-reference, notice-only and effective-only date availability by state/period; do not substitute effective dates as advance notices. Preserve missing worker/amendment/scope issues separately from known activity; unknown years remain missing, not certified zeros. Match against K&L monthly positive/zero cells; assess shared-cell worker differences and historical worker-mass/state coverage, without selecting states using forecast performance. Early anomalous1987date excluded by1996target start, not silently corrected. Coverage assertions are source-report-year proxies, not exact notification gaps.

Planned outputs: state/start/date-basis availability, yearly/monthly support, conservative ragged notice-count panels with explicit masks/status, comparison metrics on shared support, recommended recovery priorities and plots, source SHA256/provenance. Compare missing support separately from notice totals; worker-share coverage is exposure proxy, not completeness certificate. Unit state-month; periods1996Jul–2005Dec,2006–2014,2015–2021Nov,2021Dec–2026Aug. Inspect census/employment denominator availability if normalized extension needs it; K&L count reconstruction does not require CES.

Checks before results: one state-month/calendar row; source keys/count/hash; dates are month-qualified and known workers nonnegative; no future-source/date projection or zero-fill outside admitted windows; excluded issues masked; K&L original37minus9=28actual columns and geography constant match; exact recomputation of at least one overlap/coverage number from raw records; result constraints and source caveats. Open code and commit before substantive run.

## Implementation and pre-run checks

Added reusable historical count/support helpers and audit entrypoint.208tests passed, including six new fixtures for missing years, pre-window activity, worker/scope masks, coarse dates, effective-date non-substitution and benchmark-mass overlap. Full log `output/reports/logs/exp026_tests.log`; hygiene included. No factor/forecast fits. Agent delegation unavailable after thread-limit errors; direct independent arithmetic review planned.

Before looking at overlap results, conditional zero rule frozen: inside first/last reference span, annual reference activity and no explicit coverage-limit year; all unknown-worker/revision/scope cells masked. Raw observed worker sums retained separately. This rule is an exploratory upper bound on potential archived monthly support, not a completeness certificate or adopted forecast panel. No classifications needed for aggregate count matching.

Planned command: `OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR=/private/tmp/warn-mpl .venv/bin/python code/explore/audit_warn_history.py --output output/tables/history/exp026_audit --figure-output output/figures/history/exp026_audit > output/reports/logs/exp026_audit.log 2>&1`. Commit before run; source/output hashes saved in summary. Raw K&L workbook is37states (README says33); nine exclusions leave actual28 matching geography constants. Original per-state notice exports have only deidentified date/count/state/2019labels, no employer names in inspected schemas; audit all28.

## First audit and count-convention diagnostic

First audit completed at cb961a0: explicit conservative quality masks give supported K&L input mass45.14%/45.47%/64.70% in1996–2005/2006–2014/2015–2021; shared worker totals101.88%/94.52%/90.94% of original. This is a support diagnostic, not notice matching or completeness estimate. Original28state exports75594records;2954NAICSlabels, all2019; zero employer fields.6354shared positive/count-record months,6339exact, onlyLA/WI15differences (2636workers absolute), strongly supporting original XLSX count dating. Exact state source counts/schemas saved.

Before a second diagnostic run: add separately labelled reported-count convention candidate (retain sum of known workers with missing-count/amendment/scope flags, never claim unknown workers zero; all-unknown active cells remain missing). Same retrospective source-span/year masks retained. Motivation is fidelity to aggregate reported-count target rather than sector-complete masks. Conservative estimates remain in same new output alongside reported-count arm; no forecast outcomes inspected or optimized. First audit frozen. Planned repeat command uses NEW exp026_count_convention tables/figures and log.
