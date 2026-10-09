@echo off
setlocal
rem Work from the project folder, one level up. pushd, not cd: it also works on a network path.
pushd "%~dp0.."
rem Read and print text as UTF-8 regardless of the Windows language settings.
set PYTHONUTF8=1
rem One-time set-up: creates a private Python environment in .venv and installs
rem the exact package versions used for the reported results. If Python 3.13 is
rem not on this PC, a private copy is downloaded into this folder (.python313);
rem nothing is installed on the PC itself and no administrator rights are needed.
set "PYVER=3.13.14"
set "PYEXE="
if exist ".venv\Scripts\python.exe" goto :packages

for /f "delims=" %%i in ('py -3.13 -c "import sys; print(sys.executable)" 2^>nul') do set "PYEXE=%%i"
if not defined PYEXE if exist ".python313\tools\python.exe" set "PYEXE=.python313\tools\python.exe"
if defined PYEXE goto :venv

echo Python 3.13 was not found on this PC.
echo Downloading a private copy (about 20 MB) into this folder ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol='Tls12'; $zip=Join-Path $env:TEMP 'python-%PYVER%.zip'; Invoke-WebRequest 'https://api.nuget.org/v3-flatcontainer/python/%PYVER%/python.%PYVER%.nupkg' -OutFile $zip; Expand-Archive $zip '.python313' -Force; Remove-Item $zip" || goto :nopython
if not exist ".python313\tools\python.exe" goto :nopython
set "PYEXE=.python313\tools\python.exe"

:venv
echo Using Python at %PYEXE%
"%PYEXE%" -m venv .venv || goto :fail

:packages
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :fail
echo.
echo Set-up complete. Next: run_analysis_windows.bat or open_dashboard_windows.bat
pause
exit /b 0

:nopython
echo.
echo Could not download Python. Check the internet connection, or install
echo Python 3.13 (64-bit) from https://www.python.org/downloads/ and run this
echo file again.
pause
exit /b 1

:fail
echo.
echo Set-up failed while creating the environment or installing packages.
echo Check the internet connection and run this file again.
pause
exit /b 1
