"""What the builder and the checkers share: reading paper.md and its .bib."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

TOKEN = re.compile(r"\{\{(def:)?(res|fig|tab|eq):([\w.-]+)\}\}")


def strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def load_results(folder: Path) -> dict[str, str]:
    """``results/*.json`` as {"file.key.key": printed text}.

    A value is an integer, a string, or {"value": 0.97, "format": "{:.1%}"}.
    """
    values: dict[str, str] = {}

    def walk(node: object, name: str) -> None:
        if isinstance(node, dict) and "value" in node:
            values[name] = str(node.get("format", "{}")).format(node["value"])
        elif isinstance(node, dict):
            for key, child in node.items():
                walk(child, f"{name}.{key}")
        elif isinstance(node, (int, str)) and not isinstance(node, bool):
            values[name] = str(node)
        else:
            raise ValueError(f"{name}: a float needs {{\"value\": ..., \"format\": ...}}, got {node!r}")

    for file in sorted(folder.glob("*.json")):
        walk(json.loads(file.read_text(encoding="utf-8")), file.stem)
    return values


def expand(text: str, results: dict[str, str]) -> tuple[str, list[str]]:
    """Fill {{res:...}} values and number {{def:fig:x}} / {{fig:x}} (also tab, eq).

    Returns the text and the problems: unknown names, duplicates, unused floats.
    """
    text = strip_comments(text)
    numbers: dict[tuple[str, str], int] = {}
    problems: list[str] = []
    for define, kind, name in TOKEN.findall(text):
        if define:
            if (kind, name) in numbers:
                problems.append(f"{kind}:{name} is defined twice")
            else:
                numbers[kind, name] = 1 + sum(k == kind for k, _ in numbers)
    used: set[tuple[str, str]] = set()

    def fill(match: re.Match[str]) -> str:
        define, kind, name = match.groups()
        if kind == "res":
            if name in results:
                return results[name]
            problems.append(f"no result called {name}")
        elif (kind, name) in numbers:
            if not define:
                used.add((kind, name))
            return str(numbers[kind, name])
        else:
            problems.append(f"reference to a missing {kind}:{name}")
        return "??"

    text = TOKEN.sub(fill, text)
    problems += [f"{kind}:{name} is never referenced in the text"
                 for kind, name in numbers if kind != "eq" and (kind, name) not in used]
    return text, problems


def pandoc(text: str, *args: str) -> str:
    try:
        done = subprocess.run(["pandoc", "-f", "markdown", *args], input=text, check=True,
                              capture_output=True, text=True, encoding="utf-8")
    except FileNotFoundError:
        raise ValueError("pandoc is not installed (apt-get install pandoc)") from None
    except subprocess.CalledProcessError as error:
        raise ValueError(f"pandoc: {error.stderr.strip()}") from None
    return done.stdout


def cite_keys(text: str) -> list[str]:
    """Keys cited, as pandoc reads them (so code and email addresses do not count)."""
    keys: list[str] = []

    def walk(node: object) -> None:
        if isinstance(node, dict):
            if node.get("t") == "Cite":
                keys.extend(c["citationId"] for c in node["c"][0])
            walk(node.get("c"))
        elif isinstance(node, list):
            for child in node:
                walk(child)

    walk(json.loads(pandoc(text, "-t", "json"))["blocks"])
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
