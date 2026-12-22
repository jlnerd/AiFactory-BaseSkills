#!/usr/bin/env python3
"""Mechanical checks on a LaTeX paper and its claims ledger.

    python3 check_paper.py paper/main.tex --claims claims.md [--anonymous]
        [--pdf paper/main.pdf --page-limit 9]

Errors: placeholders, citation keys or \\ref targets that do not exist, figure or
table floats never referenced, claims without existing evidence, identifying text
under --anonymous, and a body over the page limit. Warnings: decimals and
percentages typed by hand where results should come from make_macros.py.
Exit 0 with no errors, else 1. Passing is not the same as being correct.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

from texlib import cite_keys, parse_bib, read_tex

STATUSES = {"supported", "dropped", "planned"}


def check_tex(tex: str, bib: dict, anonymous: bool) -> tuple[list[str], list[str]]:
    errors, warnings = [], []
    for match in re.finditer(r"\bTODO\b|\bTBD\b|\bFIXME\b|\{\{[A-Za-z][A-Za-z_ ]+\}\}|\?\?", tex):
        errors.append(f"placeholder left in the text: {match[0]!r}")
    for key in cite_keys(tex):
        if key not in bib:
            errors.append(f"cited but not in the .bib file: {key}")
    labels = re.findall(r"\\label\{([^}]+)\}", tex)
    refs = [r.strip() for group in re.findall(r"\\(?:eq|auto|c|C|name|page|sub|v)?ref\*?\{([^}]+)\}", tex)
            for r in group.split(",")]
    errors += [f"\\ref to a missing label: {r}" for r in sorted(set(refs) - set(labels))]
    errors += [f"label defined twice: {x}" for x in sorted({x for x in labels if labels.count(x) > 1})]
    for kind, body in re.findall(r"\\begin\{(figure|table)\*?\}(.*?)\\end\{\1\*?\}", tex, re.S):
        inside = re.findall(r"\\label\{([^}]+)\}", body)  # the float's and any subfigures'
        if "\\caption" not in body or not inside:
            errors.append(f"a {kind} lacks a caption or label")
        elif not set(inside) & set(refs):
            errors.append(f"{kind} {inside[-1]} is never referenced in the text")

    body = tex.split("\\begin{document}", 1)[-1]
    body = re.sub(r"^\\newcommand\{\\res[A-Za-z]+\}.*$", "", body, flags=re.M)  # generated
    body = re.sub(r"\\begin\{(equation|align|tikzpicture|verbatim|lstlisting)\*?\}.*?\\end\{\1\*?\}",
                  "", body, flags=re.S)
    body = re.sub(r"\\(?:includegraphics|vspace|hspace|setlength|addtolength)(\[[^\]]*\])?(\{[^}]*\})+", "", body)
    typed = re.findall(r"(?<![\w.\\])\d+\.\d+(?![\w.])|(?<![\w.])\d+(?:\.\d+)?\\%", body)
    typed = [t for t in typed if t not in ("95\\%", "99\\%")]
    if typed:
        warnings.append(f"{len(typed)} numbers typed by hand (use result macros, or confirm each "
                        f"is not a result of this work): {', '.join(typed[:8])}")

    if anonymous:
        patterns = {
            "an email address": r"[\w.+-]+@[\w-]+\.\w+",
            "a personal or repository link": r"(?:github\.com|gitlab\.com|huggingface\.co)/(?!anonymous)[\w-]+|github\.io",
            "self-identifying wording": r"\b(?:[Oo]ur (?:previous|prior|earlier) (?:work|paper|study))\b",
            "an acknowledgements section": r"\\(?:section\*?\{Acknowledg|begin\{ack)",
        }
        for what, pattern in patterns.items():
            for match in re.finditer(pattern, tex):
                errors.append(f"anonymous submission contains {what}: {match[0]!r}")
        for match in re.finditer(r"\\author\s*(?:\[[^\]]*\])?\{", tex):
            depth, end = 1, match.end()
            while end < len(tex) and depth:
                depth += {"{": 1, "}": -1}.get(tex[end], 0)
                end += 1
            author = tex[match.end():end - 1]
            words = {w.lower() for w in re.findall(r"[A-Za-z]+", re.sub(r"\\(?:And|AND|and)\b|\\\\", " ", author))}
            if words - {"anonymous", "author", "authors", "s", "affiliation", "address", "email"}:
                errors.append(f"anonymous submission names an author: {author.strip()[:40]!r}")
    return errors, warnings


def check_claims(path: Path) -> list[str]:
    """Rows of `| id | claim | evidence | status |`. Evidence is relative and lives
    under results/ or experiments/."""
    errors, statuses = [], {}
    for line in path.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not line.strip().startswith("|") or cells[0].lower() == "id" \
                or re.fullmatch(r"[-: ]+", cells[0]):
            continue
        if len(cells) != 4 or not re.fullmatch(r"C\d+", cells[0]) or cells[0] in statuses:
            errors.append(f"unreadable or repeated claim row: {line.strip()[:60]!r}")
            continue
        ident, _, evidence, status = cells
        status = statuses[ident] = status.lower()
        if status not in STATUSES:
            errors.append(f"{ident}: status must be one of {', '.join(sorted(STATUSES))}")
        elif status == "planned":
            errors.append(f"{ident}: still planned; run it or drop the claim")
        elif status == "supported":
            files = [f.strip(" `") for f in evidence.split(",") if f.strip(" `")]
            if not files:
                errors.append(f"{ident}: no evidence file")
            for name in files:
                parts = Path(name).parts
                if Path(name).is_absolute() or ".." in parts or not parts \
                        or parts[0] not in ("results", "experiments"):
                    errors.append(f"{ident}: evidence must be under results/ or experiments/: {name}")
                elif not (path.parent / name).is_file():
                    errors.append(f"{ident}: evidence not found: {name}")
    if "supported" not in statuses.values():
        errors.append(f"{path.name}: no supported claim")
    return errors


def body_pages(pdf: Path) -> int:
    """Pages up to where References, the checklist or the appendix starts."""
    if not shutil.which("pdftotext"):
        raise ValueError("pdftotext is not installed (poppler-utils)")
    text = subprocess.run(["pdftotext", str(pdf), "-"], check=True,
                          capture_output=True, text=True).stdout
    pages = text.split("\f")
    for number, page in enumerate(pages, 1):
        match = re.search(r"^\s*(?:\d+\s+)?(References|Bibliography)\s*$", page, re.M)
        if match:
            above = [x for x in page[:match.start()].splitlines() if x.strip()]
            # A heading at the top of a page means the body ended on the one before.
            return number - 1 if len(above) <= 2 else number
    raise ValueError("no References heading found in the PDF")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("tex", type=Path)
    parser.add_argument("--bib", type=Path, help="default: refs.bib beside the .tex")
    parser.add_argument("--claims", type=Path, required=True)
    parser.add_argument("--anonymous", action="store_true")
    parser.add_argument("--pdf", type=Path)
    parser.add_argument("--page-limit", type=int)
    args = parser.parse_args()
    try:
        bib = parse_bib((args.bib or args.tex.parent / "refs.bib").read_text(encoding="utf-8"))
        errors, warnings = check_tex(read_tex(args.tex), bib, args.anonymous)
        errors += check_claims(args.claims)
        if args.page_limit:
            if not args.pdf:
                raise ValueError("--page-limit needs --pdf")
            pages = body_pages(args.pdf)
            if pages > args.page_limit:
                errors.append(f"body runs to {pages} pages; the limit is {args.page_limit}")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    for message in errors:
        print(f"ERROR   {message}")
    for message in warnings:
        print(f"WARNING {message}")
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
