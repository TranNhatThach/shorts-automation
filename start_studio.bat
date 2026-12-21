@echo off
cd /d "%~dp0"
echo Starting Shorts Automation Studio at http://127.0.0.1:8080 ...
start "" "http://127.0.0.1:8080"
".venv\Scripts\python.exe" studio_app.py
pause
