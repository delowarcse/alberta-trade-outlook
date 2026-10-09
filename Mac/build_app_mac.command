#!/bin/bash
# Builds "dist/Alberta Trade Outlook.app" and a zip of it: the dashboard as an
# app that runs on a Mac without Python.
cd "$(dirname "$0")/.." || exit 1   # the project folder, one level up
if [ ! -x .venv/bin/python ]; then
  echo "Run setup_mac.command first."
  exit 1
fi
.venv/bin/python -m pip install pyinstaller==6.22.3 || exit 1
.venv/bin/python packaging/build_desktop_app.py || exit 1
echo
echo "Done. The app and its zip are in the dist folder."
