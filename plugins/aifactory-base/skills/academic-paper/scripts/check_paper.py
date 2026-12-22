#!/usr/bin/env python3
"""Mechanical checks on paper.md and its claims ledger.

    python3 check_paper.py paper/paper.md --claims claims.md --results results
        [--anonymous] [--word-limit N]

Errors: placeholders, unknown result names, figure or table references that do not
resolve or floats never referenced, citation keys not in refs.bib, missing images,
claims without existing evidence, identifying text under --anonymous, and a body
over the word limit. Warnings: decimals and percentages typed by hand where
results should come from result files. Needs ``pandoc``. Exit 0 with no errors,
else 1. Passing is not the same as being correct.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from paperlib import TOKEN, cite_keys, expand, load_results, parse_bib, strip_comments

STATUSES = {"supported", "dropped", "planned"}


def prose(text: str) -> str:
    """The source without comments, code, math, HTML tags and link targets."""
    text = strip_comments(text)
    for pattern in (r"```.*?```", r"`[^`\n]*`", r"\$\$.*?\$\$", r"(?<!\\)\$[^$\n]+\$", r"<[^>]+>"):
        text = re.sub(pattern, " ", text, flags=re.S)
    return re.sub(r"\]\([^)]*\)", "]", text)


def body_words(text: str) -> int:
    """Words before the References or appendix heading."""
    body = re.split(r"^##\s+(?:\d+\.\s*)?(?:References|Appendix)", prose(text), flags=re.M | re.I)[0]
    return len(re.findall(r"[A-Za-z0-9][\w'.%-]*", body))


def check_text(path: Path, results: dict[str, str], anonymous: bool) -> tuple[list[str], list[str]]:
    source = path.read_text(encoding="utf-8")
    expanded, errors = expand(source, results)
    warnings: list[str] = []
    for match in re.finditer(r"\bTODO\b|\bTBD\b|\bFIXME\b|\{\{[A-Za-z][^{}\n]*\}\}|\?\?(?!\?)",
                             prose(TOKEN.sub(" ", strip_comments(source)))):
        errors.append(f"placeholder left in the text: {match[0]!r}")
    bib_file = path.parent / "refs.bib"
    bib = parse_bib(bib_file.read_text(encoding="utf-8")) if bib_file.is_file() else {}
    errors += [f"cited but not in refs.bib: {key}" for key in cite_keys(expanded) if key not in bib]
    for target in re.findall(r'(?:src|srcset)="([^"]+)"|!\[[^\]]*\]\(([^)\s]+)', expanded):
        name = target[0] or target[1]
        if not re.match(r"(https?|data):", name) and not (path.parent / name).is_file():
            errors.append(f"file not found: {name}")

    typed = re.findall(r"(?<![\w.@/])\d+\.\d+(?![\w.])|(?<![\w.])\d+(?:\.\d+)?%",
                       prose(re.sub(r"^#+.*$", "", TOKEN.sub(" ", strip_comments(source)), flags=re.M)))
    typed = [t for t in typed if t not in ("95%", "99%")]
    if typed:
        warnings.append(f"{len(typed)} numbers typed by hand (use {{{{res:...}}}}, or confirm each "
                        f"is not a result of this work): {', '.join(typed[:8])}")

    if anonymous:
        patterns = {
            "an email address": r"[\w.+-]+@[\w-]+\.\w+",
            "a personal or repository link": r"(?:github\.com|gitlab\.com|huggingface\.co)/(?!anonymous)[\w-]+|github\.io",
            "self-identifying wording": r"\b(?:[Oo]ur (?:previous|prior|earlier) (?:work|paper|study))\b",
            "an acknowledgements section": r"(?m)^#+\s+Acknowledg.*$",
            "a named author": r"(?m)^\**Authors?\**\s*:\**(?![\s*]*Anonymous).*$",
        }
        for what, pattern in patterns.items():
            for match in re.finditer(pattern, strip_comments(source)):
                errors.append(f"anonymous submission contains {what}: {match[0]!r}")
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paper", type=Path)
    parser.add_argument("--claims", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--anonymous", action="store_true")
    parser.add_argument("--word-limit", type=int)
    args = parser.parse_args()
    try:
        errors, warnings = check_text(args.paper, load_results(args.results), args.anonymous)
        errors += check_claims(args.claims)
        words = body_words(args.paper.read_text(encoding="utf-8"))
        if args.word_limit and words > args.word_limit:
            errors.append(f"body runs to {words} words; the limit is {args.word_limit}")
    except (OSError, ValueError, KeyError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    for message in errors:
        print(f"ERROR   {message}")
    for message in warnings:
        print(f"WARNING {message}")
    print(f"{len(errors)} error(s), {len(warnings)} warning(s); body is {words} words")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
