# Running on a Mac

The files in this `Mac` folder are double-click helpers. Keep the folder inside
the project folder: they work on the project one level up.

## Only want to look at the dashboard?

Open `outputs/dashboard.html` in the project folder (double-click). It needs
nothing installed and no internet connection.

## Run the analysis

1. Install Python 3.13 from https://www.python.org/downloads/.
2. Double-click `setup_mac.command`. It creates a private environment in
   `.venv` and installs the exact package versions used for the results. This
   needs an internet connection and takes a few minutes. Do it once.
3. Double-click one of:
   - `run_analysis_mac.command`: runs everything (about five minutes), rewrites
     the tables and attachment pages in `outputs`, then opens the dashboard in
     its own window.
   - `open_dashboard_mac.command`: opens the dashboard from the existing
     results, in a few seconds.

Each file opens a Terminal window that shows progress. Without the `data/raw`
folder, the first run downloads about 345 MB.

## Make a Mac app for people without Python

Double-click `build_app_mac.command` after set-up. It produces
`dist/Alberta Trade Outlook.app` and a zip of it to send.

## If something goes wrong

- macOS says the file "cannot be opened because it is from an unidentified
  developer": right-click the file, choose Open, then Open again. This is asked
  once per file, because the files were downloaded from the internet.
- "permission denied" or the file opens in a text editor: the download lost the
  file's run permission. Open Terminal, drag the project folder onto it after
  typing `cd `, press Return, then run `chmod +x Mac/*.command`.
- "Python 3.13 was not found": install it from the link above. Other Python
  versions are refused on purpose, because they change the Question 1 figures.
- "Run setup_mac.command first": set-up has not been run for this copy of the
  project.
