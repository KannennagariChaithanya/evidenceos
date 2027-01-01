@echo off
REM EVIDENCEOS one-click launcher for Windows (cmd and old PowerShell safe).
REM Double-click this file, or run:  run_windows.bat
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %ERRORLEVEL%==0 (
  set "PY=py"
) else (
  where python >nul 2>nul
  if %ERRORLEVEL%==0 (
    set "PY=python"
  ) else (
    echo Python was not found.
    echo Install Python 3.10+ from https://www.python.org/downloads/
    echo IMPORTANT: tick "Add python.exe to PATH" in the installer, then run this file again.
    pause
    exit /b 1
  )
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  %PY% -m venv .venv
  if errorlevel 1 (
    echo Failed to create the virtual environment.
    pause
    exit /b 1
  )
)

echo Installing dependencies (first run can take a few minutes)...
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (
  echo Dependency installation failed. Check your internet connection and try again.
  pause
  exit /b 1
)

echo Seeding sample corpus...
.venv\Scripts\python.exe -m evidenceos.cli seed

echo Starting EVIDENCEOS API on http://localhost:8000 ...
start "EVIDENCEOS API" .venv\Scripts\python.exe -m evidenceos.cli serve

echo Waiting for the API...
timeout /t 4 /nobreak >nul

echo Starting EVIDENCEOS interface on http://localhost:8501 ...
echo Keep this window open. Press Ctrl+C to stop the interface.
.venv\Scripts\python.exe -m streamlit run frontend\streamlit_app.py

echo.
echo Interface stopped. Close the "EVIDENCEOS API" window to stop the backend.
pause
endlocal
