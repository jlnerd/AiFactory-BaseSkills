#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["kokoro-onnx==0.6.1", "numpy>=1.26", "pyyaml>=6"]
# ///
"""Narrate long text one chapter at a time, in voices that stay the same throughout.

    uv run audiobook.py draft   chapters/01-start.md                    # -> audio/scripts/01-start.md
    uv run audiobook.py audition passage.txt --voices bf_emma,am_puck   # samples to choose from
    uv run audiobook.py check   audio/scripts/01-start.md               # validate, no speech
    uv run audiobook.py render  audio/scripts/01-start.md               # -> audio/out/01-start.mp3
    uv run audiobook.py status                                          # what is missing or stale
    uv run audiobook.py status --recordings site/audio                  # check published recordings
    uv run audiobook.py combine --format m4b                            # one file for the whole book

Run it from the repository's root. --chapters and --audio say where the text and the audio files
live (default: chapters/ and audio/). Voices come only from <audio>/cast.yml.
Speech, casts and the page converter are the text-to-speech skill's.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(SKILLS / "text-to-speech" / "scripts"), str(SKILLS / "podcast" / "scripts")]
import pages  # noqa: E402
import podcast  # noqa: E402
from speech import (BITRATE, KEPT_WORDS, Cast, Script, ScriptError, Voice, alike, assemble,  # noqa: E402,F401
                    body, cast_print, kept, load_cast, need_ffmpeg, parse, sha, synthesizer, words)


@dataclass(frozen=True)
class Book:
    root: Path
    chapters: Path
    audio: Path

    @property
    def out(self) -> Path:
        return self.audio / "out"


# --- commands ----------------------------------------------------------------------

def load(book: Book, path: Path, cast: Cast) -> tuple[Script, str]:
    script = parse(path.read_text("utf-8"), cast)
    source = book.root / script.source
    if not source.is_file():
        raise ScriptError(f"{path.name}: source {script.source} does not exist")
    return script, body(source.read_text("utf-8"))


def draft(book: Book, chapter: Path, cast: Cast, references: str = "skip") -> Path:
    """Write a chapter's narration script from its text and the notes for it."""
    notes = book.audio / "notes" / chapter.with_suffix(".yml").name
    made = pages.narrate(chapter, cast, pages.load_notes(notes), source=chapter.as_posix(),
                         references=references)
    if made.pending:
        raise ScriptError(f"{chapter} needs your words. Add these to {notes}:\n\n"
                          + pages.describe(made.pending))
    target = book.audio / "scripts" / chapter.with_suffix(".md").name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(made.script, "utf-8")
    print(target)
    return target


def check(book: Book, path: Path, cast: Cast) -> tuple[Script, str]:
    script, text = load(book, path, cast)
    has_refs = any(pages.is_references_heading(s) for s in script.sections)
    compared = text if has_refs else pages.strip_references(text)
    share = kept(compared, script)
    speakers = sorted({t.speaker for t in script.turns})
    count = sum(len(t.text.split()) for t in script.turns)
    print(f"{path.name}: {count} words, about {count / podcast.WPM:.0f} min, "
          f"speakers: {', '.join(speakers)}; keeps {share:.0%} of the chapter's words")
    if share < KEPT_WORDS:
        print(f"warning: under {KEPT_WORDS:.0%}. Compare the script with the chapter: words may "
              "have been dropped or rewritten", file=sys.stderr)
    return script, text


def render(book: Book, path: Path, cast: Cast, synth=None) -> Path:
    need_ffmpeg()
    script, text = check(book, path, cast)
    out = book.out
    pcm, spans = assemble(script, cast, synth or synthesizer(cast.engine), out / ".clips")
    stem = Path(script.source).stem
    target = out / f"{stem}.mp3"
    podcast.encode(pcm, podcast.ffmetadata(script.title, spans), target, 1.0, BITRATE)
    transcript = [script.title, ""]
    for turn in script.turns:
        who = "" if cast.voices[turn.speaker] is cast.voices["Narrator"] else f"{turn.speaker}: "
        transcript += [who + turn.text, ""]
    (out / f"{stem}.txt").write_text("\n".join(transcript), "utf-8")
    seconds = len(pcm) / 2 / podcast.RATE
    (out / f"{stem}.json").write_text(json.dumps({
        "title": script.title, "source": script.source, "script": path.name,
        "seconds": round(seconds, 1), "text_sha256": sha(text),
        "script_sha256": sha(path.read_text("utf-8")),
        "cast_sha256": cast_print(script, cast)}, indent=2) + "\n", "utf-8")
    print(f"{target}  ({podcast.stamp(seconds)}, {target.stat().st_size / 1e6:.1f} MB)")
    return target


def survey(book: Book, cast: Cast,
           recordings: Path | None = None) -> list[tuple[str, str, dict]]:
    """(chapter, problem or "", recording) for every chapter, in order."""
    rows = []
    # The title page is narrated from back-cover.md, beside the audio folder, and comes first.
    front = book.audio.parent / "back-cover.md"
    # A site's index.md is its contents page, not a chapter.
    chapters = sorted(p for p in book.chapters.glob("*.md") if p.stem != "index")
    for chapter in [front, *chapters] if chapters and (book.root / front).is_file() else chapters:
        record = (recordings or book.out) / f"{chapter.stem}.json"
        if not record.is_file() or not record.with_suffix(".mp3").is_file():
            rows.append((chapter.stem, "not recorded", {}))
            continue
        data, problem = json.loads(record.read_text("utf-8")), ""
        path = book.audio / "scripts" / data["script"]
        if data["text_sha256"] != sha(body(chapter.read_text("utf-8"))):
            problem = "the chapter changed since it was recorded"
        elif not path.is_file() or data["script_sha256"] != sha(path.read_text("utf-8")):
            problem = "the narration script changed since it was recorded"
        elif data["cast_sha256"] != cast_print(parse(path.read_text("utf-8"), cast), cast):
            problem = "the cast changed since it was recorded"
        rows.append((chapter.stem, problem, data))
    if not rows:
        raise ScriptError(f"no chapters found in {book.chapters}")
    return rows


def combine(book: Book, cast: Cast, kind: str, title: str, author: str,
            cover: Path | None) -> Path:
    need_ffmpeg()
    rows = survey(book, cast)
    problems = [f"  {name}: {problem}" for name, problem, _ in rows if problem]
    if problems:
        raise ScriptError("not combining, because some recordings are not ready:\n"
                          + "\n".join(problems))
    out = book.out
    target = book.audio / f"audiobook.{kind}"
    with tempfile.TemporaryDirectory() as tmp:
        spans, start, parts = [], 0.0, []
        for index, (name, _, data) in enumerate(rows):
            part = Path(tmp) / f"{index:04d}.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out / f"{name}.mp3"), "-ac",
                            "1", "-ar", "44100", "-af", "apad=pad_dur=1.5", str(part)], check=True)
            length = float(subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                 str(part)], check=True, capture_output=True, text=True).stdout)
            spans.append((start, start + length, data["title"]))
            start += length
            parts.append(part)
        listing, meta = Path(tmp) / "list.txt", Path(tmp) / "meta.txt"
        listing.write_text("".join(f"file '{p}'\n" for p in parts))
        header, _, chapters = podcast.ffmetadata(title, spans).partition("[CHAPTER]")
        artist = re.sub(r"([=;#\\])", r"\\\1", author)
        meta.write_text(f"{header}artist={artist}\n[CHAPTER]{chapters}", "utf-8")
        command = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                   "-i", str(meta)]
        if cover:
            command += ["-i", str(cover), "-map", "0:a", "-map", "2:v", "-c:v", "copy",
                        "-disposition:v:0", "attached_pic"]
        else:
            command += ["-map", "0:a"]
        codec = ["-c:a", "aac", "-f", "ipod"] if kind == "m4b" else ["-c:a", "libmp3lame"]
        subprocess.run(command + ["-map_metadata", "1", "-map_chapters", "1", *codec, "-b:a",
                                  BITRATE, str(target)], check=True)
    print(f"{target}  ({start / 3600:.1f} h, {len(rows)} chapters, "
          f"{target.stat().st_size / 1e6:.1f} MB)")
    return target


def audition(path: Path, names: list[str], out: Path, engine: str) -> None:
    need_ffmpeg()
    synth = synthesizer(engine)
    text = " ".join(body(path.read_text("utf-8")).split())
    out.mkdir(parents=True, exist_ok=True)
    for name in names:
        pcm = b"".join(synth(piece, Voice(name, name)) for piece in podcast.chunks(text))
        target = out / f"{name}.mp3"
        podcast.encode(pcm, podcast.ffmetadata(name, []), target, 1.0, BITRATE)
        print(target)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--chapters", type=Path, default=Path("chapters"))
    parser.add_argument("--audio", type=Path, default=Path("audio"))
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "render"):
        sub.add_parser(name).add_argument("script", type=Path)
    draft_cmd = sub.add_parser("draft")
    draft_cmd.add_argument("chapter", type=Path)
    draft_cmd.add_argument("--references", choices=pages.REFERENCES_MODES, default="skip",
                           help="how to handle References / Bibliography / Works Cited / How to "
                                "Cite / Sources sections: skip (default), summary (ask for a "
                                "high-level highlight in notes), or read verbatim")
    status = sub.add_parser("status")
    status.add_argument("--recordings", type=Path,
                        help="check these recordings, such as a published audio/ folder, "
                             "instead of <audio>/out")
    join = sub.add_parser("combine")
    join.add_argument("--format", choices=("m4b", "mp3"), default="m4b")
    join.add_argument("--title")
    join.add_argument("--author")
    join.add_argument("--cover", type=Path, help="a JPEG or PNG")
    test = sub.add_parser("audition")
    test.add_argument("text", type=Path)
    test.add_argument("--voices", required=True, help="comma-separated voice names")
    test.add_argument("--out", type=Path, help="default: <audio>/auditions")
    test.add_argument("--engine", choices=podcast.ENGINES, default="kokoro")
    args = parser.parse_args(argv)
    try:
        if args.command == "audition":
            audition(args.text, args.voices.split(","), args.out or args.audio / "auditions",
                     args.engine)
            return 0
        book = Book(Path.cwd(), args.chapters, args.audio)
        cast = load_cast(book.audio / "cast.yml")
        if args.command == "draft":
            draft(book, args.chapter, cast, args.references)
        elif args.command == "check":
            check(book, args.script, cast)
        elif args.command == "render":
            render(book, args.script, cast)
        elif args.command == "status":
            for warning in alike(cast):
                print(f"warning: {warning}", file=sys.stderr)
            if args.recordings and not args.recordings.is_dir():
                raise ScriptError(f"{args.recordings} is not a folder")
            rows = survey(book, cast, args.recordings)
            for name, problem, data in rows:
                print(f"{name}: {problem or 'ready, ' + podcast.stamp(data['seconds'])}")
            return int(any(problem for _, problem, _ in rows))
        else:
            import yaml

            path = book.audio.parent / "book.yml"
            info = (yaml.safe_load(path.read_text("utf-8")) or {}) if path.is_file() else {}
            title, author = args.title or info.get("title"), args.author or info.get("author")
            if not title or not author:
                raise ScriptError("give --title and --author, or set them in book.yml")
            combine(book, cast, args.format, str(title), str(author), args.cover)
    except (ScriptError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
