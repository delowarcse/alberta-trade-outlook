"""Give the dashboard window the project's own Dock icon on macOS.

A script started with Python otherwise shows Python's rocket icon. The packaged
app does not need this: its icon is built in.
"""
import sys
from pathlib import Path

ICON = Path(__file__).resolve().parents[1] / "packaging" / "icon.png"


def apply():
    if sys.platform != "darwin" or getattr(sys, "frozen", False) or not ICON.exists():
        return
    try:
        from AppKit import NSApplication, NSImage
        image = NSImage.alloc().initWithContentsOfFile_(str(ICON))
        if image is not None:
            NSApplication.sharedApplication().setApplicationIconImage_(image)
    except Exception:      # cosmetic only; never stop the dashboard over it
        pass
