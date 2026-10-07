# code/tests/build/

Offline checks of data-build source retrieval and transformations.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `__init__.py` | test | Package marker | unittest |
| `test_get_ces_data.py` | test | BLS keyless batching, FRED mirror metadata, M13 exclusion, immutable sources and failed pulls | unittest |
| `test_build_warn_signals.py` | test | Synthetic balanced/ragged complete-source pipeline, posterior errors, accounting and plotted factors | unittest |
| `test_warn_signals.py` | test | Worker probability conservation, balanced/ragged entry/year masks, source-only admission and complete CES partitions | unittest |
