# code/run/oscar/

Slurm templates for running the historical forecast comparisons on Brown's OSCAR cluster (EXP-036). The project copy lives at `~/warn` (a git clone at an exact commit) with untracked inputs under `/oscar/scratch/bchapuis/warn/data` symlinked into `data/raw` and `data/derived`; submit every job from the project root after `mkdir -p logs` (Slurm does not create it).

| File | Kind | Purpose | Called by |
|---|---|---|---|
| `setup_python_env.sh` | shell script (network: PyPI) | Build `.venv/` with `module load python/3.13.5-dz6t` from the pinned `requirements.txt`; print numpy/scipy/pandas versions | `bash code/run/oscar/setup_python_env.sh` |
| `forecast_shards.sbatch` | Slurm template | Array over origin shards of `run_forecasts.py --origin-shard t/SHARDS` (1 CPU, 12 GB, 4 h; one BLAS thread) | `sbatch --array=1-N --export=ALL,RUN_LABEL=...,SHARDS=N,ARGS="..."` |
| `forecast_assemble.sbatch` | Slurm template | Assembly pass (`--resume`), then `evaluate_forecasts.py` and `evaluate_component_forecasts.py` (1 CPU, 64 GB, 4 h) | `sbatch --dependency=afterok:<array> --export=ALL,RUN_LABEL=...,ARGS="..."` |
| `sector_placebo_shards.sbatch` | Slurm template | Array over origin shards of `run_sector_placebos.py --origin-shard t/SHARDS` (1 CPU, 12 GB, 2 h) | `sbatch --array=1-54 --export=ALL,RUN_LABEL=...,SHARDS=54,ARGS="..."` |
| `sector_placebo_assemble.sbatch` | Slurm template | Assembly pass (`--resume`) for EXP-041 Stage 2B sector placebo checkpoints and summary (1 CPU, 16 GB, 1 h) | `sbatch --dependency=afterok:<array> --export=ALL,RUN_LABEL=...,ARGS="..."` |

Paths in the source manifest are repository-relative, so no path localization is needed; `run_forecasts.py` re-checks every source SHA-256. Numerical libraries on Linux are not guaranteed bit-identical to the Mac: before the full run, a test-mode run on OSCAR is compared with the laptop pilot (`exp036_pilot_test`) and the differences are recorded. Pull back the run folder without `origins/` (checkpoints stay on OSCAR); `placebo_forecast_errors.csv.gz` is Git-ignored and recorded by hash.
