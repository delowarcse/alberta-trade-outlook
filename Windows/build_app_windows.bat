@echo off
setlocal
rem Work from the project folder, one level up. pushd, not cd: it also works on a network path.
pushd "%~dp0.."
rem Read and print text as UTF-8 regardless of the Windows language settings.
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
  echo Run setup_windows.bat first.
  pause
  exit /b 1
)
rem Builds dist\AlbertaTradeOutlook.exe, a single file that shows the dashboard
rem on any Windows PC without Python.
".venv\Scripts\python.exe" -m pip install pyinstaller==6.22.3 || goto :fail
".venv\Scripts\python.exe" packaging\build_desktop_app.py || goto :fail
echo.
echo Done. The app is dist\AlbertaTradeOutlook.exe
pause
exit /b 0
:fail
pause
exit /b 1
