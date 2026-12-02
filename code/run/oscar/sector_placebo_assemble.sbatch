#!/bin/bash
# Purpose: after sector_placebo_shards.sbatch finishes, assemble all origin checkpoints
# into real_forecasts.csv, placebo_preds.npz, placebo_accounting.json and placebo_summary.csv.
# Inputs: environment variables RUN_LABEL and ARGS (matching the shard array).
# Outputs: assembled files under output/tables/forecasts/<RUN_LABEL>/; logs/<job>_<id>.out/.err.
# Usage (from project root):
#   sbatch --dependency=afterok:<array_id> --export=ALL,RUN_LABEL=exp041_stage2b_placebo,ARGS="..." code/run/oscar/sector_placebo_assemble.sbatch
# Network and paid services: none.
#SBATCH --job-name=warn_sec_asm
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=logs/%x_%j.out
#SBATCH --error=logs/%x_%j.err
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"
[ -f AGENTS.md ] || { echo "Submit from the project root" >&2; exit 2; }
: "${RUN_LABEL:?Set RUN_LABEL}"; : "${ARGS:?Set ARGS}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 MPLBACKEND=Agg MPLCONFIGDIR="${TMPDIR:-/tmp}/warn-mpl"
echo "host $(hostname) job ${SLURM_JOB_ID:-none} commit $(git rev-parse --short HEAD)"
# shellcheck disable=SC2086
exec .venv/bin/python code/run/run_sector_placebos.py --run_label "$RUN_LABEL" --resume $ARGS
