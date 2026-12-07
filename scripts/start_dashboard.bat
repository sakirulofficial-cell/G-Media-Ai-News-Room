@echo off
REM Start the dashboard (Windows). Open http://localhost:8501 afterwards.
cd /d "%~dp0.."
python -m streamlit run app/main.py
