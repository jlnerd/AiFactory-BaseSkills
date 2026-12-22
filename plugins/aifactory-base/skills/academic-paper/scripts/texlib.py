"""The little LaTeX and BibTeX reading the checkers share. Standard library only."""

from __future__ import annotations

import re
from pathlib import Path


def strip_comments(text: str) -> str:
    return re.sub(r"(?<!\\)%.*", "", text)


def read_tex(main: Path) -> str:
    """The main file with \\input and \\include expanded, comments removed."""
    root = main.parent

    def load(path: Path, seen: tuple[Path, ...]) -> str:
        if path.resolve() in seen:
            raise ValueError(f"\\input loop at {path}")
        text = strip_comments(path.read_text(encoding="utf-8"))

        def expand(match: re.Match[str]) -> str:
            name = match[1].strip()
            child = root / (name if name.endswith(".tex") else name + ".tex")
            return load(child, (*seen, path.resolve()))

        return re.sub(r"\\(?:input|include|subfile)(?![A-Za-z])\s*\{?([^\s{}\\]+)\}?", expand, text)

    return load(main, ())


def cite_keys(tex: str) -> list[str]:
    keys: list[str] = []
    for group in re.findall(r"\\(?:[Cc]ite(?:p|t|alt|alp|author|year|yearpar)?|[Pp]arencite|[Tt]extcite|[Aa]utocite|footcite|nocite)\*?(?![A-Za-z])(?:\[[^\]]*\])*\{([^}]+)\}", tex):
        keys += [k.strip() for k in group.split(",") if k.strip()]
    return list(dict.fromkeys(keys))


def parse_bib(text: str) -> dict[str, dict[str, str]]:
    """Entries as {key: {field: value, "type": ...}}; braces in values are dropped."""
    entries: dict[str, dict[str, str]] = {}
    for start in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", text):
        kind, key = start[1].lower(), start[2]
        if kind in {"comment", "string", "preamble"}:
            continue
        depth, end = 1, start.end()
        while end < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[end], 0)
            end += 1
        body, fields, pos = text[start.end():end - 1], {"type": kind}, 0
        field = re.compile(r"\s*,?\s*([A-Za-z_-]+)\s*=\s*")
        while match := field.match(body, pos):
            pos = match.end()
            if pos < len(body) and body[pos] in "{\"":
                close = "}" if body[pos] == "{" else "\""
                level, last = 0, pos + 1
                while last < len(body) and not (body[last] == close and level == 0):
                    level += {"{": 1, "}": -1}.get(body[last], 0)
                    last += 1
                value, pos = body[pos + 1:last], last + 1
            else:
                last = body.find(",", pos)
                last = len(body) if last < 0 else last
                value, pos = body[pos:last], last
            fields[match[1].lower()] = " ".join(value.replace("{", "").replace("}", "").split())
        entries[key] = fields
    return entries
