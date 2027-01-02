#!/usr/bin/env python3
"""Build a presentation from deck.html and the repository's design template (stdlib only).

    python3 build.py presentations/my-talk              # -> publish folder, or <deck>/dist
    python3 build.py presentations/my-talk --single     # one self-contained HTML file
    python3 build.py presentations/my-talk --style black --out /tmp/sample   # interview samples

In a repository with a VitePress docs site the deck takes the site's light and dark colours
(--style docs samples them before a template exists); "palette": "template" in the template keeps
its own. "colors" may be one palette, or {"light": {...}, "dark": {...}}.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import mimetypes
import re
import shutil
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2] / "experiment-report" / "scripts"))
import docs_theme  # noqa: E402

ASSETS = Path(__file__).resolve().parent.parent / "assets"
TEMPLATE = Path(".claude/presentation/template.json")
SECTION = re.compile(r"<section\b([^>]*)>(.*?)</section>", re.S)
NOTES = re.compile(r'<aside\b[^>]*class="notes"[^>]*>(.*?)</aside>', re.S)
MEDIA = re.compile(r'\b(src|data-clip|poster)="((?:media/|\.\./)[^"]+)"')
FONTS = {
    "inter": "'Inter',-apple-system,system-ui,sans-serif",
    "sans": "system-ui,-apple-system,'Segoe UI',sans-serif",
    "serif": "'Source Serif 4',Georgia,'Times New Roman',serif",
    "mono": "'IBM Plex Mono',ui-monospace,'SF Mono',Menlo,monospace",
}
ARCS = ("claim-and-proof", "reveal", "answer-first", "live-problem")
DEFAULT_SKIP_SECTIONS = ("References", "Bibliography", "Works Cited", "How to Cite", "Sources")
ABBREVS = re.compile(
    r"\b(?:e\.g|i\.e|et al|Fig|Figs|Eq|Eqs|Sec|Secs|Ref|Refs|Tab|vs|cf|approx|Dr|Prof|Ph\.D|Jr|Sr|St|No|Vol)\.$",
    re.I,
)


class DeckError(Exception):
    """A problem the deck author can fix."""


def text_of(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def split_sentences(text: str) -> list[str]:
    """Split prose into sentences while preserving decimals and common abbreviations."""
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    out: list[str] = []
    for part in parts:
        if not part:
            continue
        if out and ABBREVS.search(out[-1]):
            out[-1] = f"{out[-1]} {part}"
        else:
            out.append(part)
    return out


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
        return value[1:-1]
    return value


def parse_cast_yaml(text: str) -> dict:
    """Parse the subset of cast.yml used by audiobook/text-to-speech (stdlib only)."""
    result: dict = {"pronounce": {}}
    section = None
    for raw in text.splitlines():
        line = raw.split(" #", 1)[0].rstrip()
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0:
            section = None
            if ":" not in stripped:
                continue
            key, val = stripped.split(":", 1)
            key, val = key.strip(), val.strip()
            if key == "engine" and val:
                result["engine"] = _unquote(val)
            elif key == "narrator":
                if val.startswith("{") and val.endswith("}"):
                    for pair in val[1:-1].split(","):
                        if ":" in pair:
                            pk, pv = pair.split(":", 1)
                            if pk.strip() == "voice":
                                result["voice"] = _unquote(pv)
                else:
                    section = "narrator"
            elif key == "pronounce":
                section = "pronounce"
        elif section == "narrator" and ":" in stripped:
            pk, pv = stripped.split(":", 1)
            if pk.strip() == "voice":
                result["voice"] = _unquote(pv)
        elif section == "pronounce" and ":" in stripped:
            pk, pv = stripped.split(":", 1)
            pk = _unquote(pk)
            pv = _unquote(pv)
            if pk:
                result["pronounce"][pk] = pv
    return result


def load_cast(deck_dir: Path | None, meta: dict) -> dict:
    """Load an optional cast.yml referenced from deck metadata."""
    ref = meta.get("cast")
    if not ref or deck_dir is None:
        return {}
    path = (deck_dir / ref).resolve()
    if not path.is_file():
        raise DeckError(f"missing cast file: {ref}")
    return parse_cast_yaml(path.read_text("utf-8"))


def _clean_spoken_markdown(text: str) -> str:
    """Convert a Markdown prose block into clean spoken text."""
    # Remove HTML wrapper blocks like <div class="paper-meta">...</div>
    text = re.sub(r"<div\b[^>]*>.*?</div>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<figure\b[^>]*>.*?</figure>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    # Remove Markdown image embeds and table rows
    kept = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("![") or (s.startswith("|") and s.endswith("|")):
            continue
        if re.fullmatch(r"[-*_]{3,}", s):
            continue
        kept.append(line)
    text = "\n".join(kept)
    # Strip Pandoc-style citations like [@foo; @bar] and standalone @citekey
    text = re.sub(r"\s*\[@[^\]]+\]", "", text)
    text = re.sub(r"(?<!\w)@[A-Za-z0-9:_-]+", "", text)
    # Markdown links [label](url) -> label
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    # Unwrap simple LaTeX text wrappers and math delimiters
    text = re.sub(r"\\(?:text|mathrm|mathit|mathbf)\{([^{}]*)\}", r"\1", text)
    text = re.sub(r"\\(?:,|;|!|quad)", " ", text)
    text = re.sub(r"\\sim\b", "approximately ", text)
    text = re.sub(r"\\times\b", " times ", text)
    text = re.sub(r"\\ge\b", "at least ", text)
    text = re.sub(r"\\le\b", "at most ", text)
    text = re.sub(r"\\to\b", " to ", text)
    text = re.sub(r"\\mu\b", "micro", text)
    text = re.sub(r"\$([^$]+)\$", r"\1", text)
    # Strip remaining HTML tags and Markdown emphasis/list markers
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", text, flags=re.M)
    text = re.sub(r"[`*_]{1,3}", "", text)
    text = html.unescape(text)
    return " ".join(text.split())


def _section_key(heading: str) -> str:
    """Extract a stable short key from a Markdown heading (e.g. '2.1', '3A', 'Abstract')."""
    clean = re.sub(r"\s*\$[^$]*\$", "", heading).strip()
    m = re.match(r"^(\d+(?:\.\d+)*[A-Za-z]?)\b", clean)
    return m.group(1) if m else clean


def parse_transcript(text: str) -> list[dict]:
    """Split a Markdown transcript/paper into ordered sections with cleaned spoken text."""
    text = re.sub(r"^---\s*\n.*?\n---\s*\n", "", text, count=1, flags=re.S)
    matches = list(re.finditer(r"^(#{1,6})\s+(.+?)\s*$", text, flags=re.M))
    if not matches:
        spoken = _clean_spoken_markdown(text)
        return [{"level": 1, "heading": "Document", "key": "Document",
                 "text": spoken, "words": len(spoken.split())}] if spoken else []
    sections = []
    for idx, m in enumerate(matches):
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        heading = _clean_spoken_markdown(m.group(2))
        spoken = _clean_spoken_markdown(text[start:end])
        sections.append({
            "level": len(m.group(1)),
            "heading": heading,
            "key": _section_key(m.group(2)),
            "text": spoken,
            "words": len(spoken.split()),
        })
    return sections


def _match_section(selector: str, sections: list[dict]) -> dict | None:
    sel = html.unescape(selector).strip()
    if not sel:
        return None
    low = sel.lower()
    for sec in sections:
        if sec["key"].lower() == low or sec["heading"].lower() == low:
            return sec
    for sec in sections:
        if low in sec["heading"].lower():
            return sec
    return None


def _is_skipped(section: dict, skip_names: tuple[str, ...]) -> bool:
    h = section["heading"].lower()
    k = section["key"].lower()
    return any(s.lower() in (h, k) or h.startswith(s.lower()) for s in skip_names)


def coverage_report(sections: list[dict], used_keys: list[str],
                    skip_names: tuple[str, ...] = DEFAULT_SKIP_SECTIONS) -> dict:
    """Compute section and word coverage against a canonical source transcript."""
    eligible = [s for s in sections if s["words"] > 0 and not _is_skipped(s, skip_names)]
    counts: dict[str, int] = {}
    for k in used_keys:
        counts[k] = counts.get(k, 0) + 1
    covered = [s for s in eligible if s["key"] in counts]
    unmapped = [s for s in eligible if s["key"] not in counts]
    duplicates = [k for k, c in counts.items() if c > 1]
    total_words = sum(s["words"] for s in eligible)
    covered_words = sum(s["words"] for s in covered)
    pct = (100.0 * covered_words / total_words) if total_words else 100.0
    return {
        "eligible_sections": len(eligible),
        "covered_sections": len(covered),
        "total_words": total_words,
        "covered_words": covered_words,
        "word_pct": round(pct, 1),
        "unmapped": [f"{s['key']} ({s['heading']})" for s in unmapped],
        "duplicates": duplicates,
    }


def parse(source: str, deck_dir: Path | None = None) -> tuple[dict, list[dict], dict | None]:
    """Return the deck metadata, its slides, and an optional transcript coverage report."""
    source = re.sub(r"<!--.*?-->", "", source, flags=re.S)
    found = re.search(r'<script[^>]*id="deck-meta"[^>]*>(.*?)</script>', source, re.S)
    meta = json.loads(found.group(1)) if found else {}
    transcript_sections: list[dict] = []
    if meta.get("source"):
        if deck_dir is None:
            raise DeckError("deck-meta 'source' requires a deck_dir")
        src_path = (deck_dir / meta["source"]).resolve()
        if not src_path.is_file():
            raise DeckError(f"missing source transcript: {meta['source']}")
        transcript_sections = parse_transcript(src_path.read_text("utf-8"))
    slides = []
    used_keys: list[str] = []
    for number, (attrs, body) in enumerate(SECTION.findall(source), 1):
        if "<section" in body:
            raise DeckError(f"slide {number}: sections cannot be nested")
        attr = dict(re.findall(r'([\w-]+)="([^"]*)"', attrs))
        notes = NOTES.search(body)
        note_text = text_of(notes.group(1)) if notes else ""
        visual_only = attr.get("data-visual-only", "").lower() == "true"
        bound_parts: list[str] = []
        if attr.get("data-source-section"):
            if not transcript_sections:
                raise DeckError(f"slide {number}: data-source-section requires deck-meta 'source'")
            for selector in attr["data-source-section"].split(","):
                matched = _match_section(selector, transcript_sections)
                if matched is None:
                    raise DeckError(f"slide {number}: source section not found: {selector.strip()!r}")
                used_keys.append(matched["key"])
                if matched["text"]:
                    bound_parts.append(matched["text"])
        if note_text:
            bound_parts.append(note_text)
        say = " ".join(bound_parts).strip()
        if not say and not visual_only:
            raise DeckError(f"slide {number}: no presenter notes (<aside class=\"notes\">)")
        heading = re.search(r"<h[12]\b[^>]*>(.*?)</h[12]>", body, re.S)
        slides.append({
            "cls": attr.get("class", ""),
            "title": attr.get("data-title") or (text_of(heading.group(1)) if heading else ""),
            "hold": float(attr.get("data-hold", 0)),
            "body": NOTES.sub("", body).strip(),
            "say": split_sentences(say) if say else [],
            "visual_only": visual_only,
        })
    if not slides:
        raise DeckError("no <section> slides found")
    report = None
    if transcript_sections:
        skip = tuple(meta.get("skip_sections", DEFAULT_SKIP_SECTIONS))
        report = coverage_report(transcript_sections, used_keys, skip)
    return meta, slides, report


def find_template(deck_dir: Path) -> tuple[dict | None, Path | None]:
    """Find the repository's design template by walking up from the deck."""
    for folder in [deck_dir, *deck_dir.parents]:
        if (folder / TEMPLATE).is_file():
            return json.loads((folder / TEMPLATE).read_text("utf-8")), folder
    return None, None


def voice_settings(template: dict, meta: dict, cast: dict | None = None) -> tuple[str, str, dict]:
    """Merge narration settings: template defaults -> cast.yml -> deck-meta overrides."""
    narration = template.get("narration", {})
    cast = cast or {}
    engine = meta.get("engine") or cast.get("engine") or narration.get("engine", "kokoro")
    voice = meta.get("voice") or cast.get("voice") or narration.get("voice", "af_heart")
    pronounce = {
        **template.get("pronounce", {}),
        **cast.get("pronounce", {}),
        **meta.get("pronounce", {}),
    }
    return engine, voice, pronounce


def narration_key(say: list[str], engine: str, voice: str, pronounce: dict) -> str:
    """Name a slide's audio by everything that changes how it sounds."""
    blob = json.dumps([say, engine, voice, pronounce], sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def data_uri(path: Path) -> str:
    kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"


def output_dir(deck_dir: Path, template: dict, root: Path | None, out: Path | None,
               paper: bool = False) -> Path:
    """Pick the output folder, refusing a docs/ folder until publishing is allowed."""
    publish = template.get("publish", {})
    # A published paper's deck is always published with it; that opens no other deck.
    allowed = paper or publish.get("public_ok") is True
    if out is None:
        if allowed and root:
            out = root / publish.get("path", "docs/presentations") / deck_dir.name
        else:
            out = deck_dir / "dist"
    out = out.resolve()
    inside = out.relative_to(root).parts if root and out.is_relative_to(root) else out.parts
    if "docs" in inside and not allowed:
        raise DeckError(
            f"{out} is inside docs/, which a Pages site may publish to everyone. Ask the user, "
            f"then set publish.public_ok to true in {TEMPLATE}, or build somewhere else."
        )
    return out


def _checked(colors: dict) -> dict:
    """A template palette, refused unless every value is a hex colour."""
    for name, value in colors.items():
        if not re.fullmatch(r"[\w-]+", name):
            raise DeckError(f"template colour name {name!r} may hold only letters, digits and -")
        if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{3,8}", value):
            raise DeckError(f"template colour {name!r} must be a hex value, not {value!r}")
    return colors


def choose_colors(template: dict, theme: docs_theme.DocsTheme | None,
                  style: str | None) -> tuple[dict, dict | None, str, str, bool]:
    """(light, dark, appearance, source, from the docs site); ``dark`` is None for one fixed theme."""
    colors = template.get("colors", {})
    paired = set(colors) == {"light", "dark"}
    use_docs = style == "docs" or (style is None and theme and template.get("palette") != "template")
    if use_docs:
        extra = {} if paired else _checked(colors)
        light, dark = ({**extra, **{name[2:]: palette[key] for key, name in docs_theme.DECK_NAMES.items()}}
                       for palette in (theme.light, theme.dark))
        appearance, source = theme.appearance, f"the docs site ({theme.source})"
    else:
        source = f"the {style} preset" if style else "the template"
        if paired:
            light, dark, appearance = _checked(colors["light"]), _checked(colors["dark"]), "auto"
            if set(light) != set(dark):
                raise DeckError("template colors.light and colors.dark must name the same colours")
        else:
            light, dark, appearance = _checked(colors), None, "fixed"
    if appearance in ("force-light", "force-dark"):
        light, dark = (dark if appearance == "force-dark" else light), None
    return light, dark, appearance, source, bool(use_docs)


def _is_dark(color: str) -> bool:
    digits = color.lstrip("#")
    digits = "".join(c * 2 for c in digits) if len(digits) < 6 else digits
    red, green, blue = (int(digits[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue < 128


def style_css(template: dict, light: dict, dark: dict | None) -> str:
    names = {name: f"--{name}" for name in light}
    if dark:
        palettes = docs_theme.theme_css(light, dark, names)
    else:
        palettes = ":root{" + docs_theme.css_variables(light, names) + "}"
    fonts = template.get("fonts", {})
    pairs = [f"--{slot}:{FONTS[fonts.get(slot, 'inter')]}" for slot in ("head", "body")]
    faces = "".join(
        "@font-face{font-family:'Inter';font-weight:100 900;font-display:block;"
        f"src:url({data_uri(path)}) format('woff2');unicode-range:{span}}}"
        for path, span in (
            (ASSETS / "fonts/inter-latin-wght-normal.woff2", "U+0000-00FF,U+2000-22FF"),
            (ASSETS / "fonts/inter-latin-ext-wght-normal.woff2", "U+0100-02FF"),
            (ASSETS / "fonts/inter-greek-wght-normal.woff2", "U+0370-03FF"),
        )
    )
    return faces + palettes + ":root{" + ";".join(pairs) + "}" + (ASSETS / "engine/deck.css").read_text("utf-8")


def render(meta: dict, slides: list[dict], template: dict, audio: list[dict | None],
           colors: tuple[dict, dict | None, str, str, bool]) -> str:
    title = html.escape(meta.get("title") or slides[0]["title"] or "Presentation")
    arc = meta.get("arc", template.get("arc", ARCS[0]))
    if arc not in ARCS:
        raise DeckError(f"unknown arc {arc!r}; use one of {', '.join(ARCS)}")
    head = "head-gradient" if template.get("headline") == "gradient" else ""
    sections = "".join(f'<section class="s {s["cls"]}">{s["body"]}</section>' for s in slides)
    data = {"slides": [
        {"say": s["say"], "hold": s["hold"], **(a or {"cue": [], "dur": 0, "audio": ""})}
        for s, a in zip(slides, audio)
    ]}
    buttons = "".join(
        f'<button style="flex:{a["dur"] if a else 1}" aria-label="Go to slide {n}"><i></i></button>'
        for n, a in enumerate(audio, 1)
    )
    light, dark, appearance, _, docs = colors
    root_attrs, script, toggle = "", "", ""
    if dark:
        root_attrs = (f' data-report-theme="{docs_theme.starting_theme(appearance)}"'
                      f' data-appearance="{appearance}"')
        script = docs_theme.head_script(docs)
        if appearance != "force-auto":
            toggle = '<button id="theme" onclick="reportTheme.toggle()">Light / dark</button>'
    else:  # one theme: name it, so light and dark image pairs still pick the right one
        mode = (appearance.removeprefix("force-") if appearance.startswith("force-")
                else "dark" if _is_dark(light.get("bg", "#000")) else "light")
        root_attrs = f' data-report-theme="{mode}"'
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    player = (ASSETS / "engine/player.js").read_text("utf-8")
    return f"""<!DOCTYPE html>
<html lang="{html.escape(meta.get('lang', 'en'))}"{root_attrs}><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>{style_css(template, light, dark)}</style>{script}</head>
<body><main><div class="deckbox arc-{arc} {head}" aria-label="{title}">
<div class="stagewrap"><div class="stage">{sections}</div><div class="cc" hidden></div></div>
<div class="prog">{buttons}</div>
<div class="bar"><button class="play">Play</button><button class="prev" aria-label="Previous slide">‹</button><span class="num"></span><button class="next" aria-label="Next slide">›</button><select class="spd" aria-label="Playback speed"><option value="0.75">0.75×</option><option value="1" selected>1×</option><option value="1.25">1.25×</option><option value="1.5">1.5×</option><option value="1.75">1.75×</option><option value="2">2×</option></select><span class="sp"></span><button class="ccb" aria-pressed="false">Captions</button><button class="nb" aria-pressed="true">Notes</button>{toggle}<button class="fs">Full screen</button></div>
<div class="notes"><b>Presenter notes</b><p></p></div></div></main>
<script type="application/json" id="deck-data">{payload}</script>
<script>{player}</script></body></html>
"""


def check_slide_markup(slides: list[dict], css: str) -> list[str]:
    """Flag slide body classes that are not defined in deck.css."""
    known = set(re.findall(r"\.([a-zA-Z_][\w-]*)", css))
    known |= {
        "t-title", "t-evidence", "t-close", "t-body", "at", "in",
        "light", "dark", "left", "win", "nums", "hot", "cur", "done",
        "full", "wide", "xl", "tight", "paper-fig",
    }
    warnings = []
    for n, s in enumerate(slides, 1):
        unknown = sorted({
            cls
            for attr in re.findall(r'\bclass="([^"]+)"', s["body"])
            for cls in attr.split()
            if cls not in known
        })
        if unknown:
            warnings.append(f"slide {n}: undefined CSS class(es) {', '.join(unknown)}")
    return warnings


def _print_coverage(report: dict) -> None:
    print(
        f"coverage: {report['covered_sections']}/{report['eligible_sections']} sections, "
        f"{report['covered_words']}/{report['total_words']} words ({report['word_pct']}%)",
        file=sys.stderr,
    )
    if report["unmapped"]:
        print(f"coverage: unmapped sections: {', '.join(report['unmapped'])}", file=sys.stderr)
    if report["duplicates"]:
        print(f"coverage: duplicate bindings: {', '.join(report['duplicates'])}", file=sys.stderr)


def build(deck_dir: Path, style: str | None = None, out: Path | None = None,
          single: bool = False, paper: bool = False) -> Path:
    deck_dir = deck_dir.resolve()
    meta, slides, report = parse((deck_dir / "deck.html").read_text("utf-8"), deck_dir=deck_dir)
    template, root = find_template(deck_dir)
    theme = docs_theme.find(deck_dir)
    if style == "docs":
        if theme is None:
            raise DeckError("--style docs needs a VitePress docs site, and none was found")
        if template is None:
            template = json.loads((ASSETS / "styles/black.json").read_text("utf-8"))
    elif style:
        preset = json.loads((ASSETS / "styles" / f"{style}.json").read_text("utf-8"))
        template = {**(template or {}), **{k: preset[k] for k in ("colors", "fonts", "headline")}}
    if template is None:
        raise DeckError(f"no {TEMPLATE} in this repository: run the first-time interview")
    out = output_dir(deck_dir, template, root, out, paper)
    cast = load_cast(deck_dir, meta)
    engine, voice, pronounce = voice_settings(template, meta, cast)
    index = deck_dir / "narration/narration.json"
    spoken = json.loads(index.read_text("utf-8")) if index.is_file() else {}
    audio, keys = [], []
    for slide in slides:
        if not slide["say"]:
            audio.append(None)
            keys.append("")
            continue
        key = narration_key(slide["say"], engine, voice, pronounce)
        audio.append({**spoken[key], "audio": f"media/{key}.mp3"} if key in spoken else None)
        keys.append(key)
    missing = [n for n, (s, a) in enumerate(zip(slides, audio), 1) if s["say"] and a is None]
    if missing:
        print(f"warning: slides {missing} are not narrated; run narrate.py", file=sys.stderr)

    deck_css = (ASSETS / "engine/deck.css").read_text("utf-8")
    for w in check_slide_markup(slides, deck_css):
        print(f"warning: {w}", file=sys.stderr)

    wanted = {ref for s in slides for _, ref in MEDIA.findall(s["body"])}
    files: dict[str, Path] = {}
    out_refs: dict[str, str] = {}
    for ref in wanted:
        path = (deck_dir / ref).resolve()
        if ref.startswith("media/"):
            if not path.is_file() or not path.is_relative_to(deck_dir):
                raise DeckError(f"missing media file: {ref}")
            out_refs[ref] = ref
            files[ref] = path
        else:
            if not path.is_file() or (root and not path.is_relative_to(root)):
                raise DeckError(f"missing media file: {ref}")
            digest = hashlib.sha256(str(path).encode()).hexdigest()[:8]
            mapped = f"media/ext-{digest}-{path.name}"
            out_refs[ref] = mapped
            files[mapped] = path
    for a, k in zip(audio, keys):
        if a:
            nar_path = deck_dir / "narration" / f"{k}.mp3"
            if not nar_path.is_file() or not nar_path.resolve().is_relative_to(deck_dir):
                raise DeckError(f"missing media file: {a['audio']}")
            files[a["audio"]] = nar_path

    def resolve(ref: str) -> str:
        mapped = out_refs.get(ref, ref)
        return data_uri(files[mapped]) if single else mapped

    for slide in slides:
        slide["body"] = MEDIA.sub(
            lambda m: f'{"src" if m[1] == "data-clip" else m[1]}="{resolve(m[2])}"', slide["body"]
        )
    for item in audio:
        if item:
            item["audio"] = resolve(item["audio"])
    out.mkdir(parents=True, exist_ok=True)
    if not single:
        shutil.rmtree(out / "media", ignore_errors=True)
        (out / "media").mkdir()
        for ref, path in files.items():
            target = out / ref
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    target = out / "index.html"
    colors = choose_colors(template, theme, style)
    print(f"colours: from {colors[3]}", file=sys.stderr)
    if report is not None:
        _print_coverage(report)
    target.write_text(render(meta, slides, template, audio, colors), "utf-8")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("deck", type=Path, help="folder holding deck.html")
    parser.add_argument("--style", choices=["docs", *sorted(p.stem for p in (ASSETS / "styles").glob("*.json"))])
    parser.add_argument("--out", type=Path)
    parser.add_argument("--paper", action="store_true",
                        help="the deck of a paper on the Pages site: publish it without publish.public_ok")
    parser.add_argument("--single", action="store_true", help="embed all media in one file")
    args = parser.parse_args()
    try:
        print(build(args.deck, args.style, args.out, args.single, args.paper))
    except (DeckError, OSError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
