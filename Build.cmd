@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3 -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -c "import UnityPy; from PIL import features; assert features.check('webp')" >nul 2>&1
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install "UnityPy==1.25.4" "Pillow>=9.1"
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m btd6tools build %*
if errorlevel 1 goto failed
echo Done. The output locations are printed above.
pause
exit /b 0
:failed
echo Build incomplete. Check the messages above. Python 3.10+ with the py launcher is required.
pause
exit /b 1
