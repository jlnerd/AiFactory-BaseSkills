#!/usr/bin/env python3
"""Render report.md to one self-contained HTML page with light and dark themes.

    python3 render_html.py reports/<slug>/report.md [-o report.html] [--link-audio]

Needs ``markdown-it-py``. In a repository with a VitePress docs site the page takes the site's
colours and light/dark setting (docs_theme.py); without one it is black or white, following the
system. A button switches, swapping the figures too; figures enlarge on a tap. Printing uses light.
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

import docs_theme

MERMAID = "https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.min.js"

CSS = """
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:46rem;margin:0 auto;padding:2rem 16px 5rem}
h1,h2,h3{line-height:1.25;margin:2em 0 .6em} h1{margin-top:0} h2{border-bottom:1px solid var(--line);padding-bottom:.25em}
a{color:var(--link)} img{max-width:100%;height:auto} audio{width:100%}
.table{overflow-x:auto} table{border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:.92em}
th,td{border-bottom:1px solid var(--line);padding:.35em .7em;text-align:left}
pre{background:var(--soft);padding:12px;border-radius:6px;overflow-x:auto} code{font-size:.9em}
blockquote{margin:1em 0;padding:.2em 1em;border-left:3px solid var(--line);color:var(--muted)}
.themebar{display:flex;justify-content:flex-end;padding:10px 16px 0}
.themebar button,#zoom button{font:inherit;font-size:.85em;background:var(--soft);color:var(--ink);border:1px solid var(--line);border-radius:6px;padding:4px 10px;cursor:pointer}
main img[role=button]{cursor:zoom-in}
#zoom{box-sizing:border-box;width:100vw;max-width:100vw;height:100%;max-height:100%;margin:0;padding:0 12px 12px;border:0;background:var(--bg);color:var(--ink);overflow:hidden}
#zoom[open]{display:flex;flex-direction:column}
#zoom button{flex:none;align-self:flex-start;margin:8px 0}
#zoom .view{flex:1;min-height:0;overflow:auto;cursor:zoom-out}
#zoom img{display:block;margin:auto;width:max(100%,720px);max-width:1100px;height:auto}
@media (min-width:800px){#zoom img{width:100%;height:100%;object-fit:contain}}
img.light{display:inline} img.dark{display:none}
:root[data-report-theme=dark] img.light{display:none} :root[data-report-theme=dark] img.dark{display:inline}
"""

# Added after the palettes: print always uses the light one.
PRINT = ("@media print{{:root,:root[data-report-theme]{{{light};color-scheme:light}}"
         ":root[data-report-theme] img.light{{display:inline}} :root[data-report-theme] img.dark{{display:none}}"
         ".themebar,#zoom,#zoom[open]{{display:none}}}}")

TOGGLE = ('<div class="themebar"><button type="button" id="theme" onclick="reportTheme.toggle()">'
          "Light / dark</button></div>")

# Figures open in a dialog on a tap, click, Enter or Space; a tap or Escape closes it.
LIGHTBOX = """<dialog id="zoom" aria-label="Enlarged figure"><button type="button">Close</button><div class="view"></div></dialog>
<script>
(function(){var box=document.getElementById('zoom'),view=box.querySelector('.view'),shown=null;
function partner(img){return img.className==='light'?img.nextElementSibling:img.previousElementSibling}
function paint(){if(!shown)return;var img=shown,theme=document.documentElement.dataset.reportTheme;
if(/^(light|dark)$/.test(img.className)&&img.className!==theme)img=partner(img)||img;
var copy=img.cloneNode();['class','tabindex','role','width','height','style'].forEach(function(a){copy.removeAttribute(a)});
view.replaceChildren(copy)}
document.querySelectorAll('main img').forEach(function(img){if(img.closest('a'))return;
img.tabIndex=0;img.setAttribute('role','button');
function open(){shown=img;paint();box.showModal();view.scrollTo(0,0)}
img.addEventListener('click',open);
img.addEventListener('keydown',function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();open()}})});
box.addEventListener('click',function(){box.close()});
box.addEventListener('close',function(){var img=shown;shown=null;view.replaceChildren();
if(img){var seen=img.offsetParent?img:partner(img);if(seen)seen.focus()}});
addEventListener('themechange',paint)})();
</script>"""

DIAGRAMS = """
(function(){var nodes=document.querySelectorAll('.mermaid');nodes.forEach(function(n){n.dataset.src=n.textContent});
var queue=Promise.resolve();
function partner(img){return img.className==='light'?img.nextElementSibling:img.previousElementSibling}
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


def _wrap_tables(body: str) -> str:
    """Put every table, however it is styled, in a box that scrolls sideways."""

    def wrap(match: re.Match) -> str:
        if match[1] is None:  # a comment or script: leave it alone
            return match[0]
        return match[0] + "</div>" if match[1] else '<div class="table">' + match[0]

    body = re.sub(r"<!--.*?-->|<script\b.*?</script>|<(/?)table\b[^>]*>", wrap, body, flags=re.S)
    return re.sub(r"<colgroup>.*?</colgroup>\s*", _drop_equal_columns, body, flags=re.S)


def _drop_equal_columns(match: re.Match) -> str:
    """pandoc gives wide tables equal column widths, which squeeze; widths an author chose stay."""
    columns = len(re.findall(r"<col\b", match[0]))
    widths = [float(w) for w in re.findall(r"""width\s*[:=]\s*["']?\s*([\d.]+)%""", match[0])]
    return "" if columns and len(widths) == columns and max(widths) - min(widths) <= 1 else match[0]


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
    body = _wrap_tables(body)

    script = ""
    body, diagrams = re.subn(r'<pre><code class="language-mermaid">(.*?)</code></pre>',
                             r'<pre class="mermaid">\1</pre>', body, flags=re.S)
    if diagrams:
        script = f'<script src="{MERMAID}"></script><script>{DIAGRAMS}</script>'

    theme = docs_theme.find(base)
    light, dark, appearance = ((theme.light, theme.dark, theme.appearance) if theme else
                               (docs_theme.FALLBACK_LIGHT, docs_theme.FALLBACK_DARK, "auto"))
    names = docs_theme.REPORT_NAMES
    style = (docs_theme.theme_css(light, dark, names) + CSS
             + PRINT.format(light=";".join(f"{name}:{light[key]}" for key, name in names.items())))
    toggle = "" if appearance.startswith("force-") else TOGGLE
    return (f'<!doctype html><html lang="en" data-report-theme="{docs_theme.starting_theme(appearance)}" '
            f'data-appearance="{appearance}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)}</title><style>{style}</style>{docs_theme.head_script(bool(theme))}</head>"
            f"<body>{toggle}<main>{body}</main>{LIGHTBOX}{script}</body></html>\n")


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
