# Running on a Windows PC

The files in this `Windows` folder are double-click helpers. Keep the folder
inside the project folder: they work on the project one level up.

## Only want to look at the dashboard?

Open `outputs\dashboard.html` in the project folder (double-click). It needs
nothing installed and no internet connection.

## Run the analysis

Nothing needs to be installed beforehand.

1. Double-click `setup_windows.bat`. It creates a private environment in
   `.venv` and installs the exact package versions used for the results. If
   Python 3.13 is not already on the PC, it first downloads a private copy into
   the project folder (`.python313`); nothing is installed on the PC itself and no
   administrator rights are needed. This needs an internet connection and
   takes a few minutes. Do it once.
2. Double-click one of:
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

- "Run setup_windows.bat first": set-up has not been run for this copy of the
  project.
- "Could not download Python": set-up could not reach the internet. Connect and
  run it again, or install Python 3.13 (64-bit) from
  https://www.python.org/downloads/ first. Other Python versions, including
  newer ones, are not used, because they change the Question 1 figures.
- "UNC paths are not supported" at the top of the window: the folder is on a
  network path. The message is harmless and the files still run.
- The dashboard window does not open: it uses Microsoft Edge WebView2, which is
  part of Windows 11 and current Windows 10. Install "WebView2 Runtime" from
  Microsoft, or open `outputs\dashboard.html` instead.
- Keep the folder path short (for example `C:\AlbertaTradeOutlook`) and avoid
  running it from inside the zip file; extract it first.
