@echo off
rem IoT client connected to the deployed HTTPS server (start.bat must be running).
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
..\server\.venv\Scripts\python fieldkit_deploy.py iot
cd ..\iot
..\server\.venv\Scripts\python seed_demo.py
..\server\.venv\Scripts\python main.py
pause
