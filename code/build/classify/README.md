# code/build/classify/

LLM classification of WARN notices into 2-digit NAICS sectors through
OpenRouter, using `code/lib/llm_classify.py`. **Every script here makes paid API
calls** and needs `OPENROUTER_API_KEY` in `.env`; run them only with approval.
Tuning and test outputs live in `output/tables/classification/`. The
validation and test inputs (`data/derived/clean/warn_ind_validate.csv`,
`warn_ind_test.csv`) are not currently present.

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `tune_model.py` | entry point | Staged search over prompt, model, batch size, temperature, top_p; appends `tuning_results.csv` | manual |
| `test_model.py` | entry point | Best tuned configuration on the test set; writes `test_predictions.csv`, `test_metrics.csv` | manual |
| `try_model.py` | entry point | Quick trial of one configuration; writes `try_predictions.csv` | manual |
| `apply_model.py` | entry point | Classify all notices; writes `data/derived/clean/warn_clean_ind_enhanced.csv` | `code/build/run_build.py --with-llm` |
| `prompts/` | fixture | Prompt templates (`*.txt`); paths in `tuning_results.csv` are relative to this folder's parent | the scripts above |
