# EXP-007 — Local employment effects of WARN closures by sector (design stage)

**Status:** moved to a separate project (2026-10-02): proposal at `../warn_event_study/PROPOSAL.md`, implemented there, not in this repository. **Purpose:** exploratory until pre-trends and pass-through are established. **Date opened:** 2026-10-02. **Owner/reviewer:** primary agent; architect for design.

## Question and plan

Why would sector composition of WARN layoffs predict aggregate unemployment beyond their count? Candidate mechanism: tradable-sector job losses reduce local demand and pull down non-tradable employment (local multipliers; Moretti 2010, Mian & Sufi 2014), so a tradable noticed worker predicts more total job loss than a non-tradable one. A county-level event study gives thousands of events instead of ~165 national forecast dates.

Questions:
1. Pass-through: realized employment change in the notifying county × industry per noticed worker, by sector.
2. Spillover: change in *non-tradable* county employment after tradable vs non-tradable closures of similar size.

Draft design (to be settled in review):
- **Events:** warn-live closures (`layoff_type == closure`) with county FIPS, notice and effective dates, workers ≥ 50; sector from official NAICS where available, else the LLM label (report both). States limited to those with consistent coverage and closure flags (see the field-completeness check of 2026-10-02: closure flags missing in FL, TX, LA, AZ, KS, CO).
- **Outcomes:** QCEW county × NAICS-sector monthly employment; possibly QWI separations and hires.
- **Estimator:** stacked event study around effective date (and notice date) with matched control counties (same state, similar pre-period industry mix and trend); heterogeneity-robust estimator.
- **Planned checks:** flat pre-trends; anticipation between notice and effective date; placebo events; sensitivity to event size, county size and overlapping events; measurement error from LLM sector labels.

Risks: closures are not random (declining counties close plants); QCEW suppression in small county × industry cells; warn-live notice dates absent in NJ, PA, MI, mostly MN and MO (effective dates only); scope creep into a second paper.

Linked: EXP-006 (which flow carries the forecast gain), DEC-007 (framing).

## Exact inputs and execution

## What happened

## Verification and interpretation
