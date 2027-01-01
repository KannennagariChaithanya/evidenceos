#!/usr/bin/env bash
# EVIDENCEOS one-click launcher for Linux / macOS: ./run_linux.sh
set -e
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 was not found. Install Python 3.10+ and run this script again."
  exit 1
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
fi

echo "Installing dependencies (first run can take a few minutes)..."
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

echo "Seeding sample corpus..."
.venv/bin/python -m evidenceos.cli seed

echo "Starting EVIDENCEOS API on http://localhost:8000 ..."
.venv/bin/python -m evidenceos.cli serve &
API_PID=$!
trap 'kill $API_PID 2>/dev/null || true' EXIT INT TERM
sleep 3

echo "Starting EVIDENCEOS interface on http://localhost:8501 ..."
echo "Press Ctrl+C to stop both."
.venv/bin/python -m streamlit run frontend/streamlit_app.py
