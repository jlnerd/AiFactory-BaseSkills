#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["kokoro-onnx==0.6.1", "numpy>=1.26"]
# ///
"""Render a two-host (or solo, or panel) podcast script to an MP3 with chapters.

    uv run podcast.py check  episode.md          # validate and estimate length
    uv run podcast.py render episode.md          # speech -> episode.mp3 + transcript
    uv run podcast.py voices                     # list voices per engine

The default engine, Kokoro, runs locally and needs no API key. The `openai` and
`elevenlabs` engines send the script text to that service.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

# Engines and audio belong to the text-to-speech skill; the names are re-exported for callers.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "text-to-speech" / "scripts"))
from speech import (DEFAULT_VOICES, ENGINES, KOKORO_LANGS, MAX_CHUNK, RATE, UNSPEAKABLE, WPM,  # noqa: E402,F401
                    ElevenLabs, Kokoro, OpenAI, ScriptError, Turn, chunks, encode, ffmetadata,
                    model_path, silence, spoken, stamp)

SPEED = 1.25  # default playback speed, baked into the MP3


@dataclass
class Episode:
    title: str = "Untitled episode"
    speakers: dict[str, str] = field(default_factory=dict)  # name -> voice ("" = default)
    pronounce: dict[str, str] = field(default_factory=dict)
    chapters: list[str] = field(default_factory=list)
    turns: list[Turn] = field(default_factory=list)


def _pairs(value: str, key: str, line_no: int) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in filter(None, (part.strip() for part in value.split(","))):
        name, _, val = item.partition("=")
        if not name.strip() or (key == "pronounce" and not val.strip()):
            raise ScriptError(f"line {line_no}: bad {key} entry {item!r}")
        out[name.strip()] = val.strip()
    return out


def parse(source: str) -> Episode:
    """Parse the script format described in references/script-format.md."""
    episode = Episode()
    lines = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group().count("\n"), source,
                   flags=re.DOTALL).splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        for start, line in enumerate(lines[1:], 1):
            if line.strip() == "---":
                break
            key, sep, value = line.partition(":")
            key, value = key.strip(), value.strip()
            if not line.strip():
                continue
            if key == "title" and sep:
                episode.title = value
            elif key == "speakers" and sep:
                episode.speakers = _pairs(value, key, start + 1)
            elif key == "pronounce" and sep:
                episode.pronounce.update(_pairs(value, key, start + 1))
            else:
                raise ScriptError(f"line {start + 1}: unknown front matter {line!r}")
        else:
            raise ScriptError("front matter is not closed with ---")
        start += 1
    if not episode.speakers:
        raise ScriptError("front matter needs `speakers: Name=voice, Name=voice`")

    for line_no, raw in enumerate(lines[start:], start + 1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("## "):
            episode.chapters.append(line[3:].strip())
            continue
        name, sep, text = line.partition(":")
        text = text.strip()
        if not sep or name not in episode.speakers:
            raise ScriptError(
                f"line {line_no}: expected `## Chapter` or `<speaker>: words` "
                f"(speakers: {', '.join(episode.speakers)}), got {line[:60]!r}")
        if not text:
            raise ScriptError(f"line {line_no}: empty turn")
        for pattern, what in UNSPEAKABLE:
            if pattern.search(text):
                raise ScriptError(f"line {line_no}: contains {what}")
        if not episode.chapters:
            episode.chapters.append(episode.title)
        episode.turns.append(Turn(name, text, len(episode.chapters) - 1))
    if not episode.turns:
        raise ScriptError("the script has no spoken turns")
    silent = set(range(len(episode.chapters))) - {turn.chapter for turn in episode.turns}
    if silent:
        raise ScriptError(f"chapter {episode.chapters[min(silent)]!r} has no turns")
    return episode


def assign_voices(episode: Episode, engine: str) -> dict[str, str]:
    taken = {voice for voice in episode.speakers.values() if voice}
    spare = iter(v for v in DEFAULT_VOICES[engine] if v not in taken)
    voices = {}
    for name, voice in episode.speakers.items():
        voices[name] = voice or next(spare, DEFAULT_VOICES[engine][0])
        if engine == "kokoro" and voices[name][:1] not in KOKORO_LANGS:
            raise ScriptError(f"voice {voices[name]!r}: unsupported Kokoro language; "
                              "use `voices` to list them or pick a cloud engine")
    return voices


# --- assembly ----------------------------------------------------------------------

def assemble(episode: Episode, voices: dict[str, str], synth, engine: str,
             cache: Path) -> tuple[bytes, list[tuple[float, float, str]]]:
    """Synthesize every turn (cached, so re-renders only redo edited lines) and join them."""
    cache.mkdir(parents=True, exist_ok=True)
    (cache / ".gitignore").write_text("*\n")
    audio = bytearray()
    starts: list[float] = []
    for index, turn in enumerate(episode.turns, 1):
        new_chapter = turn.chapter == len(starts)
        if index > 1:
            audio += silence(0.9 if new_chapter else 0.3)
        if new_chapter:
            starts.append(len(audio) / 2 / RATE)
        voice = voices[turn.speaker]
        for piece in chunks(spoken(turn.text, episode.pronounce)):
            key = json.dumps([engine, voice, piece])
            cached = cache / (hashlib.sha256(key.encode()).hexdigest() + ".pcm")
            if not cached.exists():
                partial = cached.with_suffix(".part")
                partial.write_bytes(synth(piece, voice))
                partial.replace(cached)
            audio += cached.read_bytes()
        print(f"\r{index}/{len(episode.turns)} turns", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    ends = starts[1:] + [len(audio) / 2 / RATE]
    spans = list(zip(starts, ends, episode.chapters))
    return bytes(audio), spans


def transcript(episode: Episode, spans: list[tuple[float, float, str]]) -> str:
    out = [f"# {episode.title}", ""]
    chapter = -1
    heads = iter(spans)
    for turn in episode.turns:
        if turn.chapter != chapter:
            chapter = turn.chapter
            start, _, name = next(heads)
            out += [f"## {name} ({stamp(start)})", ""]
        out += [f"**{turn.speaker}:** {turn.text}", ""]
    return "\n".join(out)


def render(script: Path, out_dir: Path, engine: str, speed: float) -> None:
    episode = parse(script.read_text(encoding="utf-8"))
    voices = assign_voices(episode, engine)
    if not shutil.which("ffmpeg"):
        raise ScriptError("ffmpeg is not installed (apt-get install ffmpeg / brew install ffmpeg)")
    out_dir.mkdir(parents=True, exist_ok=True)
    pcm, spans = assemble(episode, voices, ENGINES[engine](), engine, out_dir / ".turns")
    spans = [(start / speed, end / speed, name) for start, end, name in spans]
    target = out_dir / f"{script.stem}.mp3"
    encode(pcm, ffmetadata(episode.title, spans), target, speed)
    (out_dir / f"{script.stem}.transcript.md").write_text(transcript(episode, spans),
                                                          encoding="utf-8")
    seconds = len(pcm) / 2 / RATE / speed
    print(f"{target}  ({stamp(seconds)}, {target.stat().st_size / 1e6:.1f} MB, "
          f"{len(spans)} chapters)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    check_cmd = sub.add_parser("check", help="validate a script and estimate its length")
    check_cmd.add_argument("script", type=Path)
    render_cmd = sub.add_parser("render", help="render a script to MP3")
    render_cmd.add_argument("script", type=Path)
    render_cmd.add_argument("--out", type=Path, help="output folder (default: the script's)")
    render_cmd.add_argument("--engine", choices=ENGINES, default="kokoro")
    for cmd in (check_cmd, render_cmd):
        cmd.add_argument("--speed", type=float, default=SPEED,
                         help=f"playback speed baked into the audio (default: {SPEED})")
    sub.add_parser("voices", help="list voices")
    args = parser.parse_args(argv)

    try:
        if args.command != "voices" and not 0.5 <= args.speed <= 2.0:
            raise ScriptError("--speed must be between 0.5 and 2.0")
        if args.command == "voices":
            import numpy

            names = sorted(numpy.load(model_path("voices-v1.0.bin")).keys())
            print("kokoro:", " ".join(n for n in names if n[0] in KOKORO_LANGS))
            for engine in ("openai", "elevenlabs"):
                print(f"{engine} (defaults):", " ".join(DEFAULT_VOICES[engine]))
        elif args.command == "check":
            episode = parse(args.script.read_text(encoding="utf-8"))
            words = sum(len(t.text.split()) for t in episode.turns)
            print(f"ok: {len(episode.turns)} turns, {len(episode.chapters)} chapters, "
                  f"{words} words, about {words / (WPM * args.speed):.0f} min at {args.speed}x")
        else:
            render(args.script, args.out or args.script.parent, args.engine, args.speed)
    except (ScriptError, OSError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
