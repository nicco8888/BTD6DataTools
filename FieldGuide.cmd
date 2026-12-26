@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo Run Build.cmd once to install the project dependencies.
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m btd6tools desktop %*
