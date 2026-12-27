@echo off
rem Stops the PostgreSQL cluster of the deployment.
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
..\server\.venv\Scripts\python fieldkit_deploy.py stop
pause
