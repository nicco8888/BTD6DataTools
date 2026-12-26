@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run Build.cmd once to set up Python and create a baseline.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m btd6tools updates --refresh %*
set "result=%errorlevel%"
if "%result%"=="2" echo Unsupported game model or invalid command. Check the output above.
if "%result%"=="1" echo Update check failed. Check the output above.
pause
exit /b %result%
