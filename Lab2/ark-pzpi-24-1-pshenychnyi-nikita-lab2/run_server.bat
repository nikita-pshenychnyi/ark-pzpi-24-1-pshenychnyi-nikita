@echo off
rem Starts the FieldKit Return server with a clean database. Swagger UI: http://127.0.0.1:8000/docs
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
)
if exist fieldkit.db del fieldkit.db
start "" http://127.0.0.1:8000/docs
.venv\Scripts\python -m uvicorn app.main:app
