"""Run the whole analysis: download inputs, answer both questions, render the
attachments, the one-page reports and the dashboard.

The last step opens the dashboard in its own desktop window; the script ends
when that window is closed.

Usage:  python src/run_all.py [--skip-download] [--no-window]
"""
import sys
import warnings

import download_data
import make_attachments
import make_dashboard
import make_reports
import q1_model
import q1_observed
import q2_exposure


def main(skip_download=False, window=True):
    warnings.filterwarnings("ignore", category=FutureWarning)
    steps = [
        ("Download raw data", None if skip_download else download_data.main),
        ("Question 1 - observed Alberta exports", q1_observed.main),
        ("Question 1 - model and export potential", q1_model.main),
        ("Question 2 - Section 338 exposure", q2_exposure.main),
        ("Attachments", make_attachments.main),
        ("Reports and submission files", make_reports.main),
        ("Dashboard", lambda: make_dashboard.main(window=window)),
    ]
    for title, step in steps:
        if step is None:
            continue
        print("\n=== {} ===".format(title))
        step()


if __name__ == "__main__":
    main(skip_download="--skip-download" in sys.argv, window="--no-window" not in sys.argv)
