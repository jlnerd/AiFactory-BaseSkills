#!/usr/bin/env python3
"""Build paper.md into one self-contained HTML page, styled like the repository's docs site.

    python3 build_paper.py paper/paper.md --results results [-o paper/paper.html]
        [--link-audio] [--narration paper/readout/paper.md]

Fills result values, numbers figures and tables, and lets pandoc format the
citations from refs.bib (beside paper.md) and the math as MathML. Figures and the
readout are inlined.
``--narration`` also writes the Markdown with result values and numbers filled in, which is what
the readout reads. Needs ``pandoc``. The page styling is experiment-report's: the docs site's colours
and light/dark setting, or black or white following the system where there is no docs site.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from paperlib import expand, load_results, pandoc

sys.path.append(str(Path(__file__).resolve().parents[2] / "experiment-report" / "scripts"))
from render_html import page  # noqa: E402

PAPER_CSS = """<style>.readout,.podcast{margin:1.5em 0} figure{margin:1.5em 0}
.csl-entry{margin:0 0 .7em;overflow-wrap:anywhere} math[display=block]{overflow-x:auto}
@media print{.readout,.podcast{display:none} h2,h3{break-after:avoid} img,table,figure{break-inside:avoid}}</style>"""


def filled(source: Path, results: Path) -> str:
    text, problems = expand(source.read_text(encoding="utf-8"), load_results(results))
    if problems:
        raise ValueError("; ".join(problems))
    return text


def build(source: Path, results: Path, link_audio: bool = False) -> str:
    text = filled(source, results)
    bib = source.parent / "refs.bib"
    args = ["-t", "html5", "--mathml", "--wrap=none"]
    if bib.is_file():
        args += ["--citeproc", f"--bibliography={bib.resolve()}", "--metadata=link-citations=true"]
    body = pandoc(text, *args)
    if "[WARNING]" in body or re.search(r'class="citation"[^>]*>\s*\(?<strong>', body):
        raise ValueError("a citation key is not in refs.bib")
    title = re.search(r"^#\s+(.+)$", text, flags=re.M)
    html = page(body, title[1] if title else source.stem, source.parent, link_audio)
    return html.replace("</head>", PAPER_CSS + "</head>", 1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paper", type=Path)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--link-audio", action="store_true", help="do not inline the audio")
    parser.add_argument("--narration", type=Path, help="also write the filled-in Markdown here")
    args = parser.parse_args()
    output = args.output or args.paper.with_suffix(".html")
    try:
        if args.narration:
            args.narration.parent.mkdir(parents=True, exist_ok=True)
            args.narration.write_text(filled(args.paper, args.results), encoding="utf-8")
        output.write_text(build(args.paper, args.results, args.link_audio), encoding="utf-8")
    except (OSError, ValueError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"{output} ({output.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
