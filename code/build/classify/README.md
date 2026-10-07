# code/build/classify/

Prepare, classify and evaluate notice-specific establishment industry. Preparation,
evaluation, dry runs and fixture replay are offline; only explicit model execution
makes paid OpenRouter calls. No empirical industry priors or tuning search.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `prepare_classification.py` | entry point | Freeze masked packets, separate references, employer-group splits and source hashes | manual |
| `apply_model.py` | entry point | Budgeted serial Jev/chat execution, dry run, replay, receipts and compatibility export | manual |
| `evaluate_classification.py` | entry point | Score by reference pool and split, retaining failures and abstentions in denominators | manual |
| `build_match_candidates.py` | entry point | Audit new K&L/LayoffData candidate links; no verified identity or classifier integration | manual |

Inputs use explicit adapters: `saved-test` for the sparse exposed K&L predictions,
`kl` for restored matched inputs with true notice IDs, `warn-live` for notice-keyed
exports, and `cleaned` for clean legacy rows carrying `notice_id`. K&L saved employer
IDs are not notice IDs; the sparse adapter assigns source-hash/row-index record IDs.
Its absent geography/dates remain absent. Source establishment labels in warn-live
are a separate diagnostic, not a representative final validation population.

Example offline preparation and scoring (output paths must be new):

```sh
.venv/bin/python code/build/classify/prepare_classification.py --source saved-test output/tables/classification/test_predictions.csv - --output data/derived/classification/kl_sparse
.venv/bin/python code/build/classify/apply_model.py --bundle data/derived/classification/kl_sparse --output output/tables/classification/kl_dry --split benchmark
.venv/bin/python code/build/classify/evaluate_classification.py --bundle data/derived/classification/kl_sparse --predictions data/derived/classification/kl_sparse/historical_predictions.csv --output output/reports/kl_historical.json
```

The historical evaluation is a continuity check, not a new model accuracy result.
Use the same masked packet builder for every backend. A fresh benchmark on genuinely
uncoded notices requires independently established labels; richer text and calibrated
probabilities remain subsequent experiments.

Execution and dry runs select development packets by default. Use explicit
`--split benchmark` for exposed K&L, `--split calibration` or `--split test` for
frozen evaluation, and `--split all` for a deliberate production pass. Split
selection is part of the resumable run fingerprint. Dry runs save inspectable
requests; execute into a different output directory.

Live execution requires `--execute`, `--budget-usd`, and `--max-call-usd`, with
`OPENROUTER_API_KEY` in the environment or project `.env`. Every attempt permanently
reserves the conservative per-call allowance, including retries and timeouts.
This is application admission control, not a provider-enforced billing cap. Never
choose an allowance smaller than the provider's possible request cost. Jev defaults
to `typesafe/jev-1.13`; chat requires an explicit model. No live model accuracy or
live API compatibility was verified in EXP-009. EXP-010 records the subsequent
live pilot and required schema/precision fixes.

Compatibility export writes a new source-preserving table by `notice_id`/`dedupe_key`
after checking the frozen source and prediction packet hashes, and retains the run
fingerprint with `predicted_naics_code` and `predicted_naics_label`. It does not overwrite historical
`warn_clean_ind_enhanced.csv` or automatically switch the forecasting sample.

Live protocol checks in EXP-010: chat schemas omit unsupported `uniqueItems` but
local evidence duplicates are rejected. Jev hundredth-valued probability outputs
are accepted within n*0.005 rounding error (21 choices: 0.895–1.105); other
precision and chat retain 1e-6 tolerance. Raw values are never normalized or used
as calibrated weights. Paid receipts remain local; offline replay is not spending.

EXP-011 simplifies new chat outputs to sector choice and supporting evidence IDs.
No confidence or probability vector is generated; legacy optional scores remain
readable for historical replay. Jev continues to preserve its raw typed scores.

New prediction CSVs use deterministic notice-ID order. A completed resume keeps
identical checkpoint, receipt and prediction files byte-identical without updating
their modification times. EXP-011 documents the historical ordering discrepancy.

The separate matching audit never creates trusted notice IDs or classification packets. Run offline with a new destination:

```sh
.venv/bin/python code/build/classify/build_match_candidates.py --kl-dir data/raw/kl_replication/Sections2_3/data/data_input/2021m12update2/state_WARN --layoffdata data/raw/warn_raw.csv --output data/derived/classification/exp012_match_candidates
```

Default dates are 2019-01-01 through 2019-12-31; adjust `--start-date` and `--end-date`. Known unsupported K&L notice-date roles are excluded, all surviving date roles remain unaudited, and original ambiguous Cartesian edges remain visible before effective-date guards. Separate references do not influence matching. Every link and reference-unit verification flag is false. Do not feed these snapshot row IDs to the `kl` classification adapter.

K&L `naics_2digit` references accept explicit sector names and numeric NAICS codes. Named references use an exact allowlist mapped to canonical codes; unknown names remain invalid. Raw values are retained and normalization never affects candidate keys or eligibility.
