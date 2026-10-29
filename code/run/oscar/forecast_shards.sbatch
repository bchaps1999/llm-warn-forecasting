#!/bin/bash
# Purpose: Slurm array for run_forecasts.py origin shards: task t computes the per-origin checkpoints of origins
# t, t+N, ... (N = SHARDS) into output/tables/forecasts/<RUN_LABEL>/origins/ and skips assembly. All tasks must use the
# same committed code and arguments (the shared configuration.json is checked); assemble with forecast_assemble.sbatch.
# Inputs: environment variables RUN_LABEL, SHARDS and ARGS (the run_forecasts.py arguments other than --run_label and
# --origin-shard); the sources named by the source manifest in ARGS. Outputs: per-origin checkpoint JSON/CSV files;
# logs/<job name>_<array job>_<task>.out/.err.
# Usage (from the project root): mkdir -p logs &&
#   sbatch --array=1-54 --export=ALL,RUN_LABEL=exp036_full,SHARDS=54,ARGS="--historical --with-hat ..." code/run/oscar/forecast_shards.sbatch
# Network and paid services: none.
#SBATCH --job-name=warn_fc_shard
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=12G
#SBATCH --time=04:00:00
#SBATCH --output=logs/%x_%A_%a.out
#SBATCH --error=logs/%x_%A_%a.err
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"
[ -f AGENTS.md ] || { echo "Submit from the project root" >&2; exit 2; }
: "${RUN_LABEL:?Set RUN_LABEL}"; : "${SHARDS:?Set SHARDS}"; : "${ARGS:?Set ARGS}"
TASK="${SLURM_ARRAY_TASK_ID:?Submit as an array job}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR="${TMPDIR:-/tmp}/warn-mpl"
echo "host $(hostname) job ${SLURM_ARRAY_JOB_ID:-none}_${TASK} shard $TASK/$SHARDS commit $(git rev-parse --short HEAD)"
# shellcheck disable=SC2086
exec .venv/bin/python code/run/run_forecasts.py --run_label "$RUN_LABEL" --origin-shard "$TASK/$SHARDS" $ARGS
