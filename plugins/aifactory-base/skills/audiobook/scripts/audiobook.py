#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["kokoro-onnx==0.6.1", "numpy>=1.26", "pyyaml>=6"]
# ///
"""Narrate long text one chapter at a time, in voices that stay the same throughout.

    uv run audiobook.py audition passage.txt --voices bf_emma,am_puck   # samples to choose from
    uv run audiobook.py check   audio/scripts/01-start.md               # validate, no speech
    uv run audiobook.py render  audio/scripts/01-start.md               # -> audio/out/01-start.mp3
    uv run audiobook.py status                                          # what is missing or stale
    uv run audiobook.py status --recordings site/audio                  # check published recordings
    uv run audiobook.py combine --format m4b                            # one file for the whole book

Run it from the repository's root. --chapters and --audio say where the text and the audio files
live (default: chapters/ and audio/). Voices come only from <audio>/cast.yml.
The speech engines are the podcast skill's.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "podcast" / "scripts"))
import podcast  # noqa: E402
from podcast import ScriptError  # noqa: E402

BITRATE = "64k"
SAME_SPEAKER_PAUSE = 0.55  # seconds between paragraphs
SPEAKER_PAUSE = 0.3
SECTION_PAUSE = 1.4
KEPT_WORDS = 0.9  # below this share of the source's words, the narration is not "as written"


@dataclass(frozen=True)
class Book:
    root: Path
    chapters: Path
    audio: Path

    @property
    def out(self) -> Path:
        return self.audio / "out"


@dataclass(frozen=True)
class Voice:
    name: str
    voice: str
    speed: float = 1.0


@dataclass
class Cast:
    engine: str
    model: str
    voices: dict[str, Voice]  # every accepted label -> voice
    pronounce: dict[str, str]


@dataclass
class Script:
    title: str
    source: str
    sections: list[str] = field(default_factory=list)
    turns: list[podcast.Turn] = field(default_factory=list)


def sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def body(markdown: str) -> str:
    """A chapter without its front matter. Its hash decides whether a recording is current."""
    text = markdown.replace("\r\n", "\n")
    return re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=re.S).strip()


# --- the cast ----------------------------------------------------------------------

def load_cast(path: Path) -> Cast:
    import yaml

    if not path.is_file():
        raise ScriptError(f"{path} is missing: choose the voices first (see the skill's cast step)")
    data = yaml.safe_load(path.read_text("utf-8")) or {}
    unknown = set(data) - {"engine", "model", "narrator", "characters", "minor", "pronounce"}
    if unknown:
        raise ScriptError(f"{path}: unknown keys {', '.join(sorted(map(str, unknown)))}")
    engine = data.get("engine", "kokoro")
    if engine not in podcast.ENGINES:
        raise ScriptError(f"{path}: engine must be one of {', '.join(podcast.ENGINES)}")

    def entry(name: str, value: object) -> Voice:
        if not isinstance(value, dict) or not value.get("voice"):
            raise ScriptError(f"{path}: {name} needs a voice, such as {{ voice: bf_emma }}")
        speed = float(value.get("speed", 1.0))
        if not 0.7 <= speed <= 1.4:
            raise ScriptError(f"{path}: {name} speed must be between 0.7 and 1.4")
        if speed != 1.0 and engine != "kokoro":
            raise ScriptError(f"{path}: per-voice speed works only with the kokoro engine")
        return Voice(name, str(value["voice"]), speed)

    narrator = entry("narrator", data.get("narrator"))
    voices = {"Narrator": narrator}
    used = {narrator.voice: "the narrator"}
    for name, value in (data.get("characters") or {}).items():
        voice = entry(str(name), value)
        if voice.voice in used:
            raise ScriptError(f"{path}: {name} has the same voice as {used[voice.voice]}")
        used[voice.voice] = str(name)
        for label in [str(name), *map(str, value.get("aliases") or [])]:
            if label in voices:
                raise ScriptError(f"{path}: the name {label!r} is used twice")
            voices[label] = voice
    minor = data.get("minor", "narrator")
    voices.setdefault("Minor", narrator if minor == "narrator" else entry("minor", minor))
    pronounce = {str(k): str(v) for k, v in (data.get("pronounce") or {}).items()}
    return Cast(engine, str(data.get("model", "")), voices, pronounce)


def alike(cast: Cast) -> list[str]:
    """Characters a listener may take for the narrator. Kokoro names start with accent and sex."""
    if cast.engine != "kokoro":
        return []
    narrator = cast.voices["Narrator"].voice
    return sorted({f"{v.name} ({v.voice}) has the same accent and sex as the narrator ({narrator})"
                   for v in cast.voices.values()
                   if v.voice != narrator and v.voice[:2] == narrator[:2]})


# --- the narration script ----------------------------------------------------------

def parse(source: str, cast: Cast) -> Script:
    """Front matter (title, source), `## Section` lines, and one `Speaker: words` per line."""
    lines = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group().count("\n"), source,
                   flags=re.S).splitlines()
    if not lines or lines[0].strip() != "---" or "---" not in [x.strip() for x in lines[1:]]:
        raise ScriptError("the script must start with front matter holding `title` and `source`")
    end = next(i for i, x in enumerate(lines[1:], 1) if x.strip() == "---")
    meta = {}
    for line in filter(str.strip, lines[1:end]):
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    if set(meta) != {"title", "source"} or not all(meta.values()):
        raise ScriptError("front matter needs exactly `title` and `source`")
    script = Script(meta["title"], meta["source"])
    labels = sorted(cast.voices, key=len, reverse=True)
    for number, raw in enumerate(lines[end + 1:], end + 2):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("## "):
            script.sections.append(line[3:].strip())
            continue
        label = next((x for x in labels if line.startswith(x + ":")), None)
        if label is None:
            raise ScriptError(f"line {number}: no one in the cast matches {line[:50]!r}. Add the "
                              "speaker to audio/cast.yml, or give the line to Narrator or Minor")
        text = line[len(label) + 1:].strip()
        if not text:
            raise ScriptError(f"line {number}: nothing to say")
        for pattern, what in podcast.UNSPEAKABLE:
            if pattern.search(text):
                raise ScriptError(f"line {number}: contains {what}")
        if not script.sections:
            script.sections.append(script.title)
        script.turns.append(podcast.Turn(label, text, len(script.sections) - 1))
    if not script.turns:
        raise ScriptError("the script has nothing to say")
    silent = set(range(len(script.sections))) - {t.chapter for t in script.turns}
    if silent:
        raise ScriptError(f"section {script.sections[min(silent)]!r} has no lines")
    return script


def words(text: str) -> list[str]:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)|\[\^[^\]]*\]:?|<[^>]+>", " ", text)
    text = re.sub(r"\]\([^)]*\)", " ", text)
    return re.findall(r"[^\W_]+(?:['’][^\W_]+)*", text.lower().replace("’", "'"))


def kept(source: str, script: Script) -> float:
    """Share of the source's words that the narration keeps, in order."""
    before, after = words(source), words(" ".join(t.text for t in script.turns))
    match = difflib.SequenceMatcher(None, before, after, autojunk=False)
    return sum(b.size for b in match.get_matching_blocks()) / max(len(before), 1)


def cast_print(script: Script, cast: Cast) -> str:
    """Changes only when a voice or pronunciation this chapter uses changes."""
    spoken = " ".join(t.text for t in script.turns)
    used = {label: [cast.voices[label].voice, cast.voices[label].speed]
            for label in {t.speaker for t in script.turns}}
    says = {k: v for k, v in cast.pronounce.items() if re.search(rf"(?<!\w){re.escape(k)}(?!\w)",
                                                                spoken)}
    return sha(json.dumps([cast.engine, cast.model, used, says], sort_keys=True))


# --- speech ------------------------------------------------------------------------

def synthesizer(engine: str):
    synth = podcast.ENGINES[engine]()
    if engine != "kokoro":
        return lambda text, voice: synth(text, voice.voice)

    def speak(text: str, voice: Voice) -> bytes:
        if voice.voice not in synth.model.get_voices():
            raise ScriptError(f"unknown Kokoro voice {voice.voice!r}")
        lang = podcast.KOKORO_LANGS.get(voice.voice[:1])
        if lang is None:
            raise ScriptError(f"voice {voice.voice!r}: unsupported Kokoro language")
        audio, rate = synth.model.create(text, voice=voice.voice, speed=voice.speed, lang=lang)
        if rate != podcast.RATE:
            raise ScriptError(f"unexpected sample rate {rate}")
        return (synth.np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()

    return speak


def assemble(script: Script, cast: Cast, synth, cache: Path):
    cache.mkdir(parents=True, exist_ok=True)
    (cache / ".gitignore").write_text("*\n")
    audio, starts, last = bytearray(), [], None
    for number, turn in enumerate(script.turns, 1):
        fresh = turn.chapter == len(starts)
        if last:
            audio += podcast.silence(SECTION_PAUSE if fresh else SAME_SPEAKER_PAUSE
                                     if last == turn.speaker else SPEAKER_PAUSE)
        if fresh:
            starts.append(len(audio) / 2 / podcast.RATE)
        voice = cast.voices[turn.speaker]
        for piece in podcast.chunks(podcast.spoken(turn.text, cast.pronounce)):
            key = sha(json.dumps([cast.engine, cast.model, voice.voice, voice.speed, piece]))
            clip = cache / f"{key}.pcm"
            if not clip.exists():
                partial = clip.with_suffix(".part")
                partial.write_bytes(synth(piece, voice))
                partial.replace(clip)
            audio += clip.read_bytes()
        last = turn.speaker
        print(f"\r{number}/{len(script.turns)} lines", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    ends = starts[1:] + [len(audio) / 2 / podcast.RATE]
    return bytes(audio), list(zip(starts, ends, script.sections))


# --- commands ----------------------------------------------------------------------

def need_ffmpeg() -> None:
    if not shutil.which("ffmpeg"):
        raise ScriptError("ffmpeg is not installed (apt-get install ffmpeg / brew install ffmpeg)")


def load(book: Book, path: Path, cast: Cast) -> tuple[Script, str]:
    script = parse(path.read_text("utf-8"), cast)
    source = book.root / script.source
    if not source.is_file():
        raise ScriptError(f"{path.name}: source {script.source} does not exist")
    return script, body(source.read_text("utf-8"))


def check(book: Book, path: Path, cast: Cast) -> tuple[Script, str]:
    script, text = load(book, path, cast)
    share = kept(text, script)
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
        if args.command == "check":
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
