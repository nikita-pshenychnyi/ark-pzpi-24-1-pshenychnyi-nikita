@echo off
rem Runs the tests of the IoT client (uses the virtual environment of the server).
cd /d "%~dp0"
chcp 65001 >nul
..\server\.venv\Scripts\python -m pytest -v -p no:warnings -p no:cacheprovider tests
pause
