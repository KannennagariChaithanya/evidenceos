#!/usr/bin/env bash
set -e
cd /app
# Seed sample corpus on first boot (idempotent: hash dedupe)
python -m evidenceos.cli seed || true
# API in background, Streamlit in foreground on the Space port
uvicorn evidenceos.api:app --host 127.0.0.1 --port 8000 &
exec streamlit run frontend/streamlit_app.py \
  --server.port "${PORT:-7860}" --server.address 0.0.0.0 \
  --browser.gatherUsageStats false
