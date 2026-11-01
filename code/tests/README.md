# code/tests/

Automated checks. Run all of them with
`.venv/bin/python -m unittest discover -s code/tests -v`.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `build/` | folder | CES source retrieval checks | unittest discovery |
| `classify/` | folder | Offline classification and leakage checks | unittest discovery |
| `lib/` | folder | Unit tests for `code/lib/` | unittest discovery |
| `repo/` | folder | Repository layout and documentation hygiene tests | unittest discovery |
| `run/` | folder | Evaluation and paper-table logic of adopted analyses on synthetic inputs | unittest discovery |
