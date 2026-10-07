# EXP-015 — Jev sector definitions and probability sensitivity

**Status:** planned. **Purpose:** exploratory. **Date:** 2026-10-07.

## Question and plan

Can one fixed, neutral sector-definition request improve Jev agreement/proper scores against K&L labels compared with the EXP-014 label-only taxonomy? Separately, how do small, predetermined uniform probability mixtures affect log loss and Brier without changing hard classifications? K&L labels are the ground truth for this benchmark; no independent re-adjudication prerequisite. The historical sample is exposed, so results do not establish untouched test performance.

Same frozen100-notice EXP-010 packet bundle; all20sectors, Jev1.13 only, no abstention, no labels/source codes/2019shares in requests. Add one named optional prompt profile containing concise neutral descriptions of all20sectors only; preserve current default label-only profile. No employer examples derived from errors. Freeze design and code before paired pilot. Baseline EXP-014 responses from the same100packets; model variation and repeated-run stochasticity limit causal attribution to prompt. No sequential prompt search.

Offline sensitivity: fixed epsilon0,.01,.05,.10; p_adj=(1-epsilon)*p+epsilon/20. This explicitly imposes uniform uncertainty, never observed2019sector shares. Original raw/operational vectors remain immutable; scores/totals from sensitivity are separate. This can remove exact zeros but cannot improve NAICS argmax accuracy (for epsilon<1). Do not choose epsilon by best exposed-sample score or adopt it as calibration.

## Planned checks

Masking and exact taxonomy keys; label-only default preserved; profile included in request/run/resume identity; descriptions do not modify packets or references; simplex/mass/argmax preserved for fixed mixtures, positive mass at epsilon>0, invalid vectors/epsilon fail. Identical keyed100rows and packet hashes across paired prompts. Accuracy, notice/worker logloss/Brier/coverage, corrected/broken rows, zero-reference probabilities, per-level metrics. Independent recomputation of at least one aggregate and source hashes. Full suite/hygiene before code commit and paid runs.

## Inputs and execution

Frozen bundle `data/derived/classification/exp010_pilot`; baseline `output/tables/classification/exp014_jev_replay_numeric/predictions.csv`. Hashes and exact commands/code commit to be recorded before/after runs. No FRED or forecasting run. Current budget reservations$3.045, unreserved$1.955; design permits up to100paid attempts at$0.005/attempt=$0.500, pending fresh public price/request-bound check and recorded allocation. Subagents make no paid calls. Offline sensitivity costs zero.

## Results

Pending.

Architecture reviewed bounded design: criteria text only (task/evidence unchanged), one profile, no automatic adoption; uniform mixtures preserve NAICS argmax but grouped CES/TNT argmax may change because group sizes differ. Original rounding bounds must not be presented as bounds on mixed probabilities. Compare only identical valid paired rows when discussing probability differences. No separate paid preflight is needed because the request schema is unchanged.

Criteria summaries source: [Census2022NAICSmanual](https://www.census.gov/naics/reference_files_tools/2022_NAICS_Manual.pdf). These are concise sector-level cues, not detailed historical-vintage subsector crosswalks. Same neutral task and evidence as baseline; no current employer facts retrieved. Public [Jevpricing endpoint](https://openrouter.ai/api/v1/models/typesafe/jev-1.13/endpoints) refreshed2026-10-07, byte-identical to frozen EXP013availability snapshot. Fullcontextadvertisedcost$0.001344 below$0.005reservation. Allocation recorded in budget.md before run.

Pre-run request inspection (uncommitted implementation, not model execution): definitions dry run100packets, max3561bytes<10000cap, zero networkcalls. Request inspection before final code commit; actualmodelexecution will record committed revision. Exact command:

```sh
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/exp010_pilot --output output/tables/classification/exp015_definitions_dry --split benchmark --backend jev --model typesafe/jev-1.13 --prompt-profile definitions --max-request-bytes 10000 --max-tokens 1600
```

Input/request SHA256:
- `data/derived/classification/exp010_pilot/packets.jsonl`: `8c61b0227e20d6a8755f3b91092ca873664a36bad5ca58e771795eb66dedeacd`
- `output/tables/classification/exp014_jev_replay_numeric/predictions.csv`: `45ab96a5d53da981b8fcf3200a4830710ca54f65a8dba2c14f57d67921f5a8b6`
- `output/tables/classification/exp015_definitions_dry/requests.jsonl`: `f2073e71ccbb04f2820444396e7f1ce90411ea1697b557a510db0823b68ed06c`

Pre-commit check: prompt-only9tests pass; independent prompt review found no blockers. First full suite during implementation ran101tests with one grouped-argmax fixture failure (fixture originallyNT and remainedNT); correcting synthetic fixture before final check, no empirical results affected.

Implementation choice: keep the offline sensitivity entry point separate from production classification/evaluation. It reads immutable evaluation reports via one byte snapshot (hash+parse), reuses shared scorers, and keeps all original scores inside the report. No duplicate CSV evaluation path or production mixing option.

Final pre-run validation:101tests passed, including repository hygiene, six offline sensitivity tests, profile isolation and changed-profile resume rejection. Grouped-argmax fixture corrected; no production scoring defect. No further code changes planned before paired execution.
