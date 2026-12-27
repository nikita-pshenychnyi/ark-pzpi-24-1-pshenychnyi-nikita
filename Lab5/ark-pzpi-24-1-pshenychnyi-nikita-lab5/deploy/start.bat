@echo off
rem Starts PostgreSQL and the HTTPS server (https://127.0.0.1:8443/docs). Close the window to stop the server.
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
..\server\.venv\Scripts\python fieldkit_deploy.py start
pause
