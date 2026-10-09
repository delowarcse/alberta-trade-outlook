@echo off
setlocal
rem pushd, not cd: it also works when the folder is on a network path.
pushd "%~dp0"
rem Read and print text as UTF-8 regardless of the Windows language settings.
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
  echo Run setup_windows.bat first.
  pause
  exit /b 1
)
rem Runs the whole analysis (about five minutes), then opens the dashboard window.
rem Data already in data\raw is reused; anything missing is downloaded.
".venv\Scripts\python.exe" src\run_all.py %*
if errorlevel 1 pause
