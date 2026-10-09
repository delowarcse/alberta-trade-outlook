# Running on a Windows PC

## Only want to look at the dashboard?

Open `outputs\dashboard.html` (double-click). It needs nothing installed and no
internet connection.

## Run the analysis

1. Install Python 3.13 (64-bit) from https://www.python.org/downloads/ and tick
   "Add python.exe to PATH" in the installer.
2. Double-click `setup_windows.bat`. It creates a private environment in
   `.venv` and installs the exact package versions used for the results. This
   needs an internet connection and takes a few minutes. Do it once.
3. Double-click one of:
   - `run_analysis_windows.bat`: runs everything (about five minutes), rewrites
     the tables and attachment pages in `outputs`, then opens the dashboard in
     its own window.
   - `open_dashboard_windows.bat`: opens the dashboard from the existing
     results, in a few seconds.

If the package came with the `data\raw` folder, no data is downloaded. Without
it, the first run downloads about 345 MB.

## Make a Windows app for people without Python

Double-click `build_app_windows.bat` after set-up. It produces
`dist\AlbertaTradeOutlook.exe`, one file you can send to anyone. Windows will
warn that it is from an unknown publisher the first time; choose "More info"
then "Run anyway".

## If something goes wrong

- "Run setup_windows.bat first": set-up has not been run in this folder.
- "No suitable Python runtime found" or set-up fails at once: Python 3.13 is
  not installed. Other versions, including newer ones, are not used, because
  they change the Question 1 figures. Install 3.13 from the link above, or run
  `winget install Python.Python.3.13` in a Command Prompt.
- "UNC paths are not supported" at the top of the window: the folder is on a
  network path. The message is harmless and the files still run.
- The dashboard window does not open: it uses Microsoft Edge WebView2, which is
  part of Windows 11 and current Windows 10. Install "WebView2 Runtime" from
  Microsoft, or open `outputs\dashboard.html` instead.
- Keep the folder path short (for example `C:\AlbertaTradeOutlook`) and avoid
  running it from inside the zip file; extract it first.
