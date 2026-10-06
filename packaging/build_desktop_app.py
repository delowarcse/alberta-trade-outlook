"""Package the dashboard as a desktop app that runs without Python.

PyInstaller does not cross-compile, so run this on the system you are building
for. Only the build machine needs Python; the people who receive the app do not.

  macOS    python packaging/build_desktop_app.py
           -> dist/Alberta Trade Outlook.app and dist/Alberta-Trade-Outlook-macOS.zip
  Windows  python packaging\\build_desktop_app.py
           -> dist\\AlbertaTradeOutlook.exe

Build machine set-up: pip install pywebview==6.2.1 pyinstaller==6.22.3
The app shows the current outputs/dashboard.html; rebuild it after re-running
the analysis.
"""
import os
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "outputs" / "dashboard.html"
VIEWER = ROOT / "src" / "dashboard_app.py"
DIST, WORK = ROOT / "dist", ROOT / "build"
NAME = "Alberta Trade Outlook"


def main():
    if not PAGE.exists():
        sys.exit("outputs/dashboard.html is missing; build it first with "
                 "'python src/make_dashboard.py --no-window'.")
    system = platform.system()
    windows = system == "Windows"
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
               "--name", "AlbertaTradeOutlook" if windows else NAME,
               "--add-data", "{}{}.".format(PAGE, ";" if os.name == "nt" else ":"),
               "--distpath", str(DIST), "--workpath", str(WORK), "--specpath", str(WORK)]
    icon = ROOT / "packaging" / ("icon.ico" if windows else "icon.icns")
    if icon.exists():
        command += ["--icon", str(icon)]
    if windows:
        command.append("--onefile")          # one .exe to hand over
    if system == "Darwin":
        command += ["--osx-bundle-identifier", "ca.alberta-trade-outlook.viewer"]
    subprocess.run(command + [str(VIEWER)], check=True)

    if system == "Darwin":
        app = DIST / (NAME + ".app")
        archive = DIST / "Alberta-Trade-Outlook-macOS.zip"
        # ditto keeps the bundle's symbolic links and permissions intact.
        subprocess.run(["ditto", "-c", "-k", "--keepParent", str(app), str(archive)], check=True)
        print("Built {} and {} ({} build)".format(app.name, archive.name, platform.machine()))
    elif windows:
        print("Built {}".format(DIST / "AlbertaTradeOutlook.exe"))


if __name__ == "__main__":
    main()
