#!/bin/bash
# Purpose: after the forecast_shards.sbatch array, assemble the forecast outputs from the checkpoints (run_forecasts.py
# --resume with the same arguments; no origin is refitted when every checkpoint exists), then run evaluate_forecasts.py
# and evaluate_component_forecasts.py on the run.
# Inputs: environment variables RUN_LABEL and ARGS (as for the shards). Outputs: forecast_errors.csv,
# placebo_forecast_errors.csv.gz, alignment.json, placebo_accounting.csv, evaluation.csv, component_*.csv and
# absolute_rmspe.csv under output/tables/forecasts/<RUN_LABEL>/; logs/<job name>_<job>.out/.err.
# Usage (from the project root): sbatch --dependency=afterok:<array job> --export=ALL,RUN_LABEL=exp036_full,ARGS="..." code/run/oscar/forecast_assemble.sbatch
# Network and paid services: none.
#SBATCH --job-name=warn_fc_assemble
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=64G
#SBATCH --time=04:00:00
#SBATCH --output=logs/%x_%j.out
#SBATCH --error=logs/%x_%j.err
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"
[ -f AGENTS.md ] || { echo "Submit from the project root" >&2; exit 2; }
: "${RUN_LABEL:?Set RUN_LABEL}"; : "${ARGS:?Set ARGS}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR="${TMPDIR:-/tmp}/warn-mpl"
echo "host $(hostname) job ${SLURM_JOB_ID:-none} commit $(git rev-parse --short HEAD)"
# shellcheck disable=SC2086
.venv/bin/python code/run/run_forecasts.py --run_label "$RUN_LABEL" --resume $ARGS
.venv/bin/python code/run/evaluate_forecasts.py --run_label "$RUN_LABEL"
.venv/bin/python code/run/evaluate_component_forecasts.py --run_label "$RUN_LABEL"
