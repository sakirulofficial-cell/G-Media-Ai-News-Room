@echo off
REM Start the 24x7 news monitor (Windows). Keep this window open.
cd /d "%~dp0.."
python -m newsroom.worker
