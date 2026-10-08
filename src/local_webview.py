"""Let the dashboard window open when Python's packages sit on a network drive.

On Windows the window is drawn through .NET, which refuses to load code from a
network location (a redirected home folder, a mapped drive or a \\\\server path).
pywebview then stops with "Failed to resolve Python.Runtime.Loader.Initialize".
When that is the set-up, the two packages involved are copied once to the local
temporary folder and imported from there. Everywhere else this does nothing.
"""
import importlib.metadata
import importlib.util
import os
import shutil
import sys
import tempfile
from pathlib import Path

PACKAGES = {"webview": "pywebview", "pythonnet": "pythonnet"}   # import name: pip name
CACHE_NAME = "alberta-trade-outlook-window"
DRIVE_REMOTE = 4


def on_network(path):
    import ctypes
    drive = os.path.splitdrive(str(path))[0]
    return ctypes.windll.kernel32.GetDriveTypeW(drive + "\\") == DRIVE_REMOTE


def prepare():
    if sys.platform != "win32" or getattr(sys, "frozen", False):
        return
    try:
        sources = {}
        for name in PACKAGES:
            spec = importlib.util.find_spec(name)
            if spec is None or not spec.submodule_search_locations:
                return
            sources[name] = Path(list(spec.submodule_search_locations)[0])
        if not any(on_network(p) for p in sources.values()):
            return
        versions = "-".join(importlib.metadata.version(PACKAGES[n]) for n in PACKAGES)
        cache = Path(tempfile.gettempdir()) / CACHE_NAME / versions
        if on_network(cache):
            return
        if not cache.exists():
            partial = cache.with_name("{}.{}.partial".format(cache.name, os.getpid()))
            for name, source in sources.items():
                shutil.copytree(source, partial / name,
                                ignore=shutil.ignore_patterns("__pycache__"))
            partial.rename(cache)
        sys.path.insert(0, str(cache))
    except Exception:      # fall back to the normal import and its own message
        pass
