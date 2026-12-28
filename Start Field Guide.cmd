@echo off
setlocal
cd /d "%~dp0"
set "ROOT=%LOCALAPPDATA%\BTD6DataTools\Snapshots"
if not exist ".venv\Scripts\python.exe" (
    echo Setting up Field Guide. Python 3.10 or newer is required.
    py -3 -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -c "import sys; assert sys.version_info >= (3,10); import UnityPy; from PIL import features; assert features.check('webp')" >nul 2>&1
if errorlevel 1 (
    echo Installing Python dependencies from PyPI...
    ".venv\Scripts\python.exe" -m pip install "UnityPy==1.25.4" "Pillow>=9.1"
    if errorlevel 1 goto failed
)
rem Skip the initial extraction when a usable snapshot is already present.
".venv\Scripts\python.exe" -c "import json,sys;from pathlib import Path; p=Path(sys.argv[1]);sys.exit(not any((f.parent/'web'/'Mechanics.json').is_file() and json.loads(f.read_bytes()).get('metadata',{}).get('status')=='decoded' for f in p.glob('20*/manifest.json')))" "%ROOT%" >nul 2>&1
if errorlevel 1 (
    echo Building your local game reference. This may take several minutes.
    ".venv\Scripts\python.exe" -m btd6tools build --root "%ROOT%" %*
    if errorlevel 1 goto failed
)
start "" ".venv\Scripts\pythonw.exe" -m btd6tools desktop --root "%ROOT%"
exit /b 0
:failed
echo.
echo Field Guide setup could not finish. Read the error above.
echo Install Python 3.10+ with the Windows py launcher and ensure Steam BTD6 is installed.
echo If Steam detection failed, drag the BTD6 game folder onto this script.
echo A new unsupported game model may require a Field Guide update.
pause
exit /b 1
