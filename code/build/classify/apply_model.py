#!/usr/bin/env python3
"""Apply tuned NAICS classification model to the full WARN dataset.

This script loads the best-performing configuration from the tuning phase,
classifies every company record in ``warn_clean.csv`` via the shared
``llm_classify`` helpers, and writes an enriched version of the dataset with
predicted NAICS 2-digit labels. Existing predictions in the output file are
reused by record key, so only new records are sent to the API.

Inputs:  data/derived/clean/warn_clean.csv (--input),
         output/tables/classification/tuning_results.csv (--tuning-results),
         code/build/classify/prompts/*.txt (--prompt-file; relative paths are
         resolved against code/build/classify/)
Outputs: data/derived/clean/warn_clean_ind_enhanced.csv (--output)
Network / cost: PAID OpenRouter API calls for every unclassified record;
  needs OPENROUTER_API_KEY in .env. Run only with approval (run_build.py
  runs it only with --with-llm).

Usage: .venv/bin/python code/build/classify/apply_model.py [--max-rows N] [--model ID] [...]
"""

from __future__ import annotations

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd

import project

# Import shared classification helpers
from llm_classify import (  # type: ignore
    classify_batch,
    get_openrouter_credits,
    NAICS_CODES,
    calculate_metrics,
    get_model_pricing_from_api,
    MODEL_PRICING,
)

# ---------------------------------------------------------------------------
# Paths & constants
# ---------------------------------------------------------------------------

SCRIPT_DIR = project.path("code", "build", "classify")  # prompt paths are relative to this
DATA_DIR = project.data_derived("clean")
DEFAULT_INPUT_PATH = DATA_DIR / "warn_clean.csv"
DEFAULT_OUTPUT_PATH = DATA_DIR / "warn_clean_ind_enhanced.csv"
DEFAULT_TUNING_RESULTS = project.output("tables", "classification", "tuning_results.csv")
DEFAULT_PROMPT_FILE = "prompts/bayesian_patterns.txt"
DEFAULT_INCLUDE_COLS = [
    "company_name_clean",
    "company",
    "industry",
    "state",
    "city",
    "county",
    "is_temporary",
    "union",
    "number_of_workers",
]
PROGRESS_UPDATE_INTERVAL = 1000  # Rows between progress updates
MAX_CONSECUTIVE_FAILURES = 3
PREDICTION_KEY_COLUMN = "_naics_prediction_key"

# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def load_best_config(tuning_results_path: Path) -> Dict[str, object]:
    """Load the best-performing configuration from tuning results."""
    if not tuning_results_path.exists():
        print(
            f"Warning: tuning results not found at {tuning_results_path}. "
            "Falling back to default configuration."
        )
        return {
            "model": "google/gemini-2.0-flash-001",
            "batch_size": 10,
            "temperature": 0.5,
            "top_p": 0.01,
            "prompt_file": DEFAULT_PROMPT_FILE,
        }

    tuning_df = pd.read_csv(tuning_results_path)
    if tuning_df.empty:
        print(
            f"Warning: tuning results at {tuning_results_path} are empty. "
            "Using default configuration."
        )
        return {
            "model": "google/gemini-2.0-flash-001",
            "batch_size": 10,
            "temperature": 0.5,
            "top_p": 0.01,
            "prompt_file": DEFAULT_PROMPT_FILE,
        }

    best_row = tuning_df.loc[tuning_df["accuracy"].idxmax()]
    prompt_file = best_row.get("prompt_file", DEFAULT_PROMPT_FILE)
    if pd.isna(prompt_file) or str(prompt_file).lower() == "nan":
        prompt_file = DEFAULT_PROMPT_FILE

    config = {
        "model": best_row.get("model", "google/gemini-2.0-flash-001"),
        "batch_size": int(best_row.get("batch_size", 10)),
        "temperature": float(best_row.get("temperature", 0.5)),
        "top_p": float(best_row.get("top_p", 0.01)),
        "prompt_file": str(prompt_file),
    }

    print("Loaded tuned configuration:")
    for key, value in config.items():
        print(f"  - {key}: {value}")

    return config

def resolve_prompt_template(prompt_file: str) -> str:
    """Return the prompt template contents from a relative or absolute path."""
    prompt_path = Path(prompt_file)
    if not prompt_path.is_absolute():
        prompt_path = SCRIPT_DIR / prompt_path

    if not prompt_path.exists():
        raise FileNotFoundError(
            f"Prompt file {prompt_file} not found (resolved to {prompt_path})."
        )

    return prompt_path.read_text(encoding="utf-8")

def ensure_naics_column(df: pd.DataFrame) -> pd.DataFrame:
    """Guarantee that the dataframe has a ``naics_2digit`` column."""
    if "naics_2digit" not in df.columns:
        df["naics_2digit"] = None
    return df

def format_naics_label(code: Optional[str]) -> str:
    if not code:
        return "Unknown"
    return NAICS_CODES.get(code, "Unknown")


def compute_prediction_key(row: pd.Series) -> str:
    """Return a stable identifier used to resume classification runs."""
    for column in ("company_name_clean", "id", "company"):
        if column in row and pd.notna(row[column]) and row[column] != "":
            return str(row[column])
    return str(row.name)


def load_existing_predictions(
    output_path: Path, input_df: Optional[pd.DataFrame] = None
) -> tuple[Dict[str, str], Dict[str, float]]:
    """Load prior predictions/confidences from the output file AND the input dataframe."""
    predictions: Dict[str, str] = {}
    confidences: Dict[str, float] = {}

    # 1. Load from existing output file
    if output_path.exists():
        print(f"Found existing enhanced file at {output_path}; loading predictions to resume...")
        existing_df = pd.read_csv(output_path)

        if "naics_prediction_key" in existing_df.columns:
            existing_df[PREDICTION_KEY_COLUMN] = existing_df["naics_prediction_key"].astype(str)
        else:
            existing_df[PREDICTION_KEY_COLUMN] = existing_df.apply(compute_prediction_key, axis=1).astype(str)

        for _, row in existing_df.iterrows():
            key = row.get(PREDICTION_KEY_COLUMN)
            if pd.isna(key) or key is None:
                continue
            key_str = str(key)

            pred_code = row.get("predicted_naics_code")
            if pd.notna(pred_code) and pred_code not in ("", None):
                predictions[key_str] = str(pred_code)

            confidence_val = row.get("naics_prediction_confidence", 0.0)
            if pd.notna(confidence_val):
                confidences[key_str] = float(confidence_val)

        print(f"  Loaded {len(predictions)} predictions from existing output file.")

    # 2. Load from input dataframe (if clean_warn_data.py already merged them)
    if input_df is not None and "predicted_naics_code" in input_df.columns:
        print("Checking input dataframe for pre-existing predictions...")
        count_from_input = 0
        
        # Ensure key column exists
        if PREDICTION_KEY_COLUMN not in input_df.columns:
             input_df[PREDICTION_KEY_COLUMN] = input_df.apply(compute_prediction_key, axis=1).astype(str)

        for _, row in input_df.iterrows():
            key = row.get(PREDICTION_KEY_COLUMN)
            if pd.isna(key) or key is None:
                continue
            key_str = str(key)
            
            # Only add if not already present (output file takes precedence? or input? 
            # Usually input is fresher if clean_data ran recently, but output has the master list.
            # Let's assume they are consistent, but add if missing.)
            if key_str not in predictions:
                pred_code = row.get("predicted_naics_code")
                if pd.notna(pred_code) and pred_code not in ("", None):
                    predictions[key_str] = str(pred_code)
                    
                    confidence_val = row.get("naics_prediction_confidence", 0.0)
                    if pd.notna(confidence_val):
                        confidences[key_str] = float(confidence_val)
                    count_from_input += 1
        
        if count_from_input > 0:
            print(f"  Loaded {count_from_input} additional predictions from input dataframe.")

    return predictions, confidences


def enrich_dataframe(
    df: pd.DataFrame,
    predictions: Dict[str, Optional[str]],
    confidences: Dict[str, float],
    model_name: str,
    prompt_file: str,
) -> pd.DataFrame:
    enriched = df.copy()
    if PREDICTION_KEY_COLUMN not in enriched.columns:
        enriched[PREDICTION_KEY_COLUMN] = enriched.apply(compute_prediction_key, axis=1)

    enriched[PREDICTION_KEY_COLUMN] = enriched[PREDICTION_KEY_COLUMN].astype(str)
    enriched["naics_prediction_key"] = enriched[PREDICTION_KEY_COLUMN]

    enriched["predicted_naics_code"] = enriched["naics_prediction_key"].map(predictions)
    enriched["predicted_naics_label"] = enriched["predicted_naics_code"].apply(
        format_naics_label
    )
    enriched["naics_prediction_confidence"] = (
        enriched["naics_prediction_key"].map(confidences).fillna(0.0)
    )
    enriched["naics_prediction_model"] = model_name
    enriched["naics_prediction_prompt"] = prompt_file
    enriched["naics_prediction_timestamp"] = datetime.utcnow().isoformat()
    enriched = enriched.drop(columns=[PREDICTION_KEY_COLUMN])
    return enriched


def persist_results(
    df: pd.DataFrame,
    predictions: Dict[str, Optional[str]],
    confidences: Dict[str, float],
    output_path: Path,
    model_name: str,
    prompt_file: str,
) -> Path:
    enriched = enrich_dataframe(df, predictions, confidences, model_name, prompt_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    enriched.to_csv(output_path, index=False)
    return output_path

def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Apply the tuned NAICS classifier to the full WARN dataset and "
            "emit an enhanced CSV with predicted labels."
        )
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT_PATH,
        help="Path to the input warn_clean.csv file.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Path for the enriched output CSV.",
    )
    parser.add_argument(
        "--tuning-results",
        type=Path,
        default=DEFAULT_TUNING_RESULTS,
        help="CSV containing historical tuning runs to pull the best config from.",
    )
    parser.add_argument(
        "--prompt-file",
        type=str,
        default=None,
        help="Override the prompt file used for classification.",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Override the OpenRouter model id.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=None,
        help="Override the API batch size (records per request).",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=None,
        help="Override the sampling temperature.",
    )
    parser.add_argument(
        "--top-p",
        type=float,
        default=None,
        help="Override the nucleus sampling parameter.",
    )
    parser.add_argument(
        "--max-rows",
        type=int,
        default=None,
        help="Optional limit on number of rows to process (useful for dry runs).",
    )
    parser.add_argument(
        "--include-cols",
        type=str,
        nargs="*",
        default=None,
        help=(
            "Optional list of columns to feed into the prompt. Defaults to the "
            "set used during tuning."
        ),
    )
    return parser.parse_args(argv)

def check_api_key() -> None:
    if not os.getenv("OPENROUTER_API_KEY"):
        raise EnvironmentError(
            "OPENROUTER_API_KEY is not set. Please export it before running this script."
        )

def apply_model(config: Dict[str, object], args: argparse.Namespace) -> Path:
    """Classify the input file and return the output path."""
    check_api_key()

    include_cols = args.include_cols or DEFAULT_INCLUDE_COLS
    print(f"Using columns in prompt: {include_cols}")

    if not args.input.exists():
        raise FileNotFoundError(f"Input file not found: {args.input}")

    print(f"Loading data from {args.input}...")
    df = pd.read_csv(args.input)
    if args.max_rows:
        df = df.head(args.max_rows)
        print(f"Limiting run to first {len(df)} rows (max-rows override)")

    df = ensure_naics_column(df)
    df[PREDICTION_KEY_COLUMN] = df.apply(compute_prediction_key, axis=1).astype(str)

    available_cols = [col for col in include_cols if col in df.columns]
    missing_cols = set(include_cols) - set(available_cols)
    if missing_cols:
        print(
            "Warning: the following columns are missing from the input and will "
            f"be skipped: {sorted(missing_cols)}"
        )
    if not available_cols:
        raise ValueError(
            "No usable columns for prompts. Please supply --include-cols that exist in the input."
        )

    prompt_file = args.prompt_file or config["prompt_file"]
    prompt_template = resolve_prompt_template(str(prompt_file))

    existing_predictions, existing_confidences = load_existing_predictions(args.output, df)
    predictions: Dict[str, Optional[str]] = dict(existing_predictions)
    confidences: Dict[str, float] = dict(existing_confidences)

    model_name = str(args.model or config["model"])

    rows_to_classify: List[Tuple[int, pd.Series]] = []
    for idx, row in df.iterrows():
        key = row[PREDICTION_KEY_COLUMN]
        if key in existing_predictions:
            continue
        rows_to_classify.append((idx, row))

    total_rows = len(df)
    total_rows_to_classify = len(rows_to_classify)
    if total_rows_to_classify == 0:
        print("All rows already have predictions. Refreshing output file and exiting.")
        enriched_df = enrich_dataframe(df, predictions, confidences, model_name, str(prompt_file))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        enriched_df.to_csv(args.output, index=False)
        print(f"Enhanced dataset written to {args.output}")
        return args.output

    print(f"Preparing to classify {total_rows_to_classify} new rows (out of {total_rows} total)...")

    credits_before = get_openrouter_credits()
    if credits_before:
        usage = credits_before.get("usage")
        remaining = credits_before.get("limit_remaining")
        print(
            f"OpenRouter usage before run: ${usage or 0:.4f} | "
            f"Remaining quota: ${remaining or 0:.4f}"
        )
    usage_start = credits_before.get("usage") if credits_before else None

    batch_size = int(args.batch_size or config["batch_size"])
    temperature = float(args.temperature or config["temperature"])
    top_p = float(args.top_p or config["top_p"])

    pricing_info = get_model_pricing_from_api(model_name)
    if not pricing_info:
        pricing_info = MODEL_PRICING.get(model_name.split(":")[0], {"input": 0.0, "output": 0.0})

    all_results: List[Dict[str, object]] = []

    consecutive_failures = 0

    start_time = time.time()
    total_batches = (
        (total_rows_to_classify // batch_size)
        + (1 if total_rows_to_classify % batch_size else 0)
        if total_rows_to_classify > 0
        else 0
    )

    try:
        for batch_idx, chunk_start in enumerate(range(0, total_rows_to_classify, batch_size), start=1):
            chunk = rows_to_classify[chunk_start : chunk_start + batch_size]
            print(
                f"[Batch {batch_idx}/{total_batches}] Processing rows {chunk_start + 1}-{chunk_start + len(chunk)}...",
                end=" ",
            )

            try:
                batch_results = classify_batch(
                    chunk,
                    available_cols,
                    temperature=temperature,
                    top_p=top_p,
                    prompt_template=prompt_template,
                    model_name=model_name,
                )
            except Exception as batch_error:  # noqa: BLE001
                consecutive_failures += 1
                print(
                    f"error ({consecutive_failures}/{MAX_CONSECUTIVE_FAILURES} consecutive failures): {batch_error}"
                )
                if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                    partial_path = persist_results(
                        df,
                        predictions,
                        confidences,
                        args.output,
                        model_name,
                        str(prompt_file),
                        partial=True,
                    )
                    print(
                        f"Maximum consecutive failures reached. Partial results saved to {partial_path}."
                    )
                    return partial_path
                continue

            all_results.extend(batch_results)

            for (row_idx, row_series), result in zip(chunk, batch_results):
                key = str(row_series[PREDICTION_KEY_COLUMN])
                predictions[key] = result.get("predicted_code")
                confidences[key] = float(result.get("confidence", 0.0))

            successful = sum(1 for r in batch_results if r.get("predicted_code"))
            avg_conf = sum(r.get("confidence", 0.0) for r in batch_results) / max(
                len(batch_results), 1
            )
            print(
                f"done ({successful}/{len(batch_results)} predictions, avg conf {avg_conf:.3f})"
            )

            if successful == 0:
                consecutive_failures += 1
                print(
                    f"    Warning: batch returned no predictions. Failure streak "
                    f"{consecutive_failures}/{MAX_CONSECUTIVE_FAILURES}."
                )
                if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                    partial_path = persist_results(
                        df,
                        predictions,
                        confidences,
                        args.output,
                        model_name,
                        str(prompt_file),
                        partial=True,
                    )
                    print(
                        f"Maximum consecutive failures reached. Partial results saved to {partial_path}."
                    )
                    return partial_path
            else:
                consecutive_failures = 0

            processed_rows = len(all_results)
            if (
                processed_rows % PROGRESS_UPDATE_INTERVAL == 0
                or processed_rows == total_rows_to_classify
            ):
                metrics_so_far = calculate_metrics(all_results, model_name=None)
                est_cost = (
                    (metrics_so_far["total_input_tokens"] / 1_000_000)
                    * pricing_info.get("input", 0.0)
                ) + (
                    (metrics_so_far["total_output_tokens"] / 1_000_000)
                    * pricing_info.get("output", 0.0)
                )

                labeled_results = [
                    r
                    for r in all_results
                    if r.get("actual_code") not in (None, "")
                    and pd.notna(r.get("actual_code"))
                ]
                if labeled_results:
                    labeled_metrics = calculate_metrics(labeled_results, model_name=None)
                    accuracy_msg = (
                        f"Accuracy (labeled {labeled_metrics['total']} rows): "
                        f"{labeled_metrics['accuracy']:.1f}%"
                    )
                else:
                    accuracy_msg = "Accuracy: n/a (no labeled rows)"

                progress_pct = (
                    processed_rows / total_rows_to_classify * 100
                    if total_rows_to_classify
                    else 100
                )
                print(
                    f"    Progress update: {processed_rows}/{total_rows_to_classify} ({progress_pct:.1f}%) | "
                    f"{accuracy_msg} | Avg conf: {metrics_so_far['avg_confidence']:.3f} | "
                    f"Est. cost: ${est_cost:.6f}"
                )

                if usage_start is not None:
                    credits_current = get_openrouter_credits()
                    if credits_current and credits_current.get("usage") is not None:
                        actual_cost = credits_current["usage"] - usage_start
                        if actual_cost >= 0:
                            print(f"      Actual cost so far: ${actual_cost:.6f}")
    except KeyboardInterrupt:
        partial_path = persist_results(
            df,
            predictions,
            confidences,
            args.output,
            model_name,
            str(prompt_file),
        )
        print(
            f"Run interrupted by user. Partial results saved to {partial_path}."
        )
        return partial_path
    except Exception as unexpected_error:  # noqa: BLE001
        partial_path = persist_results(
            df,
            predictions,
            confidences,
            args.output,
            model_name,
            str(prompt_file),
        )
        print(
            f"Unexpected error encountered: {unexpected_error}. Partial results saved to {partial_path}."
        )
        raise

    elapsed = time.time() - start_time
    print(
        f"Classification finished in {elapsed/60:.1f} minutes "
        f"({(elapsed/total_rows_to_classify) if total_rows_to_classify else 0:.2f}s per new row)."
    )

    credits_after = get_openrouter_credits()
    if credits_before and credits_after:
        usage_delta = (credits_after.get("usage") or 0) - (credits_before.get("usage") or 0)
        print(f"Approximate API cost this run: ${usage_delta:.4f}")

    enriched_df = enrich_dataframe(df, predictions, confidences, model_name, str(prompt_file))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    enriched_df.to_csv(args.output, index=False)
    print(f"Enhanced dataset written to {args.output}")

    summary = (
        enriched_df["predicted_naics_code"].value_counts(dropna=True) / total_rows * 100
    ).round(2)
    if not summary.empty:
        print("Prediction distribution (% of records):")
        for code, pct in summary.items():
            label = format_naics_label(code)
            print(f"  {code:>5} | {pct:5.2f}% | {label}")

    return args.output

def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)

    try:
        config = load_best_config(Path(args.tuning_results))
        apply_model(config, args)
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
