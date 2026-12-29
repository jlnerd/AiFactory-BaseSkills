#!/usr/bin/env python3
"""Mechanical checks for an experiment report. Standard library only.

    python3 check_report.py reports/<slug>/report.md [--draft | --final]

Exit status 1 if there are errors. ``--draft`` turns unfilled placeholders into
warnings. ``--final`` also requires the audio readout (or a stated reason for none) at
the top. These checks catch omissions; they cannot judge whether the science is
right. That is what the reviewer sub-agents are for.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REQUIRED = {
    "summary": r"summary|tl;?dr|abstract",
    "question": r"question|hypothes|claim|objective",
    "data": r"\bdata",
    "methods/models": r"method|model|baseline",
    "training/tuning": r"train|tuning|hyperparameter",
    "evaluation protocol": r"evaluation|metric|statistic",
    "results": r"result",
    "limitations": r"limitation|threat",
    "reproducibility": r"reproduc",
    "conclusion": r"conclusion|recommendation|decision",
}


def _strip_code(text: str) -> str:
    """Blank out fenced and inline code and HTML comments, keeping line numbers."""
    def blank(match: re.Match) -> str:
        return "\n" * match.group(0).count("\n")

    text = re.sub(r"^(```|~~~).*?^\1[^\n]*$", blank, text, flags=re.S | re.M)
    text = re.sub(r"<!--.*?-->", blank, text, flags=re.S)
    return re.sub(r"`[^`\n]*`", "", text)


def _line(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def check(path: Path, draft: bool = False, final: bool = False) -> tuple[list[str], list[str]]:
    raw = path.read_text(encoding="utf-8")
    text = _strip_code(raw)
    errors: list[str] = []
    warnings: list[str] = []

    headings = [(len(m[1]), m[2].strip(), _line(text, m.start()))
                for m in re.finditer(r"^(#{1,6})[ \t]+(.+)$", text, flags=re.M)]
    if sum(1 for level, _, _ in headings if level == 1) != 1:
        errors.append("need exactly one H1 title")
    for (previous, _, _), (level, title, line) in zip(headings, headings[1:]):
        if level > previous + 1:
            errors.append(f"line {line}: heading level jumps to H{level} at '{title}'")
    titles = [title.lower() for level, title, _ in headings if level > 1]
    for name, pattern in REQUIRED.items():
        if not any(re.search(pattern, title) for title in titles):
            errors.append(f"no section heading for: {name}")

    for match in re.finditer(r"\{\{[^}\n]*\}\}|\bTODO\b|\bTBD\b|\bXXX\b", text):
        message = f"line {_line(text, match.start())}: unfilled placeholder {match[0]}"
        (warnings if draft else errors).append(message)

    def check_target(target: str, position: int) -> None:
        if re.match(r"[a-z][a-z0-9+.-]*:|#|//", target, flags=re.I):
            return
        local = target.split("#")[0].split("?")[0]
        if local and not (path.parent / local).exists():
            errors.append(f"line {_line(text, position)}: missing file {target}")

    first_section = re.search(r"^##[ \t]", text, flags=re.M)
    top = text[:first_section.start() if first_section else len(text)]
    audio = re.search(r'<audio[^>]*\bsrc="([^"]+)"', top)
    if audio:
        check_target(audio[1], audio.start())
        if f"]({audio[1]})" not in top:
            errors.append("the audio needs a Markdown link as well as the player (some viewers drop <audio>)")
    elif not re.search(r"^\*\*(?:Readout|Podcast):\*\* not generated \(.+\)", top, flags=re.M):
        message = "no readout player under the title (see references/readout.md)"
        (errors if final else warnings).append(message)

    pictures = list(re.finditer(r"<picture>.*?</picture>", text, flags=re.S))
    for match in pictures:
        block, line = match[0], _line(text, match.start())
        sources = dict((mode, src) for mode, src in re.findall(
            r'<source[^>]*prefers-color-scheme:\s*(light|dark)[^>]*srcset="([^"]+)"', block))
        image = re.search(r'<img[^>]*\bsrc="([^"]+)"', block)
        alt = re.search(r'<img[^>]*\balt="([^"]*)"', block)
        if set(sources) != {"light", "dark"} or not image:
            errors.append(f"line {line}: <picture> needs a light <source>, a dark <source> and an <img>")
            continue
        for target in (sources["light"], sources["dark"], image[1]):
            check_target(target, match.start())
        if sources["light"] == sources["dark"]:
            errors.append(f"line {line}: light and dark figures are the same file")
        if image[1] != sources["dark"]:
            errors.append(f"line {line}: dark is the default, so <img> must use the dark figure")
        if not alt or len(alt[1].split()) < 5:
            errors.append(f"line {line}: alt text must say what the figure shows (5+ words)")

    outside = re.sub(r"<picture>.*?</picture>", lambda m: "\n" * m[0].count("\n"), text, flags=re.S)
    for match in re.finditer(r"!\[[^\]]*\]\(([^)\s]+)[^)]*\)|<img[^>]*\bsrc=\"([^\"]+)\"", outside):
        target = match[1] or match[2]
        check_target(target, match.start())
        if not re.match(r"https?:", target):
            warnings.append(f"line {_line(outside, match.start())}: {target} has no dark variant")
    for match in re.finditer(r"(?<!!)\[[^\]\n]+\]\(([^)\s]+)[^)]*\)", text):
        check_target(match[1], match.start())

    for kind in ("Figure", "Table"):
        captions = [int(n) for n in re.findall(rf"^\*\*{kind} (\d+)\.", text, flags=re.M)]
        if captions != list(range(1, len(captions) + 1)):
            errors.append(f"{kind} captions must be numbered 1..n in order, found {captions}")
        body = re.sub(rf"^\*\*{kind} \d+\..*$", "", text, flags=re.M)
        for number in captions:
            if not re.search(rf"\b{kind}s? {number}\b", body):
                errors.append(f"{kind} {number} is never referred to in the text")
    figure_captions = len(re.findall(r"^\*\*Figure \d+\.", text, flags=re.M))
    if figure_captions < len(pictures):
        errors.append(f"{len(pictures)} figures but {figure_captions} '**Figure N.**' captions")

    if "±" in text and not re.search(r"standard deviation|standard error|confidence interval|\bCI\b|\bSD\b|\bSEM?\b", text):
        errors.append("'±' is used but never defined (SD, SE or CI, and over what)")
    for paragraph in re.finditer(r"(?:^.+\n?)+", text, flags=re.M):
        if re.search(r"\bsignificant(ly)?\b", paragraph[0], flags=re.I) and not re.search(
            r"\bp\s*[<=≈]|\bCI\b|confidence interval|±", paragraph[0]
        ):
            warnings.append(f"line {_line(text, paragraph.start())}: 'significant' without a p-value or interval")
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("report", type=Path)
    parser.add_argument("--draft", action="store_true", help="placeholders are warnings")
    parser.add_argument("--final", action="store_true", help="require the readout")
    args = parser.parse_args()
    errors, warnings = check(args.report, args.draft, args.final)
    for message in errors:
        print(f"ERROR   {message}")
    for message in warnings:
        print(f"WARNING {message}")
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
