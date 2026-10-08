"""Stand-alone viewer for the dashboard.

This is the program inside the packaged desktop app (see
packaging/build_desktop_app.py). It only shows the finished page
outputs/dashboard.html in a window, so the person running it needs neither
Python nor the data.

Usage (from source):  python src/dashboard_app.py [--self-test]
"""
import sys
import time
from pathlib import Path

import local_webview

local_webview.prepare()   # must run before pywebview is imported
import webview

import app_icon

TITLE = "Alberta Trade Outlook"


def page_path():
    """The bundled copy when packaged, else the project's output file."""
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        return Path(bundle) / "dashboard.html"
    return Path(__file__).resolve().parents[1] / "outputs" / "dashboard.html"


def main():
    # The page is passed as a string; it is about 0.5 MB, well inside the 2 MB
    # limit that Windows' WebView2 sets for pages loaded this way.
    html = page_path().read_text(encoding="utf-8")
    window = webview.create_window(TITLE, html=html, width=1360, height=900,
                                   min_size=(420, 560), text_select=True)

    def self_test():
        time.sleep(5)
        print(window.evaluate_js(
            "JSON.stringify({flows: document.querySelectorAll('.flow').length,"
            " errors: window.__errors || []})"))
        window.destroy()

    app_icon.apply()
    webview.start(self_test if "--self-test" in sys.argv else None)


if __name__ == "__main__":
    main()
