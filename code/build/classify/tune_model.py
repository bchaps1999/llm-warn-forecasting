#!/usr/bin/env python3
"""
Tune the LLM NAICS classifier on the validation set (staged search).

Stage 1 picks a prompt (prompts/*.txt), then model, batch size, temperature and
top_p in turn, each on a fixed sample of TOTAL_NOTICES validation notices.

Inputs:  data/derived/clean/warn_ind_validate.csv (not currently present),
         code/build/classify/prompts/*.txt
Outputs: output/tables/classification/tuning_results.csv (appended per run)
Network / cost: PAID OpenRouter API calls for every configuration tried;
  needs OPENROUTER_API_KEY in .env. Do not run without approval.

Usage: .venv/bin/python code/build/classify/tune_model.py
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

# Default prompt to use for model tuning
DEFAULT_PROMPT_FILE = "prompts/bayesian.txt"

# Prompts to test (now in Stage 1!)
PROMPTS_TO_TEST = {
    'bayesian': 'prompts/bayesian.txt',
    'bayesian_enhanced': 'prompts/bayesian_enhanced.txt',
    'bayesian_patterns': 'prompts/bayesian_patterns.txt',
    'bayesian_advanced': 'prompts/bayesian_advanced.txt',
    'bayesian_hierarchical': 'prompts/bayesian_hierarchical.txt',
    'balanced': 'prompts/balanced.txt',
    'fewshot': 'prompts/fewshot.txt',
    'distinctions': 'prompts/distinctions.txt',
    'detailed': 'prompts/detailed.txt',
    'decision_tree': 'prompts/decision_tree.txt',
}

# ============================================================================
# CONFIGURATION
# ============================================================================

# Data paths
# Data paths
CLASSIFY_DIR = project.path("code", "build", "classify")  # prompt paths are relative to this
DATA_PATH = project.data_derived("clean", "warn_ind_validate.csv")
RESULTS_PATH = project.output("tables", "classification", "tuning_results.csv")

# Models to test
MODELS = [
    'qwen/qwen3-235b-a22b-2507',
    'moonshotai/kimi-linear-48b-a3b-instruct',
    'x-ai/grok-4-fast',
    'google/gemini-2.5-flash-lite',
    'google/gemini-2.0-flash-001',
    'openai/gpt-4.1-mini',
    'openai/gpt-5-nano'
]

# Hyperparameters to test (after model selection)
BATCH_SIZES = [5, 10, 20]  # Notices per API call
TEMPERATURES = [0.0, 0.5, 1.0]
TOP_P_VALUES = [0.1, 0.5, 0.95]  # Nucleus sampling values

# Test configuration
TOTAL_NOTICES = 100  # Total notices to classify per run
INITIAL_MODEL = 'google/gemini-2.0-flash-001'  # Start with known good model
INITIAL_BATCH_SIZE = 10  # For initial prompt comparison
INITIAL_TEMPERATURE = 0.5  # For initial prompt comparison
INITIAL_TOP_P = 0.01  # For initial prompt comparison
PROGRESS_UPDATE_INTERVAL = 1000  # Notices between progress reports

# Columns to include in prompts
INCLUDE_COLS = ['company_name_clean', 'company', 'industry', 'state', 'city', 'county', 'is_temporary', 'union', 'number_of_workers']

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def load_prompt_template(prompt_file=None):
    """Load prompt template from file"""
    if prompt_file is None:
        prompt_file = DEFAULT_PROMPT_FILE
    
    prompt_path = os.path.join(CLASSIFY_DIR, prompt_file)
    
    with open(prompt_path, 'r') as f:
        return f.read()

def load_data(sample_size):
    """Load and sample WARN data"""
    print(f"Loading data from {DATA_PATH}...")
    df = pd.read_csv(DATA_PATH)
    print(f"Total records: {len(df)}")

    # Sample notices
    sample = df.sample(n=min(sample_size, len(df)), random_state=42)
    print(f"Sampled {len(sample)} notices\n")

    return sample

def run_classification_test(batch_df, model_name, batch_size, temperature, top_p, prompt_template):
    """
    Run a single classification test

    Args:
        batch_df: DataFrame with notices to classify
        model_name: OpenRouter model name
        batch_size: Number of notices per API call
        temperature: Model temperature
        top_p: Nucleus sampling parameter
        prompt_template: Pre-loaded prompt template

    Returns:
        Dictionary with test results and metrics
    """
    print(f"\n{'='*70}")
    print(f"Testing: {model_name}")
    print(f"  Batch size: {batch_size}, Temperature: {temperature}, Top-p: {top_p}")
    print(f"  Total notices: {len(batch_df)}")
    print(f"{'='*70}")

    # Get initial credits
    credits_before = get_openrouter_credits()
    if credits_before:
        print(f"Credits before: ${credits_before.get('usage', 0):.6f}")

    start_time = time.time()

    # Process in batches
    results = []
    batch_rows = list(batch_df.iterrows())

    usage_start = credits_before.get('usage', None) if credits_before else None

    for chunk_start in range(0, len(batch_rows), batch_size):
        chunk_end = min(chunk_start + batch_size, len(batch_rows))
        chunk = batch_rows[chunk_start:chunk_end]

        print(f"  Processing notices {chunk_start+1}-{chunk_end}...", end=' ')

        batch_results = classify_batch(
            chunk,
            INCLUDE_COLS,
            temperature=temperature,
            top_p=top_p,
            prompt_template=prompt_template,
            model_name=model_name
        )

        results.extend(batch_results)

        # Show quick stats for this chunk
        chunk_correct = sum(1 for r in batch_results if r['correct'])
        print(f"{chunk_correct}/{len(batch_results)} correct")

        processed_notices = len(results)
        if processed_notices % PROGRESS_UPDATE_INTERVAL == 0 or processed_notices == len(batch_rows):
            metrics_so_far = calculate_metrics(results, model_name=model_name)
            progress_pct = processed_notices / len(batch_rows) * 100
            print(
                f"    Progress update: {processed_notices}/{len(batch_rows)} "
                f"({progress_pct:.1f}%) | Accuracy: {metrics_so_far['accuracy']:.1f}% "
                f"| Avg conf: {metrics_so_far['avg_confidence']:.3f} "
                f"| Est. cost: ${metrics_so_far['total_cost']:.6f}"
            )

            if usage_start is not None:
                credits_current = get_openrouter_credits()
                if credits_current and 'usage' in credits_current:
                    actual_so_far = credits_current['usage'] - usage_start
                    if actual_so_far >= 0:
                        print(f"      Actual cost so far: ${actual_so_far:.6f}")

    elapsed_time = time.time() - start_time

    # Get final credits
    credits_after = get_openrouter_credits()
    actual_cost = 0.0
    if credits_before and credits_after:
        actual_cost = credits_after.get('usage', 0) - credits_before.get('usage', 0)
        print(f"Credits after: ${credits_after.get('usage', 0):.6f}")
        print(f"Actual cost: ${actual_cost:.6f}")

    # Calculate metrics
    metrics = calculate_metrics(results, model_name=model_name)

    print(f"\nResults:")
    print(f"  Accuracy: {metrics['accuracy']:.1f}%")
    print(f"  Avg confidence: {metrics['avg_confidence']:.3f}")
    print(f"  Estimated cost: ${metrics['total_cost']:.6f}")
    print(f"  Actual cost: ${actual_cost:.6f}")
    print(f"  Time: {elapsed_time:.1f}s")

    return {
        'timestamp': datetime.now().isoformat(),
        'model': model_name,
        'batch_size': batch_size,
        'temperature': temperature,
        'top_p': top_p,
        'total_notices': len(batch_df),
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
        'avg_time_per_notice': elapsed_time / len(batch_df)
    }

def save_results(results_list, path):
    """Save results to CSV"""
    df = pd.DataFrame(results_list)

    # Create directory if it doesn't exist
    os.makedirs(os.path.dirname(path), exist_ok=True)

    # Append to existing file or create new one
    if os.path.exists(path):
        existing_df = pd.read_csv(path)
        df = pd.concat([existing_df, df], ignore_index=True)

    df.to_csv(path, index=False)
    print(f"\nResults saved to {path}")

# ============================================================================
# TUNING STAGES
# ============================================================================

def stage1_select_prompt():
    """Stage 1: Select best prompt with known good model"""
    print("\n" + "="*70)
    print("STAGE 1: PROMPT SELECTION")
    print("="*70)
    print(f"Testing {len(PROMPTS_TO_TEST)} prompt variations with:")
    print(f"  - Model: {INITIAL_MODEL}")
    print(f"  - Batch size: {INITIAL_BATCH_SIZE}")
    print(f"  - Temperature: {INITIAL_TEMPERATURE}")
    print(f"  - Top-p: {INITIAL_TOP_P}")
    print(f"  - Total notices: {TOTAL_NOTICES}")

    # Load data once for all prompt tests
    data = load_data(TOTAL_NOTICES)

    results = []
    for prompt_name, prompt_file in PROMPTS_TO_TEST.items():
        try:
            print(f"\nLoading prompt from {prompt_file}...")
            prompt_template = load_prompt_template(prompt_file)
            print(f"Prompt length: {len(prompt_template)} characters")
            
            result = run_classification_test(
                data,
                INITIAL_MODEL,
                INITIAL_BATCH_SIZE,
                INITIAL_TEMPERATURE,
                INITIAL_TOP_P,
                prompt_template
            )
            result['prompt_name'] = prompt_name
            result['prompt_file'] = prompt_file
            results.append(result)
            
            # Save after each test
            save_results([result], RESULTS_PATH)
            
            # Brief pause between tests
            time.sleep(2)
            
        except Exception as e:
            print(f"\nERROR testing {prompt_name}: {e}")
            import traceback
            traceback.print_exc()
            continue

    # Find best prompt (break ties by cost)
    results_sorted = sorted(results, key=lambda x: (-x['accuracy'], x['estimated_cost']))
    best_result = results_sorted[0]

    print("\n" + "="*70)
    print("Prompt Comparison Results:")
    print(f"{'Prompt':<25} {'Accuracy':<10} {'Confidence':<12} {'Cost':<10}")
    print("-" * 70)
    for r in results_sorted:
        print(f"{r['prompt_name']:<25} {r['accuracy']:>6.1f}%    {r['avg_confidence']:>6.3f}       ${r['estimated_cost']:>7.5f}")
    
    print(f"\n{'='*70}")
    print(f"STAGE 1 COMPLETE - Best Prompt: {best_result['prompt_name']}")
    print(f"  File: {best_result['prompt_file']}")
    print(f"  Accuracy: {best_result['accuracy']:.1f}%")
    print(f"  Cost: ${best_result['estimated_cost']:.6f}")
    print(f"  Avg confidence: {best_result['avg_confidence']:.3f}")
    print(f"{'='*70}")

    return best_result['prompt_name'], best_result['prompt_file']

def stage2_select_model(best_prompt_file):
    """Stage 2: Compare models with best prompt"""
    print("\n" + "="*70)
    print("STAGE 2: MODEL SELECTION")
    print("="*70)
    print(f"Testing {len(MODELS)} models with:")
    print(f"  - Prompt: {best_prompt_file}")
    print(f"  - Batch size: {INITIAL_BATCH_SIZE}")
    print(f"  - Temperature: {INITIAL_TEMPERATURE}")
    print(f"  - Total notices: {TOTAL_NOTICES}")

    # Load data once for all model tests
    data = load_data(TOTAL_NOTICES)

    # Load best prompt template
    prompt_template = load_prompt_template(best_prompt_file)

    results = []
    for model in MODELS:
        result = run_classification_test(
            data,
            model,
            INITIAL_BATCH_SIZE,
            INITIAL_TEMPERATURE,
            INITIAL_TOP_P,
            prompt_template
        )
        results.append(result)

        # Save after each test
        save_results([result], RESULTS_PATH)

        # Brief pause between tests
        time.sleep(2)

    # Find best model (break ties by cost)
    results_sorted = sorted(results, key=lambda x: (-x['accuracy'], x['estimated_cost']))
    best_result = results_sorted[0]
    
    print(f"\n{'='*70}")
    print(f"STAGE 2 COMPLETE - Best Model: {best_result['model']}")
    print(f"  Accuracy: {best_result['accuracy']:.1f}%")
    print(f"  Cost: ${best_result['estimated_cost']:.6f}")
    print(f"{'='*70}")

    return best_result['model']

def stage3_select_batch_size(best_model, best_prompt_file):
    """Stage 3: Test different batch sizes with best model and prompt"""
    print("\n" + "="*70)
    print("STAGE 3: BATCH SIZE SELECTION")
    print("="*70)
    print(f"Testing {len(BATCH_SIZES)} batch sizes with:")
    print(f"  - Model: {best_model}")
    print(f"  - Prompt: {best_prompt_file}")
    print(f"  - Temperature: {INITIAL_TEMPERATURE}")
    print(f"  - Total notices: {TOTAL_NOTICES}")

    # Load fresh data sample
    data = load_data(TOTAL_NOTICES)
    prompt_template = load_prompt_template(best_prompt_file)

    results = []
    for batch_size in BATCH_SIZES:
        result = run_classification_test(
            data,
            best_model,
            batch_size,
            INITIAL_TEMPERATURE,
            INITIAL_TOP_P,
            prompt_template
        )
        results.append(result)
        save_results([result], RESULTS_PATH)
        time.sleep(2)

    # Find best batch size (break ties by cost)
    results_sorted = sorted(results, key=lambda x: (-x['accuracy'], x['estimated_cost']))
    best_result = results_sorted[0]
    
    print(f"\n{'='*70}")
    print(f"STAGE 3 COMPLETE - Best Batch Size: {best_result['batch_size']}")
    print(f"  Accuracy: {best_result['accuracy']:.1f}%")
    print(f"  Cost: ${best_result['estimated_cost']:.6f}")
    print(f"  Avg time per notice: {best_result['avg_time_per_notice']:.2f}s")
    print(f"{'='*70}")

    return best_result['batch_size']

def stage4_select_temperature(best_model, best_batch_size, best_prompt_file):
    """Stage 4: Test different temperatures with best model, batch size, and prompt"""
    print("\n" + "="*70)
    print("STAGE 4: TEMPERATURE SELECTION")
    print("="*70)
    print(f"Testing {len(TEMPERATURES)} temperatures with:")
    print(f"  - Model: {best_model}")
    print(f"  - Batch size: {best_batch_size}")
    print(f"  - Prompt: {best_prompt_file}")
    print(f"  - Total notices: {TOTAL_NOTICES}")

    # Load fresh data sample
    data = load_data(TOTAL_NOTICES)
    prompt_template = load_prompt_template(best_prompt_file)

    results = []
    for temp in TEMPERATURES:
        result = run_classification_test(
            data,
            best_model,
            best_batch_size,
            temp,
            INITIAL_TOP_P,
            prompt_template
        )
        results.append(result)
        save_results([result], RESULTS_PATH)
        time.sleep(2)

    # Find best temperature (break ties by cost)
    results_sorted = sorted(results, key=lambda x: (-x['accuracy'], x['estimated_cost']))
    best_result = results_sorted[0]
    
    print(f"\n{'='*70}")
    print(f"STAGE 4 COMPLETE - Best Temperature: {best_result['temperature']}")
    print(f"  Accuracy: {best_result['accuracy']:.1f}%")
    print(f"  Cost: ${best_result['estimated_cost']:.6f}")
    print(f"  Avg confidence: {best_result['avg_confidence']:.3f}")
    print(f"{'='*70}")

    return best_result['temperature']

def stage5_select_top_p(best_model, best_batch_size, best_temperature, best_prompt_file):
    """Stage 5: Test different top_p values with best model, batch size, temperature, and prompt"""
    print("\n" + "="*70)
    print("STAGE 5: TOP-P SELECTION")
    print("="*70)
    print(f"Testing {len(TOP_P_VALUES)} top-p values with:")
    print(f"  - Model: {best_model}")
    print(f"  - Batch size: {best_batch_size}")
    print(f"  - Temperature: {best_temperature}")
    print(f"  - Prompt: {best_prompt_file}")
    print(f"  - Total notices: {TOTAL_NOTICES}")

    # Load fresh data sample
    data = load_data(TOTAL_NOTICES)
    prompt_template = load_prompt_template(best_prompt_file)

    results = []
    for top_p in TOP_P_VALUES:
        result = run_classification_test(
            data,
            best_model,
            best_batch_size,
            best_temperature,
            top_p,
            prompt_template
        )
        results.append(result)
        save_results([result], RESULTS_PATH)
        time.sleep(2)

    # Find best top_p (break ties by cost)
    results_sorted = sorted(results, key=lambda x: (-x['accuracy'], x['estimated_cost']))
    best_result = results_sorted[0]
    
    print(f"\n{'='*70}")
    print(f"STAGE 5 COMPLETE - Best Top-p: {best_result['top_p']}")
    print(f"  Accuracy: {best_result['accuracy']:.1f}%")
    print(f"  Cost: ${best_result['estimated_cost']:.6f}")
    print(f"  Avg confidence: {best_result['avg_confidence']:.3f}")
    print(f"{'='*70}")

    return best_result['top_p']



# ============================================================================
# MAIN
# ============================================================================

def main():
    """Run full tuning pipeline"""
    print("\n" + "="*70)
    print("MODEL TUNING PIPELINE")
    print("="*70)
    print(f"Starting model: {INITIAL_MODEL}")
    print(f"Results will be saved to: {RESULTS_PATH}")

    overall_start = time.time()

    # Stage 1: Select prompt (with known good model)
    best_prompt_name, best_prompt_file = stage1_select_prompt()

    # Stage 2: Select model (with best prompt)
    best_model = stage2_select_model(best_prompt_file)

    # Stage 3: Select batch size (with best model and prompt)
    best_batch_size = stage3_select_batch_size(best_model, best_prompt_file)

    # Stage 4: Select temperature (with best model, batch size, and prompt)
    best_temperature = stage4_select_temperature(best_model, best_batch_size, best_prompt_file)

    # Stage 5: Select top_p (with all best parameters)
    best_top_p = stage5_select_top_p(best_model, best_batch_size, best_temperature, best_prompt_file)

    overall_elapsed = time.time() - overall_start

    # Final summary
    print("\n" + "="*70)
    print("TUNING COMPLETE")
    print("="*70)
    print(f"Best configuration:")
    print(f"  Prompt: {best_prompt_name} ({best_prompt_file})")
    print(f"  Model: {best_model}")
    print(f"  Batch size: {best_batch_size}")
    print(f"  Temperature: {best_temperature}")
    print(f"  Top-p: {best_top_p}")
    print(f"\nTotal tuning time: {overall_elapsed/60:.1f} minutes")
    print(f"Results saved to: {RESULTS_PATH}")
    print("="*70)

if __name__ == "__main__":
    main()
