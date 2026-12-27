@echo off
rem Starts the IoT client of the case in emulation mode (server must be running: ..\server\run_server.bat).
cd /d "%~dp0"
chcp 65001 >nul
if not exist ..\server\.venv\Scripts\python.exe (
    echo Спочатку один раз запустіть ..\server\run_server.bat
    pause
    exit /b
)
if exist config.json del config.json
set PYTHONIOENCODING=utf-8
..\server\.venv\Scripts\python seed_demo.py
..\server\.venv\Scripts\python main.py
pause
