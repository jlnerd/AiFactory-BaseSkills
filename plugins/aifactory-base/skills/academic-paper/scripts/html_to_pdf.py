#!/usr/bin/env python3
"""Print the built paper page to PDF (light theme, no podcast or buttons).

    python3 html_to_pdf.py paper/paper.html [-o paper/paper.pdf] [--paper A4|Letter]

Needs ``playwright`` with Chromium. This is a reading copy: venues that require
their own LaTeX template will not accept it.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("html", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--paper", choices=("A4", "Letter"), default="Letter")
    parser.add_argument("--browser", default=os.environ.get("CHROMIUM_PATH"))
    args = parser.parse_args()
    output = args.output or args.html.with_suffix(".pdf")
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=args.browser)
            tab = browser.new_page()
            tab.goto(args.html.resolve().as_uri(), wait_until="load")
            tab.emulate_media(media="print")
            tab.pdf(path=str(output), format=args.paper, print_background=True,
                    margin={side: "18mm" for side in ("top", "bottom", "left", "right")})
            browser.close()
    except Exception as error:  # no playwright, no browser, or a page that will not load
        print(f"NOT RUN: {str(error).splitlines()[0]}", file=sys.stderr)
        return 2
    pages = ""
    if shutil.which("pdfinfo"):
        info = subprocess.run(["pdfinfo", str(output)], capture_output=True, text=True).stdout
        pages = next((", " + line.split()[-1] + " pages" for line in info.splitlines()
                      if line.startswith("Pages:")), "")
    print(f"{output}{pages}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
