# EXP-012 — Rebuild K&L matching candidates from raw notices

Date2026-10-06; exploratory; status planned. Continues the requested classification rebuild without additional paid calls.

Question: can a new K&L2019 candidate correspondence pool be built with full LayoffData notice context, preserving uncertainty, instead of guessing absent metadata for the old924? This cannot recover those historical row IDs or validate establishment industry by itself.

Design: standalone offline candidate audit, not a classification adapter. Exact typed state + K&L notice date/LayoffData received date + integer workers; label fields never enter matching. Dates are cross-role equality until state-period equivalence is independently verified. Preserve original key multiplicities and every ambiguous edge; never resolve ambiguity using labels or effective dates. Effective dates agreeing is stronger context; disagreement or nonempty invalid dates exclude diagnostic candidates, missing dates remain unchecked.

K&L step1_summ_stats.do lines69–91 explicitly masks notice days for PA/NJ/SC, MN2015July+, and AZ2019July+; these source precision/role exclusions must be honored rather than treating artificial exact dates as match keys. Other date roles remain unaudited. Record year/date contradictions and chronology anomalies. No fuzzy parsing, date imputation, workers rounding, summed records, deduplication or company-based matching. Zero workers flagged separately. Source row IDs are hash/path/ordinal identities of snapshot rows, not notice identifiers.

Inputs: existing immutable data/raw/warn_raw.csv and sorted28K&L WARN_*_clean_NAICS.csv files under data/raw/kl_replication/Sections2_3/data/data_input/2021m12update2/state_WARN/. Snapshot hashes/parsed rows/physical lines in manifest; do not copy the package. Date bounds default2019calendar, configurable. Labels stored separately only after candidate edges are frozen. Raw source fields retained for audit but not sent to models.

Outputs: immutable data/derived/classification matching bundle withsource_rows.csv, candidates.csv, references.csv, audit.json, manifest.json. Candidate/adoption flags explicitlyunverified; do not feed into existingkladapter (it impliesreliablenoticeIDs). Summaries bystate/month reconcile source rows, completekeys, unmatched/matched rows, singleton/ambiguousgroups/edges, date agreement/conflict/missingness, precision/roleexclusions, workers and post-link label availability. No numericalmatchrate certifies identity or labelunit.

Planned checks: sourceformatdate precision (including19nov2007), finite integralworkers, state normalization; ambiguousmany-to-many groups retained beforedateguards; effective agree/conflict/missing/invalid; yearboundaries/contradictions; knownK&Ldateexclusions; source-state/file-state agreement; stable snapshotrowIDs/sourcechange/collision; label-removal/change leaves matchingstructure andeligibility unchanged; completeatomicpublication/nooverwrite. Fulltests andhygiene; independently recompute at leastonekeycount fromsavedrows before reporting.

Architecture reviewedbeforeimplementation. Scout roughcounts(1476singletonkeys,61ambiguous) are unverifiedplanning estimates beforeknownimputeddateexclusions and are not adopted results. Codecommitbeforeactualbuild; exactcommands/hashes/counts/nullresults andremainingverification recorded afterwards. No modelbudget allocation: projectreported0.070152224USD plusunknown0.01, permanentreservations2.535 of5.00 unchanged.

Implementation completed and independently reviewed before the data build. Reviewer found no blockers; optional raw-year bucket normalization was fixed, with an equivalent-spelling regression. Period contradictions retain candidate edges but exclude diagnostic selection. Source references always remain separate; no classifier adapter integration. Full suite result recorded below before commit.

Pre-build checks: `.venv/bin/python -m unittest discover -s code/tests -v` passed 68 tests (including 19 matching tests); all offline. Log `/tmp/warn-exp012-final-tests.log`. Repository hygiene passed. Independent implementation review found no blocking issue. No source build or paid calls before this code milestone.

## First source build and reference-format correction

Code commit `fde3ea6f731837430a565c69c89926f893282864`. Exact command:

```sh
.venv/bin/python code/build/classify/build_match_candidates.py --kl-dir data/raw/kl_replication/Sections2_3/data/data_input/2021m12update2/state_WARN --layoffdata data/raw/warn_raw.csv --output data/derived/classification/exp012_match_candidates > output/reports/logs/exp012_match_candidates.log 2>&1
```

Exit 0. The first audit and manifest remain frozen. Real input exposed a reference-format bug: `naics_2digit` contains named sectors, so the numeric parser marked all nonempty values invalid. Those statuses describe parser incompatibility, not invalid underlying labels. Add an explicit named-sector mapping, test it without affecting matches, commit before rerunning to a new directory. No reference scoring or notice adoption from the first build. All raw source hashes are in its manifest; 28 individual K&L CSV hashes added to the source manifest with original retrieval date unknown. No source download, FRED, model calls, forecast origins or horizons.

Reference-format correction implemented with exact K&L and canonical sector names, no fuzzy inference. `.venv/bin/python -m unittest discover -s code/tests -v` passed 71 tests, including 22 matching checks and reference-only invariance tests; log `/tmp/warn-exp012-reference-tests.log`. No paid calls. Code commit will precede corrected build.
