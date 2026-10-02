#!/usr/bin/env python3
"""
Evaluate the tuned LLM NAICS classifier on the held-out test set.

Reads the best configuration from the tuning results (falls back to a built-in
default), classifies every test notice, and writes predictions and metrics.

Inputs:  data/derived/clean/warn_ind_test.csv (not currently present),
         output/tables/classification/tuning_results.csv,
         code/build/classify/prompts/*.txt
Outputs: output/tables/classification/test_predictions.csv,
         output/tables/classification/test_metrics.csv
Network / cost: PAID OpenRouter API calls (one per batch of test notices);
  needs OPENROUTER_API_KEY in .env. Do not run without approval.

Usage: .venv/bin/python code/build/classify/test_model.py
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import os
import pandas as pd
import time
from datetime import datetime

import project
from llm_classify import (
    classify_batch,
    calculate_metrics,
    get_openrouter_credits,
    NAICS_CODES
)

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def load_prompt_template(prompt_file='prompts/bayesian_patterns.txt'):
    """Load prompt template from file"""
    prompt_path = os.path.join(CLASSIFY_DIR, prompt_file)
    
    with open(prompt_path, 'r') as f:
        return f.read()

# ============================================================================
# CONFIGURATION
# ============================================================================

# Data paths
# Data paths
CLASSIFY_DIR = project.path("code", "build", "classify")  # prompt paths are relative to this
DATA_PATH = project.data_derived("clean", "warn_ind_test.csv")
TUNING_RESULTS_PATH = project.output("tables", "classification", "tuning_results.csv")
PREDICTIONS_PATH = project.output("tables", "classification", "test_predictions.csv")
METRICS_PATH = project.output("tables", "classification", "test_metrics.csv")

# Columns to include in prompts
INCLUDE_COLS = ['company', 'industry', 'state']

# ============================================================================
# LOAD BEST CONFIGURATION FROM TUNING RESULTS
# ============================================================================

def load_best_config():
    """Load best model configuration from tuning results CSV"""
    if not os.path.exists(TUNING_RESULTS_PATH):
        print(f"Warning: Tuning results not found at {TUNING_RESULTS_PATH}")
        print("Using default configuration based on prompt tuning results...")
        return {
            'model': 'google/gemini-2.0-flash-001',
            'batch_size': 10,
            'temperature': 0.5,
            'top_p': 0.01,
            'prompt_file': 'prompts/bayesian_patterns.txt'
        }

    tuning_df = pd.read_csv(TUNING_RESULTS_PATH)

    if len(tuning_df) == 0:
        print("Warning: Tuning results CSV is empty")
        print("Using default configuration based on prompt tuning results...")
        return {
            'model': 'google/gemini-2.0-flash-001',
            'batch_size': 10,
            'temperature': 0.5,
            'top_p': 0.01,
            'prompt_file': 'prompts/bayesian_patterns.txt'
        }

    # Find the row with highest accuracy
    best_row = tuning_df.loc[tuning_df['accuracy'].idxmax()]

    # Get prompt file, handling NaN/missing values
    prompt_file = best_row.get('prompt_file', 'prompts/bayesian_patterns.txt')
    if pd.isna(prompt_file) or prompt_file == 'nan':
        prompt_file = 'prompts/bayesian_patterns.txt'
    
    config = {
        'model': best_row['model'],
        'batch_size': int(best_row['batch_size']),
        'temperature': float(best_row['temperature']),
        'top_p': float(best_row.get('top_p', 0.01)),
        'prompt_file': prompt_file
    }

    print(f"Loaded best configuration from {TUNING_RESULTS_PATH}:")
    print(f"  Model: {config['model']}")
    print(f"  Batch size: {config['batch_size']}")
    print(f"  Temperature: {config['temperature']}")
    print(f"  Top-p: {config['top_p']}")
    print(f"  Prompt: {config['prompt_file']}")
    print(f"  (Tuning accuracy: {best_row['accuracy']:.1f}%)\n")

    return config

# ============================================================================
# MAIN VALIDATION FUNCTION
# ============================================================================

def run_validation():
    """Run testing on full test set with best configuration"""

    # Load best configuration from tuning results
    best_config = load_best_config()
    BEST_MODEL = best_config['model']
    BEST_BATCH_SIZE = best_config['batch_size']
    BEST_TEMPERATURE = best_config['temperature']
    BEST_TOP_P = best_config['top_p']
    BEST_PROMPT_FILE = best_config['prompt_file']

    print("\n" + "="*70)
    print("MODEL TESTING")
    print("="*70)
    print(f"Configuration:")
    print(f"  Model: {BEST_MODEL}")
    print(f"  Batch size: {BEST_BATCH_SIZE}")
    print(f"  Temperature: {BEST_TEMPERATURE}")
    print(f"  Top-p: {BEST_TOP_P}")
    print(f"  Prompt: {BEST_PROMPT_FILE}")
    print("="*70 + "\n")

    # Load full test data
    print(f"Loading test data from {DATA_PATH}...")
    validation_df = pd.read_csv(DATA_PATH)
    print(f"Test set size: {len(validation_df)} companies\n")

    # Load prompt template
    print(f"Loading prompt template from {BEST_PROMPT_FILE}...")
    prompt_template = load_prompt_template(BEST_PROMPT_FILE)

    # Get initial credits
    print("Fetching OpenRouter credits...")
    credits_before = get_openrouter_credits()
    if credits_before:
        usage_before = credits_before.get('usage', 0)
        print(f"Credits before: ${usage_before:.6f}")
        if credits_before.get('limit'):
            print(f"Remaining: ${credits_before.get('limit_remaining', 0):.4f} / ${credits_before.get('limit', 0):.2f}")
    else:
        usage_before = 0

    print(f"\nProcessing {len(validation_df)} companies in batches of {BEST_BATCH_SIZE}...")
    print(f"Estimated API calls: {len(validation_df) // BEST_BATCH_SIZE + (1 if len(validation_df) % BEST_BATCH_SIZE else 0)}\n")

    start_time = time.time()

    # Process in batches
    results = []
    batch_rows = list(validation_df.iterrows())
    total_batches = len(batch_rows) // BEST_BATCH_SIZE + (1 if len(batch_rows) % BEST_BATCH_SIZE else 0)

    for batch_idx, chunk_start in enumerate(range(0, len(batch_rows), BEST_BATCH_SIZE), 1):
        chunk_end = min(chunk_start + BEST_BATCH_SIZE, len(batch_rows))
        chunk = batch_rows[chunk_start:chunk_end]

        print(f"[Batch {batch_idx}/{total_batches}] Processing companies {chunk_start+1}-{chunk_end}...", end=' ')

        batch_results = classify_batch(
            chunk,
            INCLUDE_COLS,
            temperature=BEST_TEMPERATURE,
            top_p=BEST_TOP_P,
            prompt_template=prompt_template,
            model_name=BEST_MODEL
        )

        results.extend(batch_results)

        # Show quick stats
        chunk_correct = sum(1 for r in batch_results if r['correct'])
        avg_conf = sum(r['confidence'] for r in batch_results) / len(batch_results)
        print(f"{chunk_correct}/{len(batch_results)} correct (avg conf: {avg_conf:.3f})")

        # Progress update every 10 batches
        if batch_idx % 10 == 0:
            elapsed = time.time() - start_time
            companies_done = chunk_end
            rate = companies_done / elapsed
            remaining = len(batch_rows) - companies_done
            eta_seconds = remaining / rate if rate > 0 else 0
            print(f"  Progress: {companies_done}/{len(batch_rows)} ({companies_done/len(batch_rows)*100:.1f}%) | "
                  f"Rate: {rate:.1f} companies/sec | ETA: {eta_seconds/60:.1f} min")

    elapsed_time = time.time() - start_time

    # Get final credits
    print("\nFetching final credits...")
    credits_after = get_openrouter_credits()
    actual_cost = 0.0
    if credits_before and credits_after:
        usage_after = credits_after.get('usage', 0)
        actual_cost = usage_after - usage_before
        print(f"Credits after: ${usage_after:.6f}")
        print(f"Actual cost: ${actual_cost:.6f}")
        if credits_after.get('limit'):
            print(f"Remaining: ${credits_after.get('limit_remaining', 0):.4f} / ${credits_after.get('limit', 0):.2f}")

    # Calculate metrics
    print("\nCalculating metrics...")
    metrics = calculate_metrics(results, model_name=BEST_MODEL)

    # Display results
    print("\n" + "="*70)
    print("TEST RESULTS")
    print("="*70)

    print(f"\n📊 ACCURACY")
    print(f"  Companies correctly classified: {metrics['correct']}/{metrics['total']}")
    print(f"  Accuracy: {metrics['accuracy']:.1f}%")

    print(f"\n🎯 CONFIDENCE SCORES")
    print(f"  Average confidence (overall): {metrics['avg_confidence']:.3f}")
    print(f"  Average confidence (correct): {metrics['avg_confidence_correct']:.3f}")
    print(f"  Average confidence (incorrect): {metrics['avg_confidence_incorrect']:.3f}")

    print(f"\n💰 COST")
    print(f"  Input tokens:  {metrics['total_input_tokens']:,} (avg: {metrics['avg_input_tokens']:.0f} per company)")
    print(f"  Output tokens: {metrics['total_output_tokens']:,} (avg: {metrics['avg_output_tokens']:.0f} per company)")
    print(f"  Estimated cost: ${metrics['total_cost']:.6f}")
    print(f"  Actual cost:    ${actual_cost:.6f}")

    print(f"\n⏱️  PERFORMANCE")
    print(f"  Total time: {elapsed_time:.1f}s ({elapsed_time/60:.1f} min)")
    print(f"  Time per company: {elapsed_time/len(results):.2f}s")
    print(f"  Companies per second: {len(results)/elapsed_time:.2f}")

    # Top predictions
    print(f"\n📈 TOP 5 PREDICTED CATEGORIES")
    for code, count in metrics['prediction_distribution'].most_common(5):
        code_str = str(code) if code else "None"
        code_name = NAICS_CODES.get(code, "Unknown")
        pct = count/metrics['total']*100
        print(f"  {code_str:8s}: {count:4d} ({pct:4.1f}%) - {code_name}")

    # Show some misclassifications
    errors = [r for r in results if not r['correct']]
    if errors:
        print(f"\n❌ SAMPLE MISCLASSIFICATIONS (showing 10 of {len(errors)})")
        for err in errors[:10]:
            pred_code = str(err['predicted_code']) if err['predicted_code'] else "None"
            actual_code = str(err['actual_code']) if err['actual_code'] else "None"
            print(f"  {err['company'][:50]:50s} (conf: {err['confidence']:.3f})")
            print(f"    Predicted: {pred_code:8s} {NAICS_CODES.get(err['predicted_code'], 'Unknown')}")
            print(f"    Actual:    {actual_code:8s} {NAICS_CODES.get(err['actual_code'], 'Unknown')}")

    # Confidence threshold analysis
    print(f"\n🔍 CONFIDENCE THRESHOLD ANALYSIS")
    for threshold in [0.5, 0.6, 0.7, 0.8, 0.9]:
        high_conf = [r for r in results if r.get('confidence', 0) >= threshold]
        if high_conf:
            high_conf_correct = sum(1 for r in high_conf if r['correct'])
            high_conf_accuracy = (high_conf_correct / len(high_conf) * 100)
            print(f"  Confidence >= {threshold}: {len(high_conf):4d} companies ({len(high_conf)/len(results)*100:4.1f}%) | "
                  f"Accuracy: {high_conf_accuracy:5.1f}%")

    print("="*70)

    # Save detailed predictions
    print(f"\nSaving predictions to {PREDICTIONS_PATH}...")
    predictions_df = pd.DataFrame([{
        'id': r['id'],
        'company': r['company'],
        'actual_code': r['actual_code'],
        'actual_sector': NAICS_CODES.get(r['actual_code'], 'Unknown'),
        'actual_industry': r['actual_industry'],
        'predicted_code': r['predicted_code'],
        'predicted_sector': NAICS_CODES.get(r['predicted_code'], 'Unknown'),
        'confidence': r['confidence'],
        'correct': r['correct'],
        'number_of_workers': r['number_of_workers'],
        'input_tokens': r['input_tokens'],
        'output_tokens': r['output_tokens']
    } for r in results])
    predictions_df.to_csv(PREDICTIONS_PATH, index=False)

    # Save summary metrics
    print(f"Saving metrics to {METRICS_PATH}...")
    metrics_df = pd.DataFrame([{
        'timestamp': datetime.now().isoformat(),
        'model': BEST_MODEL,
        'batch_size': BEST_BATCH_SIZE,
        'temperature': BEST_TEMPERATURE,
        'test_size': len(results),
        'accuracy': metrics['accuracy'],
        'avg_confidence': metrics['avg_confidence'],
        'avg_confidence_correct': metrics['avg_confidence_correct'],
        'avg_confidence_incorrect': metrics['avg_confidence_incorrect'],
        'total_input_tokens': metrics['total_input_tokens'],
        'total_output_tokens': metrics['total_output_tokens'],
        'avg_input_tokens': metrics['avg_input_tokens'],
        'avg_output_tokens': metrics['avg_output_tokens'],
        'estimated_cost': metrics['total_cost'],
        'actual_cost': actual_cost,
        'elapsed_time': elapsed_time,
        'companies_per_second': len(results)/elapsed_time
    }])

    if os.path.exists(METRICS_PATH):
        existing_metrics = pd.read_csv(METRICS_PATH)
        metrics_df = pd.concat([existing_metrics, metrics_df], ignore_index=True)

    metrics_df.to_csv(METRICS_PATH, index=False)

    print(f"\n✅ Testing complete!")
    print(f"  Predictions: {PREDICTIONS_PATH}")
    print(f"  Metrics: {METRICS_PATH}")
    print("="*70 + "\n")

    return results, metrics

# ============================================================================
# MAIN
# ============================================================================

def main():
    """Run testing on full test set"""
    results, metrics = run_validation()
    return results, metrics

if __name__ == "__main__":
    main()
