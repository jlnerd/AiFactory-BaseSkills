#!/usr/bin/env python3
"""Render report.md to one self-contained HTML page with light and dark themes.

    python3 render_html.py reports/<slug>/report.md [-o report.html]

Needs ``markdown-it-py``. The page follows the OS theme and has a toggle that
also swaps the figures. Local figures are inlined. Mermaid diagrams, if any,
load a version-pinned script from jsDelivr (the only network use).
"""

from __future__ import annotations

import argparse
import base64
import html
import mimetypes
import re
import sys
from pathlib import Path

MERMAID = "https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.min.js"

_DARK = """--bg:#0d1117;--ink:#efefef;--muted:#9c9c9c;--line:#303030;--soft:#161b22;--link:#6cb0ff;color-scheme:dark"""
CSS = f"""
:root{{--bg:#fff;--ink:#191919;--muted:#666;--line:#e3e3e3;--soft:#f6f7f8;--link:#1b64be;color-scheme:light}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{_DARK}}}}}
:root[data-theme=dark]{{{_DARK}}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:46rem;margin:0 auto;padding:3rem 16px 5rem}}
h1,h2,h3{{line-height:1.25;margin:2em 0 .6em}} h1{{margin-top:0}} h2{{border-bottom:1px solid var(--line);padding-bottom:.25em}}
a{{color:var(--link)}} img{{max-width:100%;height:auto}}
.table{{overflow-x:auto}} table{{border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:.92em}}
th,td{{border-bottom:1px solid var(--line);padding:.35em .7em;text-align:left}}
pre{{background:var(--soft);padding:12px;border-radius:6px;overflow-x:auto}} code{{font-size:.9em}}
blockquote{{margin:1em 0;padding:.2em 1em;border-left:3px solid var(--line);color:var(--muted)}}
button{{position:fixed;top:10px;right:10px;background:var(--soft);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:4px 10px;cursor:pointer}}
img.dark{{display:none}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]) img.dark{{display:inline}} :root:not([data-theme=light]) img.light{{display:none}}}}
:root[data-theme=dark] img.dark{{display:inline}} :root[data-theme=dark] img.light{{display:none}}
@media print{{button{{display:none}}}}
"""

TOGGLE = """
<button type="button" onclick="(function(r){var d=r.dataset.theme?r.dataset.theme==='dark':matchMedia('(prefers-color-scheme: dark)').matches;r.dataset.theme=d?'light':'dark'})(document.documentElement)">Light / dark</button>
"""


def _data_uri(base: Path, target: str) -> str:
    """Inline a local image; refuse paths outside the report's folder."""
    if re.match(r"(https?|data):", target):
        return target
    path = (base / target).resolve()
    if not path.is_relative_to(base.resolve()):
        raise ValueError(f"image outside the report folder: {target}")
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def render(source: Path) -> str:
    from markdown_it import MarkdownIt

    text = source.read_text(encoding="utf-8")
    body = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"]).render(text)

    def themed(match: re.Match) -> str:
        block = match[0]
        dark = re.search(r'<source[^>]*srcset="([^"]+)"', block)
        light = re.search(r'<img[^>]*\bsrc="([^"]+)"', block)
        alt = re.search(r'<img[^>]*\balt="([^"]*)"', block)
        if not (dark and light):
            return block
        label = alt[1] if alt else ""
        return (f'<img class="light" alt="{label}" src="{light[1]}">'
                f'<img class="dark" alt="{label}" src="{dark[1]}">')

    body = re.sub(r"<picture>.*?</picture>", themed, body, flags=re.S)
    body = re.sub(r'(<img[^>]*?\bsrc=")([^"]+)(")',
                  lambda m: m[1] + _data_uri(source.parent, m[2]) + m[3], body)
    body = body.replace("<table>", '<div class="table"><table>').replace("</table>", "</table></div>")

    script = ""
    body, diagrams = re.subn(r'<pre><code class="language-mermaid">(.*?)</code></pre>',
                             r'<pre class="mermaid">\1</pre>', body, flags=re.S)
    if diagrams:
        script = (f'<script src="{MERMAID}"></script><script>mermaid.initialize({{startOnLoad:true,'
                  "theme:matchMedia('(prefers-color-scheme: dark)').matches?'dark':'default'})</script>")

    title = re.search(r"^#\s+(.+)$", text, flags=re.M)
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title[1] if title else source.stem)}</title><style>{CSS}</style></head>"
            f"<body>{TOGGLE}<main>{body}</main>{script}</body></html>\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("report", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    output = args.output or args.report.with_suffix(".html")
    output.write_text(render(args.report), encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
