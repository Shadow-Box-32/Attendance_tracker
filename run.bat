@echo off
cd /d "%~dp0"
if not exist .venv py -m venv .venv || goto fail
.venv\Scripts\python -m pip install -q -r requirements.txt || goto fail
start "" http://127.0.0.1:5000
.venv\Scripts\python app.py
:fail
pause
