# EXP-034 — Classify new and evidence-changed notices in the 2026-10-29 snapshot

**Status:** planned. **Purpose:** exploratory (production data refresh; no new accuracy claim). **Date:** 2026-10-29. **Owner/reviewer:** primary agent.

## Question and plan

User request (2026-10-29): "re-run the industry classification as needed." Extend the EXP-019 notice classification to the EXP-033 snapshot without re-sending notices whose classifier evidence is unchanged. Rule (DEC-028): send every new notice and every retained notice whose evidence packet changed beyond volatile register metadata; keep the EXP-019 prediction, with its original packet hash and run fingerprint, for the rest.

Selection (offline, before any call): the EXP-019 bundle `data/derived/classification/exp019_warn_live` against a full bundle for the new export, `data/derived/classification/exp034_warn_live_full`, built with the same rich adapter and a fresh evidence sidecar. Pre-registration counts: 8,151 new, 2,393 evidence changed (mostly source `Industry`, `Layoff Type`, `Reason`, `County`, `company`, `notice_date`, `occupations`), 46,880 changed only in volatile metadata (`current_version`, `is_amended`, `is_temporary`, `timing_qc`, `source_status`, notification-reference date and basis), 39,032 unchanged. 10,544 notices to send.

Classifier: unchanged EXP-019 configuration (Jev `typesafe/jev-1.13`, pinned served version `typesafe/jev-1.13-20260917`, `labels` profile, probability contract, `--max-tokens 1600`, `--max-request-bytes 24000`, eight workers, per-call cap $0.0015). The public endpoint check of 2026-10-29 shows the same served version and prompt price ($0.000000042/token, `data/raw/openrouter/2026-10-29-jev-availability.json`). No prompt, model or parser change; no labels in requests.

Budget (notes/budget.md): close the EXP-019 campaign at its independently reviewed cumulative total $5.162167566, then register this campaign with prior $5.162167566 and local allocation $1.00 (cumulative at most $6.162167566 of $10). Dry run: 10,544 requests, mean 3,214 bytes (EXP-019 mean 3,415), so expected cost is about $0.55–0.60. 100-request canary first, then the rest on the same run.

Planned checks:
1. Subset bundle packets identical to the full bundle's packets for the same IDs (passed in a scratch preparation: 10,544 of 10,544).
2. Canary: valid probability vectors, served-model match, per-request cost consistent with EXP-019.
3. Full run: attempts, completed and failed counts; known cost plus retained unknown caps; cumulative within the ceiling. Failures stay failures with their worker mass visible downstream.
4. Combined table: 96,456 rows, one per current notice; refresh rows' packet hashes equal current packets; retained rows equal EXP-019 rows byte-for-byte.
5. Descriptive: predicted CES and T/NT shares of new notices vs EXP-019 notices (no accuracy claim, no reference labels).

Not run: re-sending metadata-only or unchanged notices; any model or prompt comparison; any benchmark rescoring.

## Exact inputs and execution

- Sources: `data/raw/warn_live/2026-10-29-7f7df8c/warn_notices.csv.gz` (SHA-256 `e64c1a18…cf22`); sidecar `data/raw/warn_live/2026-10-29-7f7df8c-notice-source-evidence.json.gz` (SHA-256 `7f5aa80c…70d9e`, built from the frozen SQL dump restored to a scratch SQLite file; 96,456 records, 0 missing keys, 0 malformed raw rows).
- Commands (planned):
  - `.venv/bin/python code/build/classify/snapshot_notice_evidence.py --database SCRATCH/warn_20261029.sqlite3 --notice-export data/raw/warn_live/2026-10-29-7f7df8c/warn_notices.csv.gz --output data/raw/warn_live/2026-10-29-7f7df8c-notice-source-evidence.json.gz` (already run, offline)
  - `.venv/bin/python code/build/classify/prepare_classification.py --source warn-live data/raw/warn_live/2026-10-29-7f7df8c/warn_notices.csv.gz - --raw-evidence data/raw/warn_live/2026-10-29-7f7df8c-notice-source-evidence.json.gz --output data/derived/classification/exp034_warn_live_full` (already run, offline)
  - `.venv/bin/python code/build/classify/select_refresh_notices.py --old-bundle data/derived/classification/exp019_warn_live --new-bundle data/derived/classification/exp034_warn_live_full --notices data/raw/warn_live/2026-10-29-7f7df8c/warn_notices.csv.gz --output data/derived/classification/exp034_selection`
  - `.venv/bin/python code/build/classify/prepare_classification.py --source warn-live data/derived/classification/exp034_selection/notices_to_classify.csv.gz - --raw-evidence data/raw/warn_live/2026-10-29-7f7df8c-notice-source-evidence.json.gz --output data/derived/classification/exp034_refresh`
  - `.venv/bin/python code/build/classify/close_production_campaign.py --identity 2d96fbd65d2162121d0d0323766a77280ce1f6158262c7707d7253c38266728f --cumulative-usd 5.162167566 --evidence output/reports/classification/exp019_independent_review.json`
  - `.venv/bin/python code/build/classify/apply_production.py --bundle data/derived/classification/exp034_refresh --output output/tables/classification/exp034_jev_refresh --model typesafe/jev-1.13 --served-model typesafe/jev-1.13-20260917 --prompt-profile labels --max-tokens 1600 --max-request-bytes 24000 --workers 8 --budget-usd 1 --project-budget-usd 10 --prior-spend-usd 5.162167566 --max-call-usd .0015 --max-requests 100 --execute` (canary), then the same with `--max-requests 10544`.
  - `.venv/bin/python code/build/classify/combine_predictions.py --base data/derived/classification/exp019_credit_recovery/predictions.csv --refresh output/tables/classification/exp034_jev_refresh/predictions.csv --selection data/derived/classification/exp034_selection --bundle data/derived/classification/exp034_warn_live_full --output data/derived/classification/exp034_combined`
- Code revision: to be recorded.

## What happened

Pending.

## Verification and interpretation

Pending.
