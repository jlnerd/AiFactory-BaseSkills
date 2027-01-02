#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["kokoro-onnx==0.6.1", "numpy>=1.26", "pyyaml>=6"]
# ///
"""Voice a deck's presenter notes, one MP3 per slide with a cue time per sentence.

    uv run narrate.py presentations/my-talk

Uses the podcast skill's speech engines. Kokoro runs locally; openai and elevenlabs
send the notes to that service, so they also need --allow-cloud.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent.parent / "podcast/scripts")]

import build  # noqa: E402
import podcast  # noqa: E402

GAP = 0.35  # seconds between sentences


def speak(say: list[str], synth, voice: str, pronounce: dict) -> tuple[bytes, list[float]]:
    pcm, cues = bytearray(), []
    for number, sentence in enumerate(say):
        if number:
            pcm += podcast.silence(GAP)
        cues.append(round(len(pcm) / 2 / podcast.RATE, 3))
        for chunk in podcast.chunks(podcast.spoken(sentence, pronounce)):
            pcm += synth(chunk, voice)
    return bytes(pcm), cues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("deck", type=Path)
    parser.add_argument("--voice", help="override the template's voice (for samples)")
    parser.add_argument("--allow-cloud", action="store_true")
    parser.add_argument("--slides", help="optional 1-based slide range to voice (e.g. 1-4 or 5,6,7)")
    args = parser.parse_args()
    try:
        meta, slides, _ = build.parse((args.deck / "deck.html").read_text("utf-8"), deck_dir=args.deck)
        selected: set[int] | None = None
        if args.slides:
            selected = set()
            for part in args.slides.split(","):
                part = part.strip()
                if "-" in part:
                    lo, hi = (int(x) for x in part.split("-", 1))
                    selected.update(range(lo, hi + 1))
                elif part:
                    selected.add(int(part))
        template, _ = build.find_template(args.deck.resolve())
        cast = build.load_cast(args.deck, meta)
        engine, voice, pronounce = build.voice_settings(template or {}, meta, cast)
        voice = args.voice or voice
        if engine != "kokoro" and not args.allow_cloud:
            raise build.DeckError(f"{engine} sends the notes to a paid service: confirm with the "
                                  "user, then pass --allow-cloud")
        folder = args.deck / "narration"
        folder.mkdir(exist_ok=True)
        index = folder / "narration.json"
        done = json.loads(index.read_text("utf-8")) if index.is_file() else {}
        current, synth = {}, None
        for number, slide in enumerate(slides, 1):
            if not slide["say"]:
                continue
            key = build.narration_key(slide["say"], engine, voice, pronounce)
            if selected is not None and number not in selected:
                if key in done and (folder / f"{key}.mp3").is_file():
                    current[key] = done[key]
                continue
            if key not in done or not (folder / f"{key}.mp3").is_file():
                synth = synth or podcast.ENGINES[engine]()
                pcm, cues = speak(slide["say"], synth, voice, pronounce)
                subprocess.run(
                    ["ffmpeg", "-loglevel", "error", "-y", "-f", "s16le", "-ar",
                     str(podcast.RATE), "-ac", "1", "-i", "-", "-b:a", "64k",
                     str(folder / f"{key}.mp3")], input=pcm, check=True)
                done[key] = {"cue": cues, "dur": round(len(pcm) / 2 / podcast.RATE, 3)}
                index.write_text(json.dumps(done, indent=1), "utf-8")
                print(f"slide {number}: {done[key]['dur']:.1f} s", flush=True)
            current[key] = done[key]
        if selected is None:
            for old in folder.glob("*.mp3"):
                if old.stem not in current:
                    old.unlink()
            index.write_text(json.dumps(current, indent=1), "utf-8")
        total = sum(item["dur"] for item in current.values())
        print(f"narration: {int(total // 60)}:{int(total % 60):02d} across {len(current)}/{len(slides)} slides", flush=True)
    except (build.DeckError, podcast.ScriptError, OSError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
