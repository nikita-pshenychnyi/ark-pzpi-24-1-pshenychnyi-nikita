@echo off
rem Recreates the empty database for a repeated demonstration (stop start.bat first).
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
..\server\.venv\Scripts\python fieldkit_deploy.py reset
pause
