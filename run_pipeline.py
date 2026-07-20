# -*- coding: utf-8 -*-
"""
WARN pipeline driver.

Runs the full pipeline in order:

  1. Fetch    code/build/get_ces_data.py            (BLS API; --skip-fetch)
  2. Clean    code/build/clean_data.py
  3. Enhance  code/build/enhance/apply_model.py     (OpenRouter LLM; --skip-llm)
  4. Aggregate
              code/build/aggregate_state_data.py
              code/build/aggregate_sector_data.py
  5. Seasonal adjustment
              code/build/seasonal_adjustment.py --mode all
  6. Explore  code/explore/plot_industry_trends.py
              code/explore/plot_data_quality.py
              code/explore/plot_classification_metrics.py
  7. Forecast code/analysis/forecasting_exercise.py (FRED API, slow; --skip-forecast)
  8. Figures  code/analysis/generate_paper_figures.py

Steps 1, 3, and 7 need API keys (see .env.example) and are skippable when the
corresponding outputs already exist. Run from the repository root:

    python run_pipeline.py [--skip-fetch] [--skip-llm] [--skip-forecast]
"""

import argparse
import os
import subprocess
import sys
import time

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))


def run_script(script_path, args=None):
    """Run a python script and check for errors."""
    cmd = [sys.executable, os.path.join(PROJECT_ROOT, script_path)]
    if args:
        cmd.extend(args)

    print(f"\n{'=' * 80}")
    print(f"Running: {script_path} {' '.join(args) if args else ''}")
    print(f"{'=' * 80}\n")

    start_time = time.time()
    result = subprocess.run(cmd, cwd=PROJECT_ROOT)
    duration = time.time() - start_time
    if result.returncode == 0:
        print(f"\nSuccess ({duration:.2f}s)")
        return True
    print(f"\nError running {script_path}. Exit code: {result.returncode}")
    return False


def main():
    parser = argparse.ArgumentParser(
        description="Run the WARN data pipeline end to end.",
        epilog="Skippable steps require API keys and/or significant runtime; "
               "skipping them reuses existing outputs on disk."
    )
    parser.add_argument('--skip-fetch', action='store_true',
                        help="skip downloading CES employment data (BLS_API_KEY)")
    parser.add_argument('--skip-llm', action='store_true',
                        help="skip LLM industry classification (OPENROUTER_API_KEY, costs money)")
    parser.add_argument('--skip-forecast', action='store_true',
                        help="skip the forecasting exercise (FRED_API_KEY, slow)")
    args = parser.parse_args()

    scripts = []
    if not args.skip_fetch:
        scripts.append(("code/build/get_ces_data.py", []))
    scripts.append(("code/build/clean_data.py", []))
    if not args.skip_llm:
        scripts.append(("code/build/enhance/apply_model.py", []))
    scripts += [
        ("code/build/aggregate_state_data.py", []),
        ("code/build/aggregate_sector_data.py", []),
        ("code/build/seasonal_adjustment.py", ["--mode", "all"]),
        ("code/explore/plot_industry_trends.py", []),
        ("code/explore/plot_data_quality.py", []),
        ("code/explore/plot_classification_metrics.py", []),
    ]
    if not args.skip_forecast:
        scripts.append(("code/analysis/forecasting_exercise.py", []))
    scripts.append(("code/analysis/generate_paper_figures.py", []))

    total_start = time.time()

    print("Starting WARN Data Pipeline...")
    print(f"Python Executable: {sys.executable}")

    for script, script_args in scripts:
        if not os.path.exists(os.path.join(PROJECT_ROOT, script)):
            print(f"Error: Script not found: {script}")
            sys.exit(1)

        if not run_script(script, script_args):
            print("\nPipeline stopped due to error.")
            sys.exit(1)

    total_duration = time.time() - total_start
    print(f"\n{'=' * 80}")
    print(f"Pipeline Completed Successfully in {total_duration:.2f}s")
    print(f"{'=' * 80}")


if __name__ == "__main__":
    main()
