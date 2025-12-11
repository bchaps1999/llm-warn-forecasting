import subprocess
import sys
import os
import time

def run_script(script_path, args=None):
    """Run a python script and check for errors."""
    cmd = [sys.executable, script_path]
    if args:
        cmd.extend(args)
    
    print(f"\n{'='*80}")
    print(f"Running: {script_path} {' '.join(args) if args else ''}")
    print(f"{'='*80}\n")
    
    start_time = time.time()
    try:
        result = subprocess.run(cmd, check=True, text=True)
        duration = time.time() - start_time
        print(f"\n✓ Success! ({duration:.2f}s)")
        return True
    except subprocess.CalledProcessError as e:
        print(f"\n✗ Error running {script_path}. Exit code: {e.returncode}")
        return False

def main():
    # Define the pipeline steps
    # Note: We skip code/analysis/forecasting_exercise.py as requested
    scripts = [
        # 1. Data Cleaning
        ("code/build/clean_data.py", []),
        
        # 1b. Data Enhancement (LLM Classification)
        ("code/build/enhance/apply_model.py", []),
        
        # 2. Aggregation
        ("code/build/aggregate_state_data.py", []),
        ("code/build/aggregate_sector_data.py", []),
        
        # 3. Seasonal Adjustment (Run for all series types)
        ("code/build/seasonal_adjustment.py", ["--mode", "all"]),
        
        # 4. Exploratory Plots
        ("code/explore/plot_industry_trends.py", []),
        ("code/explore/plot_data_quality.py", []),
        ("code/explore/plot_classification_metrics.py", []),
        
        # 4. Analysis
        ("code/analysis/dfm/visualize_state_factor.py", []),
        
        # 6. Model Comparison Plots (Plots existing forecast results)
        ("code/analysis/plot_model_comparison.py", [])
    ]
    
    total_start = time.time()
    
    print("Starting WARN Data Pipeline...")
    print(f"Python Executable: {sys.executable}")
    
    for script, args in scripts:
        if not os.path.exists(script):
            print(f"Error: Script not found: {script}")
            sys.exit(1)
            
        success = run_script(script, args)
        if not success:
            print("\nPipeline stopped due to error.")
            sys.exit(1)
            
    total_duration = time.time() - total_start
    print(f"\n{'='*80}")
    print(f"Pipeline Completed Successfully in {total_duration:.2f}s")
    print(f"{'='*80}")

if __name__ == "__main__":
    main()
