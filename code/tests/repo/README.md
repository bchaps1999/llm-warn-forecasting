# code/tests/repo/

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `__init__.py` | test | Package marker so unittest discovery finds this folder | unittest |
| `test_repo_hygiene.py` | test | Fails on layout, docstring, path-literal, long-file, naming, notes/ and README-command problems (see its docstring) | `.venv/bin/python -m unittest discover -s code/tests -v` |
