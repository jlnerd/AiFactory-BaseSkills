#!/usr/bin/env python3
"""The colours and light/dark setting of a repository's VitePress docs site (stdlib only).

    python3 docs_theme.py [path]     # prints the palettes and appearance as JSON

``find`` walks up from ``path`` to the folder holding ``docs/.vitepress/config.*`` or
``.vitepress/config.*`` (never above the git root) and reads the theme's CSS. The config is read
as text and never run. ``theme_css`` and ``head_script`` are what built pages use to follow it.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

VARIABLES = {"bg": "--vp-c-bg", "text": "--vp-c-text-1", "muted": "--vp-c-text-2",
             "brand": "--vp-c-brand-1", "soft": "--vp-c-bg-soft", "line": "--vp-c-divider"}
# VitePress 1.6.4 default theme: the variables above and the named colours themes point them at.
DEFAULT_CSS = """
:root{--vp-c-white:#ffffff;--vp-c-black:#000000;--vp-c-indigo-1:#3451b2;--vp-c-purple-1:#6f42c1;
--vp-c-green-1:#18794e;--vp-c-yellow-1:#915930;--vp-c-red-1:#b8272c;--vp-c-bg:#ffffff;--vp-c-bg-soft:#f6f6f7;
--vp-c-text-1:#3c3c43;--vp-c-text-2:#67676c;--vp-c-divider:#e2e2e3;--vp-c-brand-1:var(--vp-c-indigo-1)}
.dark{--vp-c-indigo-1:#a8b1ff;--vp-c-purple-1:#c8abfa;--vp-c-green-1:#3dd68c;--vp-c-yellow-1:#f9b44e;
--vp-c-red-1:#f66f81;--vp-c-bg:#1b1b1f;--vp-c-bg-soft:#202127;--vp-c-text-1:#dfdfd6;--vp-c-text-2:#98989f;
--vp-c-divider:#2e2e32}
"""
# Report and paper pages without a docs site.
FALLBACK_LIGHT = {"bg": "#ffffff", "text": "#191919", "muted": "#666666", "brand": "#1b64be",
                  "soft": "#f6f7f8", "line": "#e3e3e3"}
FALLBACK_DARK = {"bg": "#000000", "text": "#efefef", "muted": "#9c9c9c", "brand": "#6cb0ff",
                 "soft": "#0f0f0f", "line": "#262626"}
REPORT_NAMES = {"bg": "--bg", "text": "--ink", "muted": "--muted", "brand": "--link",
                "soft": "--soft", "line": "--line"}
DECK_NAMES = {"bg": "--bg", "text": "--fg", "muted": "--muted", "brand": "--accent",
              "soft": "--panel", "line": "--line"}

# selector: (specificity, the modes it matches)
_SELECTORS = {":root": (10, ("light", "dark")), "html": (1, ("light", "dark")),
              ".dark": (10, ("dark",)), "html.dark": (11, ("dark",)), ":root.dark": (20, ("dark",)),
              ":root:not(.dark)": (20, ("light",)), "html:not(.dark)": (11, ("light",))}
_COLOR = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})"
                    r"|(?:rgb|hsl)a?\((?:[\d\s.,%/+-]|deg|rad|turn|none)+\)")
# The closing quote is optional, so an unterminated string is scanned once rather than from every quote.
_STRING = r'"(?:\\.|[^"\\\n])*"?|\'(?:\\.|[^\'\\\n])*\'?'


@dataclass(frozen=True)
class DocsTheme:
    light: dict
    dark: dict
    appearance: str  # auto, light or dark (where it starts), or force-light, force-dark, force-auto
    source: str


def is_color(value: object) -> bool:
    """Whether a value is safe to put in a style block: a hex, rgb() or hsl() colour."""
    return isinstance(value, str) and _COLOR.fullmatch(value) is not None


def _css_comments(css: str) -> str:
    return re.sub(rf"({_STRING})|/\*.*?(?:\*/|\Z)", lambda m: m[1] or " ", css, flags=re.S)


def _js_comments(code: str) -> str:
    return re.sub(rf"({_STRING}|`(?:\\.|[^`\\])*`?)|//[^\n]*|/\*.*?(?:\*/|\Z)",
                  lambda m: m[1] or " ", code, flags=re.S)


def _rules(css: str):
    """(selector list, body) of every top-level rule; at-rule blocks are skipped."""
    css = re.sub(_STRING, '""', _css_comments(css))
    depth, start, prelude = 0, 0, ""
    for brace in re.finditer(r"[{};]", css):
        if brace[0] == "{":
            if not depth:
                prelude, start = css[start:brace.start()].strip(), brace.end()
            depth += 1
        elif brace[0] == "}" and depth:
            depth -= 1
            if not depth:
                if not prelude.startswith("@"):
                    yield prelude, css[start:brace.start()]
                start = brace.end()
        elif brace[0] == ";" and not depth:
            start = brace.end()


def _declarations(sheets: list[str]) -> dict:
    """The custom properties in force in each mode, by specificity and then order."""
    won: dict = {"light": {}, "dark": {}}
    for css in sheets:
        for selectors, body in _rules(css):
            matched = [_SELECTORS[s] for s in (" ".join(p.split()) for p in selectors.split(","))
                       if s in _SELECTORS]
            found = re.findall(r"(?:^|;)\s*(--[\w-]+)\s*:([^;{}]*)", body)
            for specificity, modes in matched:
                for mode in modes:
                    for name, value in found:
                        if specificity >= won[mode].get(name, (0, ""))[0]:
                            value = value.strip().removesuffix("!important").rstrip()
                            won[mode][name] = (specificity, value)
    return {mode: {name: value for name, (_, value) in found.items()} for mode, found in won.items()}


def _resolve(value: str, variables: dict, depth: int = 0) -> str | None:
    reference = re.fullmatch(r"var\(\s*(--[\w-]+)\s*(?:,(.*))?\)", value.strip(), flags=re.S)
    if not reference:
        return value.strip() if is_color(value.strip()) else None
    if depth >= 8:
        return None
    target = variables.get(reference[1], reference[2])
    return None if target is None else _resolve(target, variables, depth + 1)


def _stylesheets(theme: Path) -> list[str]:
    """The theme's CSS in the order its entry imports it, else every CSS file beside it."""
    if not theme.is_dir():
        return []
    root = theme.resolve()
    sheets: list[str] = []
    seen: set[Path] = set()

    def add(path: Path) -> None:
        path = path.resolve()
        if path in seen:
            return
        if not path.is_relative_to(root) or not path.is_file():
            print(f"warning: skipped the stylesheet {path}, which is missing or outside the docs theme "
                  "folder; its colours are not used", file=sys.stderr)
            return
        seen.add(path)
        css = path.read_text(encoding="utf-8", errors="replace")
        for target in re.findall(r"""@import\s+(?:url\(\s*)?["'](\.[^"']+\.css)["']""", _css_comments(css)):
            add(path.parent / target)
        sheets.append(css)

    for entry in sorted(theme.glob("index.*")):
        code = _js_comments(entry.read_text(encoding="utf-8", errors="replace"))
        for target in re.findall(r"""\bimport\b(?:[\w$\s{},*]+?\bfrom\b)?\s*["'](\.[^"']+\.css)["']""", code):
            add(entry.parent / target)
    if not sheets:
        for path in sorted(theme.glob("*.css")):
            add(path)
    return sheets


def _appearance(config: str) -> str:
    found = re.search(r"""(?<![\w.$])appearance["']?\s*:\s*(\{[^{}]*\}|[^,}\n]+)""", _js_comments(config))
    if not found:
        return "auto"
    value = found[1].strip()
    if value.startswith("{"):
        initial = re.search(r"""initialValue["']?\s*:\s*["'](auto|light|dark)["']""", value)
        return initial[1] if initial else "auto"
    if value == "false":
        return "force-light"
    named = re.fullmatch(r"""["'](dark|force-dark|force-auto)["'](?:\s+as\s+const)?""", value)
    return named[1] if named else "auto"


def _load(vitepress: Path, config: Path) -> DocsTheme:
    variables = _declarations([DEFAULT_CSS, *_stylesheets(vitepress / "theme")])
    defaults = _declarations([DEFAULT_CSS])
    palettes: dict = {}
    for mode in ("light", "dark"):
        palettes[mode] = {}
        for key, name in VARIABLES.items():
            color = _resolve(variables[mode][name], variables[mode])
            if color is None:
                color = _resolve(defaults[mode].get(name, defaults["light"][name]), defaults[mode])
                print(f"warning: cannot read {name} ({mode}) from the docs theme; using {color}",
                      file=sys.stderr)
            palettes[mode][key] = color
    appearance = _appearance(config.read_text(encoding="utf-8", errors="replace"))
    return DocsTheme(palettes["light"], palettes["dark"], appearance, str(config))


def find(start: Path) -> DocsTheme | None:
    """The theme of the docs site around ``start``, or None."""
    start = start.resolve()
    for folder in [start, *start.parents]:
        for vitepress in (folder / "docs/.vitepress", folder / ".vitepress"):
            configs = sorted(p for p in vitepress.glob("config.*")
                             if p.suffix in (".js", ".ts", ".mjs", ".mts", ".cjs", ".cts"))
            if configs:
                return _load(vitepress, configs[0])
        if (folder / ".git").exists():
            break
    return None


def css_variables(palette: dict, names: dict) -> str:
    """A palette as CSS declarations, each key under its variable name."""
    return ";".join(f"{name}:{palette[key]}" for key, name in names.items())


def theme_css(light: dict, dark: dict, names: dict) -> str:
    """The two palettes as CSS variables, switched by ``data-report-theme`` on the root."""
    return (f":root{{{css_variables(light, names)};color-scheme:light}}"
            f":root[data-report-theme=dark]{{{css_variables(dark, names)};color-scheme:dark}}")


def starting_theme(appearance: str) -> str:
    """The theme a reader without scripts gets."""
    return "dark" if appearance in ("dark", "force-dark") else "light"


_SCRIPT = """(function(){var root=document.documentElement,mode=root.dataset.appearance,store=STORE,
key='vitepress-theme-appearance',system=matchMedia('(prefers-color-scheme: dark)'),chosen=null;
function saved(){if(store)try{var v=localStorage.getItem(key);if(v==='auto'||v==='light'||v==='dark')return v}catch(e){}return chosen}
function wanted(){if(mode==='force-dark')return'dark';if(mode==='force-light')return'light';
var v=mode==='force-auto'?'auto':saved()||mode;return v==='auto'?(system.matches?'dark':'light'):v}
function apply(theme){if(root.dataset.reportTheme===theme)return;root.dataset.reportTheme=theme;dispatchEvent(new Event('themechange'))}
window.reportTheme={toggle:function(){var theme=root.dataset.reportTheme==='dark'?'light':'dark';
chosen=(theme==='dark')===system.matches?'auto':theme;if(store)try{localStorage.setItem(key,chosen)}catch(e){}apply(theme)}};
system.addEventListener('change',function(){apply(wanted())});apply(wanted())})()"""


def head_script(docs: bool) -> str:
    """Script for the page's head. ``docs`` pages share the site's saved light/dark choice.

    It reads ``data-appearance`` from the root element; the button calls ``reportTheme.toggle()``.
    """
    return "<script>" + _SCRIPT.replace("STORE", "true" if docs else "false") + "</script>"


def main() -> int:
    start = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    theme = find(start)
    print(json.dumps(asdict(theme) if theme else
                     {"light": FALLBACK_LIGHT, "dark": FALLBACK_DARK, "appearance": "auto", "source": None},
                     indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
