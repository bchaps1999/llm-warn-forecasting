#!/bin/bash
# Purpose: build the project virtual environment on OSCAR from the pinned requirements.txt with the cluster's
# Python 3.13 module, then print the installed versions of the numerical packages.
# Inputs: requirements.txt at the project root. Outputs: .venv/ at the project root.
# Usage (from the project root on an OSCAR login node): bash code/run/oscar/setup_python_env.sh 2>&1 | tee logs/setup_python_env.log
# Network: PyPI downloads (no API keys, no paid services).
set -euo pipefail
[ -f AGENTS.md ] || { echo "Run from the project root" >&2; exit 2; }
module load python/3.13.5-dz6t
python3 -m venv .venv
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements.txt
.venv/bin/python -c "import sys, numpy, scipy, pandas; print(sys.version); print('numpy', numpy.__version__, 'scipy', scipy.__version__, 'pandas', pandas.__version__)"
