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
rem Rebuilds the dashboard from the existing results and opens it in its own window.
".venv\Scripts\python.exe" src\make_dashboard.py %*
if errorlevel 1 pause
