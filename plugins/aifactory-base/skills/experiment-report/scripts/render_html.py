#!/usr/bin/env python3
"""Render report.md to one self-contained HTML page with light and dark themes.

    python3 render_html.py reports/<slug>/report.md [-o report.html] [--link-audio]

Needs ``markdown-it-py``. The page is pitch black by default, with a button that
switches to light mode and back, swapping the figures too. Printing uses light.
Local figures and audio are inlined; ``--link-audio`` leaves the audio as a
relative file, for hosts that serve it next to the page. Mermaid diagrams, if any,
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

_LIGHT = "--bg:#fff;--ink:#191919;--muted:#666;--line:#e3e3e3;--soft:#f6f7f8;--link:#1b64be;color-scheme:light"
CSS = f"""
:root{{--bg:#000;--ink:#efefef;--muted:#9c9c9c;--line:#262626;--soft:#0f0f0f;--link:#6cb0ff;color-scheme:dark}}
:root[data-report-theme=light]{{{_LIGHT}}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:46rem;margin:0 auto;padding:3rem 16px 5rem}}
h1,h2,h3{{line-height:1.25;margin:2em 0 .6em}} h1{{margin-top:0}} h2{{border-bottom:1px solid var(--line);padding-bottom:.25em}}
a{{color:var(--link)}} img{{max-width:100%;height:auto}} audio{{width:100%}}
.table{{overflow-x:auto}} table{{border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:.92em}}
th,td{{border-bottom:1px solid var(--line);padding:.35em .7em;text-align:left}}
pre{{background:var(--soft);padding:12px;border-radius:6px;overflow-x:auto}} code{{font-size:.9em}}
blockquote{{margin:1em 0;padding:.2em 1em;border-left:3px solid var(--line);color:var(--muted)}}
button{{position:fixed;top:10px;right:10px;background:var(--soft);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:4px 10px;cursor:pointer}}
img.light{{display:none}} :root[data-report-theme=light] img.light{{display:inline}} :root[data-report-theme=light] img.dark{{display:none}}
@media print{{:root,:root[data-report-theme]{{{_LIGHT}}} img.light,:root[data-report-theme] img.light{{display:inline}} img.dark,:root[data-report-theme] img.dark{{display:none}} button{{display:none}}}}
"""

TOGGLE = """
<button type="button" id="theme" onclick="(function(r){r.dataset.reportTheme=r.dataset.reportTheme==='light'?'dark':'light';window.dispatchEvent(new Event('themechange'))})(document.documentElement)">Light / dark</button>
"""

DIAGRAMS = """
(function(){var nodes=document.querySelectorAll('.mermaid');nodes.forEach(function(n){n.dataset.src=n.textContent});
var queue=Promise.resolve();
function paint(){var theme=document.documentElement.dataset.reportTheme;
nodes.forEach(function(n){n.removeAttribute('data-processed');n.textContent=n.dataset.src});
mermaid.initialize({startOnLoad:false,theme:theme==='light'?'default':'dark'});
return mermaid.run({nodes:nodes}).then(function(){nodes.forEach(function(n){n.dataset.drawn=theme})})}
function draw(){queue=queue.then(paint).catch(console.error)}
addEventListener('themechange',draw);draw()})()
"""


def _data_uri(base: Path, target: str) -> str:
    """Inline a local image or audio file; refuse paths outside the report's folder."""
    if re.match(r"(https?|data):", target):
        return target
    path = (base / target).resolve()
    if not path.is_relative_to(base.resolve()):
        raise ValueError(f"file outside the report folder: {target}")
    mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def render(source: Path, link_audio: bool = False) -> str:
    from markdown_it import MarkdownIt

    text = source.read_text(encoding="utf-8")
    body = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"]).render(text)
    title = re.search(r"^#\s+(.+)$", text, flags=re.M)
    return page(body, title[1] if title else source.stem, source.parent, link_audio)


def page(body: str, title: str, base: Path, link_audio: bool = False) -> str:
    """Wrap an HTML body in the themed page, inlining the files it uses from ``base``."""

    def themed(match: re.Match) -> str:
        block = match[0]
        dark = re.search(r'<source[^>]*prefers-color-scheme:\s*dark[^>]*srcset="([^"]+)"', block)
        light = (re.search(r'<source[^>]*prefers-color-scheme:\s*light[^>]*srcset="([^"]+)"', block)
                 or re.search(r'<img[^>]*\bsrc="([^"]+)"', block))
        alt = re.search(r'<img[^>]*\balt="([^"]*)"', block)
        if not (dark and light):
            return block
        label = alt[1] if alt else ""
        return (f'<img class="light" alt="{label}" src="{light[1]}">'
                f'<img class="dark" alt="{label}" src="{dark[1]}">')

    body = re.sub(r"<picture>.*?</picture>", themed, body, flags=re.S)
    body = re.sub(r'(<img[^>]*?\bsrc=")([^"]+)(")',
                  lambda m: m[1] + _data_uri(base, m[2]) + m[3], body)
    # Inline the player's audio. A relative link to the same MP3 would be dead in a
    # copy of the HTML, so keep only its words.
    for audio in re.findall(r'<audio[^>]*?\bsrc="([^"]+)"', body):
        body = re.sub(rf'<a href="{re.escape(audio)}">(.*?)</a>', r"\1", body)
    if not link_audio:
        body = re.sub(r'(<audio[^>]*?\bsrc=")([^"]+)(")',
                      lambda m: m[1] + _data_uri(base, m[2]) + m[3], body)
    body = body.replace("<table>", '<div class="table"><table>').replace("</table>", "</table></div>")

    script = ""
    body, diagrams = re.subn(r'<pre><code class="language-mermaid">(.*?)</code></pre>',
                             r'<pre class="mermaid">\1</pre>', body, flags=re.S)
    if diagrams:
        script = f'<script src="{MERMAID}"></script><script>{DIAGRAMS}</script>'

    return ('<!doctype html><html lang="en" data-report-theme="dark"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)}</title><style>{CSS}</style></head>"
            f"<body>{TOGGLE}<main>{body}</main>{script}</body></html>\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("report", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--link-audio", action="store_true", help="do not inline the audio")
    args = parser.parse_args()
    output = args.output or args.report.with_suffix(".html")
    output.write_text(render(args.report, args.link_audio), encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
