@echo off
setlocal
rem pushd, not cd: it also works when the folder is on a network path.
pushd "%~dp0"
rem Read and print text as UTF-8 regardless of the Windows language settings.
set PYTHONUTF8=1
rem One-time set-up: creates a private Python environment in .venv and installs
rem the exact package versions used for the reported results.
where py >nul 2>nul && (set "PY=py -3.13") || (set "PY=python")
if not exist ".venv\Scripts\python.exe" (
  %PY% -m venv .venv || goto :fail
)
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :fail
echo.
echo Set-up complete. Next: run_analysis_windows.bat or open_dashboard_windows.bat
pause
exit /b 0
:fail
echo.
echo Set-up failed. Install Python 3.13 (64-bit) from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH", then run this file again.
pause
exit /b 1
