# Labor Market Forecasting with LLM-Enhanced WARN Data

The Worker Adjustment and Retraining Notification (WARN) Act requires employers to give advance notice of mass layoffs, making WARN filings a leading indicator of labor market conditions. Building on [Krolikowski & Lunsford (2024)](https://doi.org/10.1002/jae.3032) (K&L), who showed that an aggregate WARN factor improves unemployment forecasts, this project uses large language models to classify ~80,000 WARN notices into NAICS industry sectors and asks whether the resulting *sectoral* layoff indicators add forecasting power beyond the aggregate series.

The best-performing model combines K&L's aggregate WARN series with a tradable/non-tradable sector split, improving relative RMSPE by 4.7 percentage points over the aggregate-only model at short horizons (0–6 months).

This project also led to the creation of the [WARN Notice Register](https://bchaps1999.github.io/warn-notice-register/), an open-access dataset of WARN notices scraped directly from state government websites, built after the original data source moved most of its data behind a paywall (see [Data](#data)).

**Full write-up:** [`paper/final-paper.pdf`](paper/final-paper.pdf)

![Model comparison](results/analysis/figures/paper/model_comparison_full_sample.png)

## Repository layout

```
run_pipeline.py           Pipeline driver (see "Running the pipeline")
code/
  constants.py            Shared state lists / abbreviation maps
  build/                  Data construction
    get_ces_data.py         Download CES employment data (BLS API)
    clean_data.py           Clean raw WARN notices
    enhance/                LLM industry classification (OpenRouter)
      llm_classify.py         Shared classification library
      tune_model.py           Hyperparameter/prompt search
      test_model.py           Held-out test evaluation
      apply_model.py          Classify the full dataset
      prompts/                Prompt templates used in tuning
    aggregate_state_data.py Aggregate to state-month panels
    aggregate_sector_data.py CES-weighted sector-month panels
    seasonal_adjustment.py  K&L state-space seasonal adjustment
  explore/                Exploratory figures and checks
  analysis/
    forecasting_exercise.py Pseudo-real-time forecasting exercise (main analysis)
    generate_paper_figures.py All figures/tables used in the paper
    dfm/                    K&L dynamic factor model code + modules
paper/                    LaTeX source and compiled paper
results/                  Generated outputs (figures, forecast metrics)
data/                     Input data — not distributed (see "Data")
```

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in API keys as needed
```

## Data

The `data/` directory is not distributed. To reproduce from scratch you need:

| Input | Source | How to get it |
|---|---|---|
| Raw WARN notices (`data/raw/warn_raw*.csv`) | [LayoffData.com](https://layoffdata.com/) (Arain, 2025) | Manual download; most access is now paywalled — see the open-access [WARN Notice Register](https://bchaps1999.github.io/warn-notice-register/) below |
| CES employment (`data/clean/ces_data.csv`) | BLS API | `python code/build/get_ces_data.py` (needs `BLS_API_KEY`) |
| Unemployment / claims series | FRED | Fetched live by `forecasting_exercise.py` (needs `FRED_API_KEY`) |
| K&L WARN factor data (`data/factor/`) | K&L JAE replication package | See `data/factor/README.txt` |

This analysis used WARN notice data from LayoffData.com, which has since put most of its data behind a paywall. As an open-access alternative, I maintain the [WARN Notice Register](https://bchaps1999.github.io/warn-notice-register/), a dataset of WARN notices scraped directly from state government websites. Note that `clean_data.py` was written for the LayoffData.com extract, so running the pipeline on the register data may require adjusting column names.

The LLM classification step calls OpenRouter (paid; needs `OPENROUTER_API_KEY`). Key intermediate outputs (forecast metrics, validation predictions, paper figures) are committed under `results/`, so the figure-generation and evaluation steps can be run without any API keys.

## Running the pipeline

```bash
python run_pipeline.py                # everything: fetch → clean → classify → aggregate → forecast → figures
python run_pipeline.py --skip-fetch --skip-llm --skip-forecast   # cheap steps only, reusing existing outputs
```

Steps in order (each script can also be run individually):

1. `code/build/get_ces_data.py` — download CES employment data
2. `code/build/clean_data.py` — clean raw WARN notices
3. `code/build/enhance/apply_model.py` — LLM NAICS classification
4. `code/build/aggregate_state_data.py`, `aggregate_sector_data.py` — monthly panels
5. `code/build/seasonal_adjustment.py --mode all` — seasonal adjustment
6. `code/explore/plot_*.py` — exploratory + validation figures
7. `code/analysis/forecasting_exercise.py` — pseudo-real-time forecasting (slow; parallelized, `--n_jobs`)
8. `code/analysis/generate_paper_figures.py` — paper figures and tables

The classifier validation figure additionally requires `code/build/enhance/test_model.py` (its output is committed at `results/enhance/test_predictions.csv`).

## Paper

`paper/final-paper.tex` compiles with `pdflatex` + `biber` (figures are read from `results/` via `\graphicspath`). The compiled PDF is checked in.

## References

- Krolikowski, P. M., & Lunsford, K. G. (2024). Advance layoff notices and aggregate job loss. *Journal of Applied Econometrics*, 39(3), 462–480. [doi:10.1002/jae.3032](https://doi.org/10.1002/jae.3032). The DFM/seasonal-adjustment modules in `code/analysis/dfm/modules/` are adapted from their replication package.
- WARN notice data compiled by [LayoffData.com](https://layoffdata.com/) (now largely paywalled).
- [WARN Notice Register](https://bchaps1999.github.io/warn-notice-register/) — open-access WARN notice dataset scraped from state websites, maintained by this repo's author.
