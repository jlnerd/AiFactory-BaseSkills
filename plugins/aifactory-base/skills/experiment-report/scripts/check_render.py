#!/usr/bin/env python3
"""Load a report in a real browser and check every figure in light AND dark mode.

    python3 check_render.py reports/<slug>/report.md [--shots DIR] [--browser PATH]

Given a built ``.html`` page instead, checks that page (all but the Markdown markup).

Checks, for each mode: the report.md ``<picture>`` markup picks the right file;
every figure loads and is visible in the HTML export; themed figures have a black
(dark) or white (light) background; the dark page is pitch black; the toggle
works; Mermaid diagrams draw; any audio player loads, is visible and sits above
the first section; nothing overflows a phone-width screen.

Writes screenshots (default ``reviews/render/``). Passing is not enough: open
them and look. Needs ``playwright`` and ``markdown-it-py``.

Exit status: 0 passed, 1 failed, 2 could not run (report this as NOT RUN).
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_html import render  # noqa: E402

MODES = ("dark", "light")

# Loaded state, visibility and top-left pixel brightness (0-1) of every image.
PROBE = """() => [...document.querySelectorAll('main img')].map((img, index) => {
  const out = {index, theme: img.className, visible: !!img.offsetParent,
               loaded: img.complete && img.naturalWidth > 0, brightness: null,
               name: img.alt.slice(0, 60)};
  if (out.loaded) {
    try {
      const c = document.createElement('canvas'); c.width = c.height = 4;
      const g = c.getContext('2d'); g.drawImage(img, 0, 0, img.naturalWidth, img.naturalHeight, 0, 0, img.naturalWidth, img.naturalHeight);
      const p = g.getImageData(2, 2, 1, 1).data;
      out.brightness = p[3] === 0 ? null : (0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2]) / 255;
    } catch (e) {}
  }
  return out;
})"""


# Brightness (0-1) of the box fills in Mermaid flowcharts.
NODE_FILLS = """() => [...document.querySelectorAll('.mermaid .node rect, .mermaid .node polygon, .mermaid rect.actor')]
  .map(e => (getComputedStyle(e).fill.match(/[0-9.]+/g) || []).slice(0, 3).map(Number))
  .filter(c => c.length === 3).map(c => (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255)"""


def _launch(playwright, path: str | None):
    """Playwright's own Chromium, else one named by --browser or found on PATH."""
    if path:
        return playwright.chromium.launch(executable_path=path)
    try:
        return playwright.chromium.launch()
    except Exception:
        for name in ("chromium", "chromium-browser", "google-chrome"):
            found = shutil.which(name)
            if found:
                return playwright.chromium.launch(executable_path=found)
        raise


def check(report: Path, shots: Path, browser_path: str | None) -> list[str]:
    from playwright.sync_api import sync_playwright

    report = report.resolve()
    source = report.read_text(encoding="utf-8")
    if report.suffix == ".html":
        pictures, page_html = [], source
        figures = len(re.findall(r'<img class="light"', source))
    else:
        pictures = re.findall(r"<picture>.*?</picture>", source, flags=re.S)
        page_html, figures = render(report), len(pictures)
    shots.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
        exported = Path(tmp, "report.html")
        exported.write_text(page_html, encoding="utf-8")
        markup = Path(tmp, "pictures.html")
        markup.write_text(f'<!doctype html><base href="{report.parent.as_uri()}/">' + "".join(pictures), encoding="utf-8")
        browser = _launch(playwright, browser_path)
        for mode in MODES:
            page = browser.new_page(viewport={"width": 900, "height": 900}, color_scheme=mode)
            # 1. The Markdown's own <picture> markup, as a viewer in this mode gets it.
            page.goto(markup.as_uri(), wait_until="load")
            chosen = page.evaluate("() => [...document.images].map(i => [i.currentSrc, i.naturalWidth])")
            for number, (source, width) in enumerate(chosen, 1):
                file_name = source.rsplit("/", 1)[-1]
                if not width:
                    errors.append(f"{mode}: figure {number} does not load from report.md ({file_name})")
                elif f"-{mode}." not in file_name:
                    errors.append(f"{mode}: figure {number} shows {file_name}")
            # 2. The HTML export. It starts dark; the button switches to light.
            page.goto(exported.as_uri(), wait_until="load")
            if page.evaluate("document.documentElement.dataset.reportTheme") != "dark":
                errors.append(f"{mode}: the page does not start in dark mode")
            if mode == "light":
                page.click("#theme")
                if page.evaluate("document.documentElement.dataset.reportTheme") != "light":
                    errors.append("the light/dark button does not switch the theme")
            background = page.evaluate("getComputedStyle(document.body).backgroundColor")
            if background != ("rgb(0, 0, 0)" if mode == "dark" else "rgb(255, 255, 255)"):
                errors.append(f"{mode}: page background is {background}")
            if page.locator(".mermaid").count():
                try:
                    page.wait_for_function(
                        "mode => [...document.querySelectorAll('.mermaid')]"
                        ".every(n => n.dataset.drawn === mode && n.querySelector('svg'))",
                        arg=mode, timeout=15_000)
                except Exception:
                    errors.append(f"{mode}: a Mermaid diagram did not render (script blocked or bad syntax)")
                fills = page.evaluate(NODE_FILLS)
                if any((value > 0.5) != (mode == "light") for value in fills):
                    errors.append(f"{mode}: a Mermaid diagram is drawn in the other mode's colours")
            players = page.locator("main audio")
            for number in range(players.count()):
                player = players.nth(number)
                try:
                    page.wait_for_function("i => document.querySelectorAll('main audio')[i].duration > 0",
                                           arg=number, timeout=15_000)
                except Exception:
                    errors.append(f"{mode}: the audio player does not load its file")
                if not player.is_visible():
                    errors.append(f"{mode}: the audio player is not visible")
                if player.evaluate("a => { const h = document.querySelector('main h2');"
                                   " return !!h && !!(h.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_FOLLOWING) }"):
                    errors.append(f"{mode}: the audio player is below the first section")
                else:
                    page.screenshot(path=shots / f"top-{mode}.png")
            images = page.evaluate(PROBE)
            shown = [image for image in images if image["visible"]]
            themed = [image for image in shown if image["theme"]]
            if len(themed) != figures:
                errors.append(f"{mode}: {len(themed)} of {figures} figures are visible")
            for image in shown:
                label = f"{mode}: image '{image['name']}'"
                if not image["loaded"]:
                    errors.append(f"{label} did not load")
                elif image["theme"]:
                    if image["theme"] != mode:
                        errors.append(f"{label} is the {image['theme']} version")
                    value = image["brightness"]
                    if value is None or (mode == "dark" and value > 0.02) or (mode == "light" and value < 0.9):
                        errors.append(f"{label} has the wrong background (brightness {value})")
                else:
                    errors.append(f"{label} has no light/dark pair")
            elements = page.locator("main img:visible, main .mermaid")
            for number in range(elements.count()):
                elements.nth(number).screenshot(path=shots / f"figure-{number + 1}-{mode}.png")
            page.screenshot(path=shots / f"page-{mode}.png", full_page=True)
            page.set_viewport_size({"width": 375, "height": 800})
            width = page.evaluate("document.documentElement.scrollWidth")
            if width > 375:
                errors.append(f"{mode}: page is {width}px wide on a 375px screen")
            page.close()
        browser.close()
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("report", type=Path)
    parser.add_argument("--shots", type=Path, help="screenshot folder (default: reviews/render)")
    parser.add_argument("--browser", default=os.environ.get("CHROMIUM_PATH"), help="Chromium executable")
    args = parser.parse_args()
    shots = args.shots or args.report.parent / "reviews" / "render"
    try:
        errors = check(args.report, shots, args.browser)
    except ImportError as error:
        print(f"NOT RUN: {error}. Install playwright and markdown-it-py.")
        return 2
    except Exception as error:  # no browser, unreadable report, or a page that will not load
        print(f"NOT RUN: {str(error).splitlines()[0]}")
        return 2
    for message in errors:
        print(f"ERROR   {message}")
    print(f"{len(errors)} error(s); screenshots in {shots}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
