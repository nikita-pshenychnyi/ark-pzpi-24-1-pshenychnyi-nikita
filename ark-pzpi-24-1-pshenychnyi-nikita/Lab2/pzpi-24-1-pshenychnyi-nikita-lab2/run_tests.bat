@echo off
rem Runs the functional tests of the server.
cd /d "%~dp0"
.venv\Scripts\python -m pytest -v -p no:warnings
pause
