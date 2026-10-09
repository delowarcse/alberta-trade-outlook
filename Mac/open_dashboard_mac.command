#!/bin/bash
# Rebuilds the dashboard from the existing results and opens it in its own window.
cd "$(dirname "$0")/.." || exit 1   # the project folder, one level up
if [ ! -x .venv/bin/python ]; then
  echo "Run setup_mac.command first."
  exit 1
fi
.venv/bin/python src/make_dashboard.py "$@"
