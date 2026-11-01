# EXP-008 — State coverage inventory and sample options

**Status:** abandoned (2026-11-01; superseded by EXP-023 and EXP-033). **Purpose:** exploratory diagnostic. **Date:** 2026-10-02. **Owner/reviewer:** primary agent; independent review of saved inventory.

## Question and plan

Which state-periods are supported by the current LayoffData and hand-built warn-live sources, and what evidence is missing before selecting a forecast panel? This inventory does not choose a sample by forecast performance or change EXP-005. Distinguish observed notice activity from documented archive/collection coverage, reporting-policy regimes, and historical availability. Link DEC-007. User authorized the inventory and sample recommendations on 2026-10-02.

Planned checks: immutable local source copies with SHA-256 and parsed row counts; required fields and invalid dates/states; duplicates and update identifiers; independently recompute at least one state count from saved rows; never mark a no-notice month as confirmed zero without coverage evidence. Compare candidate long fixed, short fixed, and expanding panels without forecasts. No new heavy jobs, paid calls or source-project modifications.

## Exact inputs and execution

Sources: existing LayoffData `data/raw/warn_raw.csv` and `warn_raw_2025.csv`, independently profiled; nine immutable warn-live artifacts copied to `data/raw/warn_live/2026-10-02/` from clean checkout `39a59ae5c00c324e6aa655883fa1fddbc3347922`. Exact hashes in `data/source_manifest.csv`. Profile dates separately (notice, effective, agency receipt); no substitution. No FRED retrieval, forecast origins or horizons in this diagnostic. Code commit and executed commands to be recorded after implementation.

The scout inspected obsolete v10 summaries but they are excluded from inputs. Release notes distinguish replay (85,688 notices) from released export after live scrape (85,810); candidate exceptions cannot serve as an exact released-notice denominator. Annual listing evidence remains annual; monthly coverage and policy history remain unknown unless separately reviewed.

## What happened

- Initial test run while implementation was pending: `.venv/bin/python -m unittest discover -s code/tests -v` ran 20 tests, 19 passed; the README command check failed because the newly documented inventory entry point had not yet been written. Recheck after implementation.

## Verification and interpretation

## Abandonment (2026-11-01, EXP-037)

The inventory entry point was never completed or committed and no inventory was run. State coverage was later assessed from warn-live directly (EXP-023 historical options, EXP-033 register coverage map), which superseded this plan. The uncommitted work (`code/explore/inventory_state_coverage.py`, its fixtures and README rows) is preserved on branch `exp008-leftovers` (commit `af0c579`) and removed from `audit-fixes`. The `data/raw/warn_live/2026-10-02/` source rows stay in `data/source_manifest.csv` because those files exist locally (hashes rechecked 2026-11-01).
