#!/bin/bash
# One-time set-up: creates a private Python environment in .venv and installs
# the exact package versions used for the reported results.
cd "$(dirname "$0")/.." || exit 1   # the project folder, one level up
PY=$(command -v python3.13 || command -v python3)
if [ -z "$PY" ] || ! "$PY" -c 'import sys; sys.exit(sys.version_info[:2] != (3, 13))'; then
  echo
  echo "Python 3.13 was not found. Install it from https://www.python.org/downloads/"
  echo "and run this file again."
  exit 1
fi
if [ ! -x .venv/bin/python ]; then
  "$PY" -m venv .venv || { echo; echo "Set-up failed: could not create .venv."; exit 1; }
fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt || { echo; echo "Set-up failed while installing packages."; exit 1; }
echo
echo "Set-up complete. Next: run_analysis_mac.command or open_dashboard_mac.command"
