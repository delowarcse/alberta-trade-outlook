"""Zip the project for a Windows PC.

Writes two archives into dist/:
  AlbertaTradeOutlook-Windows-full.zip       code, results and the raw data
  AlbertaTradeOutlook-Windows-code-only.zip  code and results; data is downloaded on first run

Left out on purpose: the Python environment (.venv, rebuilt by setup_windows.bat),
build folders, caches, and personal files that are not needed to run the analysis.
"""
import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOP = "AlbertaTradeOutlook"
SKIP_DIRS = {".venv", "build", "dist", "memory", "__pycache__", ".git", ".vscode", ".claude"}
SKIP_FILES = {"CLAUDE.md", ".DS_Store", "JD_Trade_Data_Scientist.md",
              "Written Assessment Trade Data Scientist Recruitment.pdf"}
ALREADY_COMPRESSED = {".zip", ".png", ".icns", ".ico"}


def project_files(with_data):
    for folder, subfolders, names in os.walk(ROOT):
        subfolders[:] = [d for d in subfolders if d not in SKIP_DIRS]
        rel = Path(folder).relative_to(ROOT)
        if rel.parts[:2] == ("data", "processed"):
            continue
        if rel.parts[:2] == ("data", "raw") and not with_data:
            continue
        for name in names:
            if name not in SKIP_FILES and not name.endswith((".pyc", ".part")):
                yield rel / name


def main():
    (ROOT / "dist").mkdir(exist_ok=True)
    for label, with_data in (("code-only", False), ("full", True)):
        out = ROOT / "dist" / "{}-Windows-{}.zip".format(TOP, label)
        with zipfile.ZipFile(out, "w") as z:
            files = sorted(project_files(with_data))
            for f in files:
                method = zipfile.ZIP_STORED if f.suffix in ALREADY_COMPRESSED else zipfile.ZIP_DEFLATED
                z.write(ROOT / f, str(Path(TOP) / f), compress_type=method)
        print("{}: {} files, {:.1f} MB".format(out.name, len(files), out.stat().st_size / 1e6))


if __name__ == "__main__":
    main()
