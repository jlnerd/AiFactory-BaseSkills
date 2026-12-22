#!/usr/bin/env python3
"""Build a presentation from deck.html and the repository's design template (stdlib only).

    python3 build.py presentations/my-talk              # -> publish folder, or <deck>/dist
    python3 build.py presentations/my-talk --single     # one self-contained HTML file
    python3 build.py presentations/my-talk --style black --out /tmp/sample   # interview samples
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

ASSETS = Path(__file__).resolve().parent.parent / "assets"
TEMPLATE = Path(".claude/presentation/template.json")
SECTION = re.compile(r"<section\b([^>]*)>(.*?)</section>", re.S)
NOTES = re.compile(r'<aside\b[^>]*class="notes"[^>]*>(.*?)</aside>', re.S)
MEDIA = re.compile(r'\b(src|data-clip|poster)="(media/[^"]+)"')
FONTS = {
    "inter": "'Inter',-apple-system,system-ui,sans-serif",
    "sans": "system-ui,-apple-system,'Segoe UI',sans-serif",
    "serif": "'Source Serif 4',Georgia,'Times New Roman',serif",
    "mono": "'IBM Plex Mono',ui-monospace,'SF Mono',Menlo,monospace",
}
ARCS = ("claim-and-proof", "reveal", "answer-first", "live-problem")


class DeckError(Exception):
    """A problem the deck author can fix."""


def text_of(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def parse(source: str) -> tuple[dict, list[dict]]:
    """Return the deck metadata and its slides."""
    source = re.sub(r"<!--.*?-->", "", source, flags=re.S)
    found = re.search(r'<script[^>]*id="deck-meta"[^>]*>(.*?)</script>', source, re.S)
    meta = json.loads(found.group(1)) if found else {}
    slides = []
    for number, (attrs, body) in enumerate(SECTION.findall(source), 1):
        if "<section" in body:
            raise DeckError(f"slide {number}: sections cannot be nested")
        notes = NOTES.search(body)
        say = text_of(notes.group(1)) if notes else ""
        if not say:
            raise DeckError(f"slide {number}: no presenter notes (<aside class=\"notes\">)")
        attr = dict(re.findall(r'([\w-]+)="([^"]*)"', attrs))
        heading = re.search(r"<h[12]\b[^>]*>(.*?)</h[12]>", body, re.S)
        slides.append({
            "cls": attr.get("class", ""),
            "title": attr.get("data-title") or (text_of(heading.group(1)) if heading else ""),
            "hold": float(attr.get("data-hold", 0)),
            "body": NOTES.sub("", body).strip(),
            "say": re.split(r"(?<=[.!?])\s+", say),
        })
    if not slides:
        raise DeckError("no <section> slides found")
    return meta, slides


def find_template(deck_dir: Path) -> tuple[dict | None, Path | None]:
    """Find the repository's design template by walking up from the deck."""
    for folder in [deck_dir, *deck_dir.parents]:
        if (folder / TEMPLATE).is_file():
            return json.loads((folder / TEMPLATE).read_text("utf-8")), folder
    return None, None


def voice_settings(template: dict, meta: dict) -> tuple[str, str, dict]:
    narration = template.get("narration", {})
    pronounce = {**template.get("pronounce", {}), **meta.get("pronounce", {})}
    return narration.get("engine", "kokoro"), narration.get("voice", "af_heart"), pronounce


def narration_key(say: list[str], engine: str, voice: str, pronounce: dict) -> str:
    """Name a slide's audio by everything that changes how it sounds."""
    blob = json.dumps([say, engine, voice, pronounce], sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:16]


def data_uri(path: Path) -> str:
    kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    return f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"


def output_dir(deck_dir: Path, template: dict, root: Path | None, out: Path | None) -> Path:
    """Pick the output folder, refusing a docs/ folder until publishing is allowed."""
    publish = template.get("publish", {})
    allowed = publish.get("public_ok") is True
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


def style_css(template: dict) -> str:
    colors = template["colors"]
    for name, value in colors.items():
        if not re.fullmatch(r"#[0-9a-fA-F]{3,8}", value):
            raise DeckError(f"template colour {name!r} must be a hex value, not {value!r}")
    fonts = template.get("fonts", {})
    pairs = [f"--{name}:{value}" for name, value in colors.items()]
    pairs += [f"--{slot}:{FONTS[fonts.get(slot, 'inter')]}" for slot in ("head", "body")]
    faces = "".join(
        "@font-face{font-family:'Inter';font-weight:100 900;font-display:block;"
        f"src:url({data_uri(path)}) format('woff2');unicode-range:{span}}}"
        for path, span in (
            (ASSETS / "fonts/inter-latin-wght-normal.woff2", "U+0000-00FF,U+2000-22FF"),
            (ASSETS / "fonts/inter-latin-ext-wght-normal.woff2", "U+0100-02FF"),
            (ASSETS / "fonts/inter-greek-wght-normal.woff2", "U+0370-03FF"),
        )
    )
    return faces + ":root{" + ";".join(pairs) + "}" + (ASSETS / "engine/deck.css").read_text("utf-8")


def render(meta: dict, slides: list[dict], template: dict, audio: list[dict | None]) -> str:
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
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    player = (ASSETS / "engine/player.js").read_text("utf-8")
    return f"""<!DOCTYPE html>
<html lang="{html.escape(meta.get('lang', 'en'))}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<style>{style_css(template)}</style></head>
<body><main><div class="deckbox arc-{arc} {head}" aria-label="{title}">
<div class="stagewrap"><div class="stage">{sections}</div><div class="cc" hidden></div></div>
<div class="prog">{buttons}</div>
<div class="bar"><button class="play">Play</button><button class="prev" aria-label="Previous slide">‹</button><span class="num"></span><button class="next" aria-label="Next slide">›</button><span class="sp"></span><button class="ccb" aria-pressed="false">Captions</button><button class="nb" aria-pressed="true">Notes</button><button class="fs">Full screen</button></div>
<div class="notes"><b>Presenter notes</b><p></p></div></div></main>
<script type="application/json" id="deck-data">{payload}</script>
<script>{player}</script></body></html>
"""


def build(deck_dir: Path, style: str | None = None, out: Path | None = None,
          single: bool = False) -> Path:
    deck_dir = deck_dir.resolve()
    meta, slides = parse((deck_dir / "deck.html").read_text("utf-8"))
    template, root = find_template(deck_dir)
    if style:
        preset = json.loads((ASSETS / "styles" / f"{style}.json").read_text("utf-8"))
        template = {**(template or {}), **{k: preset[k] for k in ("colors", "fonts", "headline")}}
    if template is None:
        raise DeckError(f"no {TEMPLATE} in this repository: run the first-time interview")
    out = output_dir(deck_dir, template, root, out)
    engine, voice, pronounce = voice_settings(template, meta)
    index = deck_dir / "narration/narration.json"
    spoken = json.loads(index.read_text("utf-8")) if index.is_file() else {}
    audio, keys = [], []
    for slide in slides:
        key = narration_key(slide["say"], engine, voice, pronounce)
        audio.append({**spoken[key], "audio": f"media/{key}.mp3"} if key in spoken else None)
        keys.append(key)
    missing = [n for n, a in enumerate(audio, 1) if a is None]
    if missing:
        print(f"warning: slides {missing} are not narrated; run narrate.py", file=sys.stderr)

    wanted = {ref for s in slides for _, ref in MEDIA.findall(s["body"])}
    files = {ref: deck_dir / ref for ref in wanted}
    files |= {a["audio"]: deck_dir / "narration" / f"{k}.mp3" for a, k in zip(audio, keys) if a}
    for ref, path in files.items():
        if not path.is_file() or not path.resolve().is_relative_to(deck_dir):
            raise DeckError(f"missing media file: {ref}")

    def resolve(ref: str) -> str:
        return data_uri(files[ref]) if single else ref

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
    target.write_text(render(meta, slides, template, audio), "utf-8")
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("deck", type=Path, help="folder holding deck.html")
    parser.add_argument("--style", choices=sorted(p.stem for p in (ASSETS / "styles").glob("*.json")))
    parser.add_argument("--out", type=Path)
    parser.add_argument("--single", action="store_true", help="embed all media in one file")
    args = parser.parse_args()
    try:
        print(build(args.deck, args.style, args.out, args.single))
    except (DeckError, OSError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
