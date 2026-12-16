@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0src"
set "PYTHONUTF8=1"
if not exist ".venv-studio\Scripts\python.exe" (
    echo Set up the studio environment first. See README.md
    exit /b 1
)
".venv-studio\Scripts\python.exe" -m ultrasonic %*
exit /b %errorlevel%
