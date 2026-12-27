@echo off
rem Smoke test of the running deployment (start.bat must be running).
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
..\server\.venv\Scripts\python fieldkit_deploy.py check
pause
