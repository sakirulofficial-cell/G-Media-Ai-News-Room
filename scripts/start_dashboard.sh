#!/usr/bin/env bash
# Start the dashboard (Mac/Linux). Open http://localhost:8501 afterwards.
cd "$(dirname "$0")/.." && exec python -m streamlit run app/main.py
