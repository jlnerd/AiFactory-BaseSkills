#!/usr/bin/env python3
"""Load a report in a real browser and check every figure in light AND dark mode.

    python3 check_render.py reports/<slug>/report.md [--shots DIR] [--browser PATH]

Given a built ``.html`` page instead, checks that page (all but the Markdown markup).

Checks, for each mode: the report.md ``<picture>`` markup picks the right file;
every figure loads and is visible in the HTML export; the page starts in the
system's theme (or the one the docs site declares) and the button switches it; the
dark page is dark and the light one light; themed figures have a background of the
right kind (one that differs from the page's is a warning); Mermaid diagrams draw;
any audio player loads, is visible and sits above the first section; on a
phone-width screen nothing overflows, the button covers no text, and a tap enlarges
a figure and Escape closes it (a warning on pages ``render_html.py`` did not build). A built page is opened where it is, so files beside
it load.

Writes screenshots (default ``reviews/render/``). Passing is not enough: open
them and look. Needs ``playwright`` and ``markdown-it-py``.

Exit status: 0 passed, 1 failed, 2 could not run (report this as NOT RUN).
"""

from __future__ import annotations

import argparse
import base64
import mimetypes
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import url2pathname

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_html import render  # noqa: E402

MODES = ("dark", "light")

# Loaded state, visibility and top-left pixel of every image.
PROBE = """() => [...document.querySelectorAll('main img')].map((img, index) => {
  const out = {index, theme: img.className, visible: !!img.offsetParent,
               loaded: img.complete && img.naturalWidth > 0, color: null,
               name: img.alt.slice(0, 60)};
  if (out.loaded) {
    try {
      const c = document.createElement('canvas'); c.width = c.height = 4;
      const g = c.getContext('2d'); g.drawImage(img, 0, 0, img.naturalWidth, img.naturalHeight, 0, 0, img.naturalWidth, img.naturalHeight);
      const p = g.getImageData(2, 2, 1, 1).data;
      out.color = p[3] === 0 ? null : [p[0], p[1], p[2]];
    } catch (e) { out.tainted = img.currentSrc; }
  }
  return out;
})"""


# The same pixel of an image given as a data URI, which a canvas may always read.
PIXEL = """async src => {
  const img = new Image(); img.src = src; await img.decode();
  const c = document.createElement('canvas'); c.width = c.height = 4;
  const g = c.getContext('2d'); g.drawImage(img, 0, 0, 4, 4);
  const p = g.getImageData(2, 2, 1, 1).data;
  return p[3] === 0 ? null : [p[0], p[1], p[2]];
}"""


# Brightness (0-1) of the box fills in Mermaid flowcharts.
NODE_FILLS = """() => [...document.querySelectorAll('.mermaid .node rect, .mermaid .node polygon, .mermaid rect.actor')]
  .map(e => (getComputedStyle(e).fill.match(/[0-9.]+/g) || []).slice(0, 3).map(Number))
  .filter(c => c.length === 3).map(c => (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255)"""


# Whether the theme button can cover any text or image, at any scroll position.
OVERLAP = """() => {
  const button = document.querySelector('#theme');
  if (!button) return [];
  const b = button.getBoundingClientRect(), fixed = [button, button.parentElement]
    .some(e => ['fixed', 'sticky'].includes(getComputedStyle(e).position));
  // A fixed button stays put while the text scrolls up to `reach` pixels under it.
  const reach = fixed ? Math.max(0, document.documentElement.scrollHeight - innerHeight) : 0;
  const y = fixed ? scrollY : 0;
  const covered = r => r.width && r.height && r.left < b.right && r.right > b.left &&
    r.top + y - reach < b.bottom && r.bottom + y > b.top;
  const out = [], walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node; (node = walker.nextNode());) {
    const parent = node.parentElement;
    if (!node.textContent.trim() || button.contains(node) || parent.closest('script,style,dialog')) continue;
    const range = document.createRange(); range.selectNodeContents(node);
    if ([...range.getClientRects()].some(covered)) out.push(node.textContent.trim().slice(0, 40));
  }
  for (const img of document.querySelectorAll('main img'))
    if (covered(img.getBoundingClientRect())) out.push('image ' + img.alt.slice(0, 40));
  return out;
}"""


def _brightness(color) -> float:
    return (0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2]) / 255


def _file_color(page, url: str):
    """The pixel of a linked image: on a ``file://`` page it taints the canvas, so read the file."""
    path = Path(url2pathname(urlsplit(url).path))
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return page.evaluate(PIXEL, f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}")


def _expected_theme(appearance: str, mode: str) -> str:
    """The theme a first visit should open in, for a browser set to ``mode``."""
    if appearance in ("light", "dark", "force-light", "force-dark"):
        return appearance.removeprefix("force-")
    return mode


def _theme(page) -> str:
    return page.evaluate("document.documentElement.dataset.reportTheme")


def _set_theme(page, mode: str, errors: list[str]) -> bool:
    """Check the start theme and the button, and leave the page in ``mode`` if the site allows it."""
    appearance = page.evaluate("document.documentElement.dataset.appearance || 'auto'")
    start = _expected_theme(appearance, mode)
    if _theme(page) != start:
        errors.append(f"{mode}: the page does not start in {start} mode")
    if not appearance.startswith("force-"):
        if not page.locator("#theme").is_visible():
            errors.append(f"{mode}: the page has no light/dark button")
            return _theme(page) == mode
        before = _theme(page)
        page.click("#theme")
        switched = _theme(page)
        page.click("#theme")
        if switched == before or _theme(page) != before:
            errors.append(f"{mode}: the light/dark button does not switch the theme")
        if _theme(page) != mode:
            page.click("#theme")
    return _theme(page) == mode


def _check_phone(page, mode: str, shots: Path, errors: list[str], warnings: list[str]) -> None:
    page.set_viewport_size({"width": 375, "height": 800})
    width = page.evaluate("document.documentElement.scrollWidth")
    if width > 375:
        errors.append(f"{mode}: page is {width}px wide on a 375px screen")
    covered = page.evaluate(OVERLAP)
    if covered:
        errors.append(f"{mode}: the light/dark button covers '{covered[0]}' on a 375px screen")
    figures = page.locator("main img:visible:not(a img)")
    if not figures.count():
        return
    figures.first.click()
    try:
        page.wait_for_function("() => { const i = document.querySelector('dialog[open] img');"
                               " return i && i.complete && i.naturalWidth > 0 }", timeout=5_000)
    except Exception:
        # Only render_html.py's pages promise this; another builder's page may have no such view.
        ours = page.evaluate("'appearance' in document.documentElement.dataset")
        (errors if ours else warnings).append(f"{mode}: tapping a figure does not open it enlarged")
        return
    page.screenshot(path=shots / f"lightbox-{mode}.png")
    page.keyboard.press("Escape")
    if page.locator("dialog[open]").count():
        errors.append(f"{mode}: Escape does not close the enlarged figure")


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


def check(report: Path, shots: Path, browser_path: str | None,
          warnings: list[str] | None = None) -> list[str]:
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
    warnings = [] if warnings is None else warnings
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as playwright:
        exported = report
        if report.suffix != ".html":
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
            # 2. The HTML export. It starts in the reader's or the site's theme.
            page.goto(exported.as_uri(), wait_until="load")
            if not _set_theme(page, mode, errors):
                page.close()  # the site forbids this mode
                continue
            background = page.evaluate("getComputedStyle(document.body).backgroundColor")
            page_color = [int(float(v)) for v in re.findall(r"[\d.]+", background)[:3]]
            level = _brightness(page_color)
            if (mode == "dark" and level >= 0.2) or (mode == "light" and level <= 0.8):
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
            for image in shown:
                if image.get("tainted", "").startswith("file:"):
                    image["color"] = _file_color(page, image["tainted"])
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
                    color = image["color"]
                    value = None if color is None else _brightness(color)
                    if value is None or (mode == "dark" and value >= 0.2) or (mode == "light" and value <= 0.8):
                        errors.append(f"{label} has the wrong background (brightness {value})")
                    elif max(abs(a - b) for a, b in zip(color, page_color)) > 6:
                        warnings.append(f"{label} has a background that differs from the page's; "
                                        f"set figures.use_surfaces({mode}=...) to it and draw again")
                else:
                    errors.append(f"{label} has no light/dark pair")
            elements = page.locator("main img:visible, main .mermaid")
            for number in range(elements.count()):
                elements.nth(number).screenshot(path=shots / f"figure-{number + 1}-{mode}.png")
            page.screenshot(path=shots / f"page-{mode}.png", full_page=True)
            _check_phone(page, mode, shots, errors, warnings)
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
    warnings: list[str] = []
    try:
        errors = check(args.report, shots, args.browser, warnings)
    except ImportError as error:
        print(f"NOT RUN: {error}. Install playwright and markdown-it-py.")
        return 2
    except Exception as error:  # no browser, unreadable report, or a page that will not load
        print(f"NOT RUN: {str(error).splitlines()[0]}")
        return 2
    for message in warnings:
        print(f"WARNING {message}")
    for message in errors:
        print(f"ERROR   {message}")
    print(f"{len(errors)} error(s); screenshots in {shots}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
