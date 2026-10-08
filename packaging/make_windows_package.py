"""Zip the project for a Windows PC.

Writes two archives into dist/:
  AlbertaTradeOutlook-Windows-full.zip       code, results and the raw data
  AlbertaTradeOutlook-Windows-code-only.zip  code and results; data is downloaded on first run

The archives hold the files git would track (so everything it ignores is left
out: the Python environment, build folders, caches and personal files), plus
data/raw in the full archive. Needs git on the machine that builds them.
"""
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOP = "AlbertaTradeOutlook"
SKIP_DIRS = {".vscode"}
ALREADY_COMPRESSED = {".zip", ".png", ".icns", ".ico"}


def project_files(with_data):
    listed = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                            cwd=ROOT, check=True, capture_output=True).stdout.decode("utf-8")
    for name in listed.split("\0"):
        if name and Path(name).parts[0] not in SKIP_DIRS and (ROOT / name).is_file():
            yield Path(name)
    if with_data:
        for path in (ROOT / "data" / "raw").rglob("*"):
            if path.is_file() and path.suffix != ".part":
                yield path.relative_to(ROOT)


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
