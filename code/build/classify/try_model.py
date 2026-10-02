#!/usr/bin/env python3
"""
Quick trial of one LLM NAICS configuration on a sample of validation notices.

Settings (model, batch sizes, temperature, top_p, prompt) are set in the
__main__ block; an optional first argument overrides the prompt file. A prompt
given as a bare filename is looked up in prompts/; a relative path is resolved
against code/build/classify/.

Inputs:  data/derived/clean/warn_ind_validate.csv (not currently present),
         code/build/classify/prompts/*.txt
Outputs: output/tables/classification/try_predictions.csv
Network / cost: PAID OpenRouter API calls; needs OPENROUTER_API_KEY in .env.
  Do not run without approval.

Usage: .venv/bin/python code/build/classify/try_model.py [prompt_file]
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import pandas as pd
import time
from pathlib import Path

import project
from llm_classify import (
    classify_batch,
    calculate_metrics,
    load_prompt_template,
    get_openrouter_credits,
    NAICS_CODES
)

CLASSIFY_DIR = project.path("code", "build", "classify")


def load_data(csv_path):
    """Load the WARN dataset"""
    df = pd.read_csv(csv_path)
    return df

def sample_batch(df, batch_size=50, random_state=42):
    """Sample a batch of notices from the dataset with fixed seed for reproducibility"""
    return df.sample(n=min(batch_size, len(df)), random_state=random_state)

def load_prompt_from_file(filepath):
    """Load prompt template from file"""
    prompts_dir = CLASSIFY_DIR / "prompts"
    
    # If it's just a filename, look in prompts directory
    if not '/' in str(filepath):
        full_path = prompts_dir / filepath
    else:
        full_path = CLASSIFY_DIR / filepath  # absolute paths are kept by pathlib
    
    if not full_path.exists():
        raise FileNotFoundError(f"Prompt file not found: {filepath}")
    
    with open(full_path, 'r') as f:
        return f.read()

def main(batch_size=50, api_batch_size=5, temperature=0.0, top_p=1.0, model_name='google/gemini-2.5-flash-lite-preview-09-2025:nitro', prompt_file=None):
    """
    Main function to process batch of WARN notices

    Args:
        batch_size: Number of notices to process (default 50)
        api_batch_size: Number of notices per API call (default 5)
        temperature: Model temperature for generation (default 0.0 for deterministic output)
        top_p: Nucleus sampling parameter (default 1.0 for full distribution)
        model_name: Model to use via OpenRouter
    """
    # Load data
    csv_path = project.data_derived("clean", "warn_ind_validate.csv")
    print("Loading WARN data...")
    df = load_data(csv_path)
    print(f"Loaded {len(df)} records\n")

    # Sample batch
    print(f"Sampling batch of {batch_size} companies...")
    batch = sample_batch(df, batch_size)
    print(f"Selected {len(batch)} records\n")

    # Columns to include in model input
    include_cols = ['company', 'industry', 'state']

    # Load prompt template once (for efficiency)
    if prompt_file:
        print(f"Loading prompt template from {prompt_file}...")
        prompt_template = load_prompt_from_file(prompt_file)
        print(f"Prompt length: {len(prompt_template)} characters")
    else:
        print("Loading default prompt template...")
        prompt_template = load_prompt_template()

    # Check credits before starting
    print(f"Using model: {model_name}")
    print(f"Fetching OpenRouter credit info...")
    credits = get_openrouter_credits()
    if credits:
        if credits['limit'] is not None:
            print(f"Credits: ${credits['limit_remaining']:.4f} / ${credits['limit']:.2f} remaining")
        else:
            print(f"Credits: Unlimited (usage: ${credits['usage']:.4f} all-time)")
        print(f"Usage today: ${credits['usage_daily']:.4f}")

    print(f"\nBatch mode: {api_batch_size} companies per API call")
    print(f"Processing {len(batch)} companies in chunks of {api_batch_size}...")
    start_time = time.time()

    results = []
    batch_rows = list(batch.iterrows())

    # Process in chunks of api_batch_size companies
    for chunk_start in range(0, len(batch_rows), api_batch_size):
        chunk_end = min(chunk_start + api_batch_size, len(batch_rows))
        chunk = batch_rows[chunk_start:chunk_end]

        print(f"\n  Processing companies {chunk_start+1}-{chunk_end} (batch of {len(chunk)})...")

        # Process this batch (single model call for all companies)
        batch_results = classify_batch(chunk, include_cols, temperature, top_p, prompt_template, model_name=model_name)

        # Display and collect results
        for i, result in enumerate(batch_results):
            results.append(result)
            global_idx = chunk_start + i

            # Display result with confidence
            correct_str = '✓' if result['correct'] else '✗'
            confidence = result.get('confidence', 0.0)

            # Show prediction and confidence
            print(f"    [{global_idx+1}/{len(batch)}] {result['company'][:30]:30s} - {correct_str} conf:{confidence:.3f} (pred:{result['predicted_code']} actual:{result['actual_code']})")

    elapsed_time = time.time() - start_time
    print(f"\nCompleted in {elapsed_time:.2f} seconds")
    print(f"Average time per company: {elapsed_time/len(batch):.2f} seconds\n")

    # Check credits after completion
    print(f"\nFetching updated credit info...")
    credits_after = get_openrouter_credits()
    if credits and credits_after:
        credits_used = (credits_after.get('usage', 0) - credits.get('usage', 0))
        print(f"Credits used this run: ${credits_used:.6f}")
        if credits_after['limit'] is not None:
            print(f"Credits remaining: ${credits_after['limit_remaining']:.4f} / ${credits_after['limit']:.2f}")
        print(f"Updated usage today: ${credits_after['usage_daily']:.4f}\n")
    elif credits_after:
        print(f"Updated usage today: ${credits_after['usage_daily']:.4f}\n")

    # Calculate metrics
    metrics = calculate_metrics(results, model_name=model_name)

    # Disaggregate results by industry field availability
    results_with_industry = []
    results_without_industry = []
    for i, result in enumerate(results):
        _, notice = batch_rows[i]
        has_industry = pd.notna(notice.get('industry')) and notice.get('industry') != ''
        if has_industry:
            results_with_industry.append(result)
        else:
            results_without_industry.append(result)

    metrics_with_industry = calculate_metrics(results_with_industry, model_name=model_name) if results_with_industry else None
    metrics_without_industry = calculate_metrics(results_without_industry, model_name=model_name) if results_without_industry else None

    # Display aggregate results
    print("="*70)
    print("AGGREGATE RESULTS")
    print("="*70)
    print(f"\n📊 ACCURACY")
    print(f"  Companies correctly classified: {metrics['correct']}/{metrics['total']}")
    print(f"  Accuracy: {metrics['accuracy']:.1f}%")

    print(f"\n🎯 CONFIDENCE SCORES")
    print(f"  Average confidence (overall): {metrics['avg_confidence']:.3f}")
    print(f"  Average confidence (correct): {metrics['avg_confidence_correct']:.3f}")
    print(f"  Average confidence (incorrect): {metrics['avg_confidence_incorrect']:.3f}")

    # Display disaggregated results
    print(f"\n📋 DISAGGREGATED BY INDUSTRY FIELD AVAILABILITY")
    print(f"\n  WITH Industry Field:")
    if metrics_with_industry:
        print(f"    Count: {metrics_with_industry['total']} companies ({metrics_with_industry['total']/metrics['total']*100:.1f}%)")
        print(f"    Accuracy: {metrics_with_industry['accuracy']:.1f}%")
        print(f"    Avg confidence: {metrics_with_industry['avg_confidence']:.3f}")
    else:
        print(f"    Count: 0 companies")

    print(f"\n  WITHOUT Industry Field:")
    if metrics_without_industry:
        print(f"    Count: {metrics_without_industry['total']} companies ({metrics_without_industry['total']/metrics['total']*100:.1f}%)")
        print(f"    Accuracy: {metrics_without_industry['accuracy']:.1f}%")
        print(f"    Avg confidence: {metrics_without_industry['avg_confidence']:.3f}")
    else:
        print(f"    Count: 0 companies")

    if metrics_with_industry and metrics_without_industry:
        acc_diff = metrics_with_industry['accuracy'] - metrics_without_industry['accuracy']
        conf_diff = metrics_with_industry['avg_confidence'] - metrics_without_industry['avg_confidence']
        print(f"\n  Difference (With - Without):")
        print(f"    Accuracy: {acc_diff:+.1f} percentage points")
        print(f"    Confidence: {conf_diff:+.3f}")

    print(f"\n💰 COST ESTIMATE")
    print(f"  Input tokens:  {metrics['total_input_tokens']:,} (avg: {metrics['avg_input_tokens']:.0f} per company)")
    print(f"  Output tokens: {metrics['total_output_tokens']:,} (avg: {metrics['avg_output_tokens']:.0f} per company)")
    print(f"  Input cost:    ${metrics['input_cost']:.6f}")
    print(f"  Output cost:   ${metrics['output_cost']:.6f}")
    print(f"  Total cost:    ${metrics['total_cost']:.6f}")

    print(f"\n📈 PREDICTION DISTRIBUTION")
    for code, count in metrics['prediction_distribution'].most_common():
        code_str = str(code) if code else "None"
        code_name = NAICS_CODES.get(code, "Unknown")
        print(f"  {code_str:8s}: {count:2d} ({count/metrics['total']*100:4.1f}%) - {code_name}")

    print(f"\n🎯 ACTUAL DISTRIBUTION")
    for code, count in metrics['actual_distribution'].most_common():
        code_str = str(code) if code else "None"
        code_name = NAICS_CODES.get(code, "Unknown")
        print(f"  {code_str:8s}: {count:2d} ({count/metrics['total']*100:4.1f}%) - {code_name}")

    # Show misclassifications
    errors = [r for r in results if not r['correct']]
    if errors:
        print(f"\n❌ MISCLASSIFICATIONS ({len(errors)})")
        for err in errors[:10]:  # Show first 10
            pred_code = str(err['predicted_code']) if err['predicted_code'] else "None"
            actual_code = str(err['actual_code']) if err['actual_code'] else "None"
            print(f"  {err['company'][:40]:40s}")
            print(f"    Predicted: {pred_code:8s} {NAICS_CODES.get(err['predicted_code'], 'Unknown')}")
            print(f"    Actual:    {actual_code:8s} {NAICS_CODES.get(err['actual_code'], 'Unknown')}")
            print()

    print("="*70)

    # Save predictions to CSV
    predictions_path = project.output("tables", "classification", "try_predictions.csv")
    print(f"\nSaving predictions to {predictions_path}...")

    predictions_df = pd.DataFrame([{
        'id': r['id'],
        'company': r['company'],
        'actual_code': r['actual_code'],
        'actual_sector': NAICS_CODES.get(r['actual_code'], 'Unknown'),
        'actual_industry': r.get('actual_industry', ''),
        'predicted_code': r['predicted_code'],
        'predicted_sector': NAICS_CODES.get(r['predicted_code'], 'Unknown'),
        'confidence': r['confidence'],
        'correct': r['correct'],
        'input_tokens': r['input_tokens'],
        'output_tokens': r['output_tokens']
    } for r in results])
    predictions_df.to_csv(predictions_path, index=False)
    print(f"Saved {len(predictions_df)} predictions")

    return results, metrics

if __name__ == "__main__":
    # Configuration parameters (use optimal settings from tune_model.py)
    MODEL_NAME = 'x-ai/grok-4-fast'  # Optimal model from tuning
    BATCH_SIZE = 100            # Number of companies to process from dataset
    API_BATCH_SIZE = 10        # Number of companies per API call
    TEMPERATURE = 0.0         # Optimal temperature from tuning
    TOP_P = 0.01              # Optimal top_p from tuning
    PROMPT_FILE = 'prompts/bayesian.txt'     # Optional: specify prompt file
    
    # Check for command line argument for prompt file
    if len(sys.argv) > 1:
        PROMPT_FILE = sys.argv[1]
        print(f"\n{'='*70}")
        print(f"Testing with prompt file: {PROMPT_FILE}")
        print(f"{'='*70}\n")

    results, metrics = main(
        batch_size=BATCH_SIZE,
        api_batch_size=API_BATCH_SIZE,
        temperature=TEMPERATURE,
        top_p=TOP_P,
        model_name=MODEL_NAME,
        prompt_file=PROMPT_FILE
    )

    # Analyze confidence threshold performance
    print("\n" + "="*70)
    print("CONFIDENCE THRESHOLD ANALYSIS")
    print("="*70)

    threshold = 0.8
    high_conf = [r for r in results if r.get('confidence', 0) >= threshold]
    low_conf = [r for r in results if r.get('confidence', 0) < threshold]

    if high_conf:
        high_conf_correct = sum(1 for r in high_conf if r['correct'])
        high_conf_accuracy = (high_conf_correct / len(high_conf) * 100)
        print(f"\nHigh Confidence (>= {threshold}):")
        print(f"  Count: {len(high_conf)}/{len(results)} ({len(high_conf)/len(results)*100:.1f}%)")
        print(f"  Correct: {high_conf_correct}/{len(high_conf)}")
        print(f"  Accuracy: {high_conf_accuracy:.1f}%")
    else:
        high_conf_accuracy = 0

    if low_conf:
        low_conf_correct = sum(1 for r in low_conf if r['correct'])
        low_conf_accuracy = (low_conf_correct / len(low_conf) * 100)
        print(f"\nLow Confidence (< {threshold}):")
        print(f"  Count: {len(low_conf)}/{len(results)} ({len(low_conf)/len(results)*100:.1f}%)")
        print(f"  Correct: {low_conf_correct}/{len(low_conf)}")
        print(f"  Accuracy: {low_conf_accuracy:.1f}%")
    else:
        low_conf_accuracy = 0

    if high_conf and low_conf:
        print(f"\nAccuracy Difference: {high_conf_accuracy - low_conf_accuracy:.1f} percentage points")
    print("="*70)
