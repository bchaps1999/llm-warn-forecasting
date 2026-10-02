"""
Run the data build and exploratory-plot steps in order, stopping on the first error.

Steps (each a separate script run with the current interpreter):
  1. code/build/clean_warn_data.py
  1b. code/build/classify/apply_model.py  -- only with --with-llm (PAID OpenRouter calls)
  2. code/build/aggregate_state_data.py, code/build/aggregate_sector_data.py
  3. code/build/seasonal_adjust_series.py --mode all  (about 10 minutes)
  4. code/explore/plot_industry_trends.py, plot_data_quality.py,
     plot_classification_metrics.py, plot_state_factor.py
Does not run code/build/get_ces_data.py (BLS download), code/build/build_national_aggregate.py,
or the forecasting exercise (code/run/run_forecasts.py).

Inputs/outputs: those of the steps (see each script's docstring).
Network / cost: none by default; --with-llm makes paid OpenRouter API calls and
needs OPENROUTER_API_KEY in .env.

Usage: .venv/bin/python code/build/run_build.py [--with-llm]
"""

import sys, pathlib  # bootstrap: put code/lib on sys.path (see code/lib/project.py)
sys.path.insert(0, str(next(p / "code" / "lib" for p in pathlib.Path(__file__).resolve().parents
                            if (p / "code" / "lib" / "project.py").is_file())))

import argparse
import os
import subprocess
import time

import project


def run_script(script_path, args=None):
    """Run a python script and check for errors."""
    cmd = [sys.executable, str(script_path)]
    if args:
        cmd.extend(args)

    print(f"\n{'='*80}")
    print(f"Running: {script_path} {' '.join(args) if args else ''}")
    print(f"{'='*80}\n")

    start_time = time.time()
    try:
        subprocess.run(cmd, check=True, text=True, cwd=project.root())
        duration = time.time() - start_time
        print(f"\n✓ Success! ({duration:.2f}s)")
        return True
    except subprocess.CalledProcessError as e:
        print(f"\n✗ Error running {script_path}. Exit code: {e.returncode}")
        return False


def build_steps(with_llm=False):
    """Return the ordered list of (script path, args) to run."""
    code = project.path("code")
    steps = [
        # 1. Data Cleaning
        (code / "build" / "clean_warn_data.py", []),
    ]
    if with_llm:
        # 1b. Data Enhancement (LLM Classification) -- PAID OpenRouter calls
        steps.append((code / "build" / "classify" / "apply_model.py", []))
    steps += [
        # 2. Aggregation
        (code / "build" / "aggregate_state_data.py", []),
        (code / "build" / "aggregate_sector_data.py", []),
        # 3. Seasonal Adjustment (Run for all series types)
        (code / "build" / "seasonal_adjust_series.py", ["--mode", "all"]),
        # 4. Exploratory Plots
        (code / "explore" / "plot_industry_trends.py", []),
        (code / "explore" / "plot_data_quality.py", []),
        (code / "explore" / "plot_classification_metrics.py", []),
        (code / "explore" / "plot_state_factor.py", []),
    ]
    return steps


def main():
    parser = argparse.ArgumentParser(description="Run the WARN data build.")
    parser.add_argument(
        "--with-llm", action="store_true",
        help="Also run code/build/classify/apply_model.py (makes PAID OpenRouter API calls).",
    )
    args = parser.parse_args()

    total_start = time.time()

    print("Starting WARN Data Pipeline...")
    print(f"Python Executable: {sys.executable}")
    if not args.with_llm:
        print("Skipping LLM classification (apply_model.py); pass --with-llm to run it.")

    for script, script_args in build_steps(with_llm=args.with_llm):
        if not os.path.exists(script):
            print(f"Error: Script not found: {script}")
            sys.exit(1)

        success = run_script(script, script_args)
        if not success:
            print("\nPipeline stopped due to error.")
            sys.exit(1)

    total_duration = time.time() - total_start
    print(f"\n{'='*80}")
    print(f"Pipeline Completed Successfully in {total_duration:.2f}s")
    print(f"{'='*80}")


if __name__ == "__main__":
    main()
