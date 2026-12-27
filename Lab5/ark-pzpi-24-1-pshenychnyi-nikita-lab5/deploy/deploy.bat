@echo off
rem One-time deployment: Python environment, PostgreSQL cluster, secrets, TLS certificate, IoT config.
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
if not exist ..\server\.venv\Scripts\python.exe (
    py -3.12 -m venv ..\server\.venv
)
..\server\.venv\Scripts\python -m pip install -q -r ..\server\requirements.txt
..\server\.venv\Scripts\python fieldkit_deploy.py setup
pause
