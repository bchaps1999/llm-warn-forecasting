Offline tests for masked packets, grouped reference splits, typed decisions, admission controls, resume, exports and scoring.

| File | Kind | Purpose | Called by |
| --- | --- | --- | --- |
| `__init__.py` | library | Enable unittest discovery | unittest |
| `test_classification_pipeline.py` | test | Synthetic adapter, leakage, Jev/chat parsing, replay, cost, resume, export and denominator checks | unittest |
| `test_classification_journal.py` | test | 100-row concurrent replay, durable dual-cap admission, usage/crash recovery, halt guards and exact reuse | unittest |
| `test_classification_recovery.py` | test | Mocked provider balance checks, temporary credit-halt funding/identity/schema/lock guards and unchanged jobs/accounting | unittest |
| `classification_replay.json` | fixture | Two Jev events: classified and abstained, optional usage/model fields | CLI integration test |
| `test_notice_matching.py` | test | Date, multiplicity, leakage, provenance and immutable candidate-bundle checks | unittest |
| `test_classification_scores.py` | test | Analytical log loss, rounding bounds, Brier, weighting and probability coverage checks | unittest |
| `test_classification_diagnostics.py` | test | Whole-group multiplicity, infinity/undefined bootstrap replicates, strata, exposure provenance and optional CLI checks | unittest |
| `test_probability_contract.py` | test | Forced contracts, rounded Jev projection and monthly mass conservation | unittest |
| `test_probability_sensitivity.py` | test | Probability-mixture algebra, coverage and unchanged NAICS argmax | unittest |
| `test_notice_evidence.py` | test | Rich production/benchmark packet identity, unlabelled export, provenance, exposure sampling and immutable preparation | unittest |
| `test_classification_retry.py` | test | Offline credit recovery identity, model, accounting, immutable-parent and merge guards | unittest |

Run `.venv/bin/python -m unittest discover -s code/tests/classify -v`.

Tests make no network or paid calls. They cannot establish current provider availability, live API compatibility, empirical label accuracy or calibration. Admission reservations count the full positive per-attempt allowance, even without reported usage or on timeout; the allowance is not a provider billing ceiling. Overruns stop subsequent calls. Development is excluded from evaluation; the sparse K&L fixture path is exposed and has no reliable notice join.

The runner defaults to development packets; exposed K&L requires `--split benchmark`. Repeated `--split` selects multiple pools; production must explicitly choose `--split all`. Selection and dry/execute/replay mode enter the fingerprint. Interrupted reservations consume an attempt; eligible failures resume with the next durable attempt number. Exports require the frozen bundle/source hash and packet hashes and retain the run fingerprint. Per-class precision/recall, probability scoring, state/year diagnostics and cluster uncertainty are deferred.
