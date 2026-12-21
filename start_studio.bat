@echo off
cd /d "%~dp0"
set PYTHONPATH=src;.
echo Starting Shorts Automation Studio v2 at http://127.0.0.1:8080 ...
start "" /b ".venv\Scripts\python.exe" -m shorts_studio.api.main
timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:8080"
