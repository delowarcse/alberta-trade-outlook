#!/bin/bash
# Runs the whole analysis (about five minutes), then opens the dashboard window.
# Data already in data/raw is reused; anything missing is downloaded.
cd "$(dirname "$0")/.." || exit 1   # the project folder, one level up
if [ ! -x .venv/bin/python ]; then
  echo "Run setup_mac.command first."
  exit 1
fi
.venv/bin/python src/run_all.py "$@"
