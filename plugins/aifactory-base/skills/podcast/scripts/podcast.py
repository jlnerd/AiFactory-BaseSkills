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
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

RATE = 24_000  # every engine returns 16-bit mono PCM at this rate
MAX_CHUNK = 400  # characters per synthesis call
WPM = 165  # words per minute as synthesized, before the playback speed-up
SPEED = 1.25  # default playback speed, baked into the MP3

MODEL_BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL_FILES = {
    "kokoro-v1.0.onnx": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}
# First letter of a Kokoro voice name -> language code.
KOKORO_LANGS = {"a": "en-us", "b": "en-gb", "e": "es", "f": "fr-fr", "h": "hi", "i": "it",
                "p": "pt-br"}
DEFAULT_VOICES = {
    "kokoro": ["af_heart", "am_puck", "bf_emma", "bm_george"],
    "openai": ["nova", "onyx", "shimmer", "echo"],
    "elevenlabs": ["EXAVITQu4vr4xnSDxMaL", "iP95p4xoKVk53GoZ742B",
                   "XrExE9yKIg1WjnnlVkGX", "JBFqnCBsd6RMkjVDRZzb"],
}
OPENAI_MODEL = "tts-1-hd"
ELEVENLABS_MODEL = "eleven_multilingual_v2"


class ScriptError(Exception):
    """A problem the user (or the agent writing the script) can fix."""


@dataclass
class Turn:
    speaker: str
    text: str
    chapter: int


@dataclass
class Episode:
    title: str = "Untitled episode"
    speakers: dict[str, str] = field(default_factory=dict)  # name -> voice ("" = default)
    pronounce: dict[str, str] = field(default_factory=dict)
    chapters: list[str] = field(default_factory=list)
    turns: list[Turn] = field(default_factory=list)


# Things a voice would read out literally, so they are errors rather than speech.
UNSPEAKABLE = [
    (re.compile(r"https?://"), "a URL (name the site instead)"),
    (re.compile(r"[`*#]|__"), "Markdown markup"),
    (re.compile(r"\[[^\]]*\]"), "a [bracketed] stage direction or placeholder"),
    (re.compile(r"</?[A-Za-z][^>]*>"), "an XML or HTML tag"),
]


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


def spoken(text: str, pronounce: dict[str, str]) -> str:
    """Apply pronunciation respellings (audio only; the transcript keeps the original)."""
    if not pronounce:
        return text
    keys = "|".join(map(re.escape, sorted(pronounce, key=len, reverse=True)))
    return re.sub(rf"(?<!\w)({keys})(?!\w)", lambda m: pronounce[m.group(1)], text)


def chunks(text: str, limit: int = MAX_CHUNK) -> list[str]:
    """Split a turn at sentence, then clause, then word boundaries."""
    out: list[str] = []
    while len(text) > limit:
        window = text[:limit + 1]
        cut = max((m.end() for m in re.finditer(r"[.!?]\s", window)), default=0)
        cut = cut or max((m.end() for m in re.finditer(r"[,;:]\s", window)), default=0)
        cut = cut or window.rfind(" ") + 1 or limit
        out.append(text[:cut].strip())
        text = text[cut:].strip()
    return out + [text] if text else out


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


# --- speech engines: (text, voice) -> 24 kHz s16le mono PCM ----------------

def _cache_home() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "aifactory-podcast"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def model_path(name: str) -> Path:
    """Download a Kokoro model file once, verifying its pinned SHA-256."""
    path = _cache_home() / name
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {name} (first run only)...", file=sys.stderr)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent)
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        urllib.request.urlretrieve(MODEL_BASE + name, tmp)
        if _sha256(tmp) != MODEL_FILES[name]:
            raise ScriptError(f"{name}: checksum mismatch, not using the download")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    return path


class Kokoro:
    def __init__(self) -> None:
        import numpy
        from kokoro_onnx import Kokoro as Model

        self.np = numpy
        self.model = Model(str(model_path("kokoro-v1.0.onnx")),
                           str(model_path("voices-v1.0.bin")))

    def __call__(self, text: str, voice: str) -> bytes:
        if voice not in self.model.get_voices():
            raise ScriptError(f"unknown Kokoro voice {voice!r}; run `voices` to list them")
        audio, rate = self.model.create(text, voice=voice,
                                        lang=KOKORO_LANGS[voice[0]])
        if rate != RATE:
            raise ScriptError(f"unexpected sample rate {rate}")
        return (self.np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()


def _post(url: str, headers: dict[str, str], body: dict) -> bytes:
    request = urllib.request.Request(
        url, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        detail = error.read(500).decode(errors="replace")
        raise ScriptError(f"speech API returned {error.code}: {detail}") from None


def _key(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ScriptError(f"set {name} to use this engine")
    return value


class OpenAI:
    def __call__(self, text: str, voice: str) -> bytes:
        return _post("https://api.openai.com/v1/audio/speech",
                     {"Authorization": f"Bearer {_key('OPENAI_API_KEY')}"},
                     {"model": OPENAI_MODEL, "input": text, "voice": voice,
                      "response_format": "pcm"})


class ElevenLabs:
    def __call__(self, text: str, voice: str) -> bytes:
        if not re.fullmatch(r"[A-Za-z0-9]+", voice):
            raise ScriptError(f"ElevenLabs voices are IDs, not names: {voice!r}")
        return _post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=pcm_24000",
            {"xi-api-key": _key("ELEVENLABS_API_KEY")},
            {"text": text, "model_id": ELEVENLABS_MODEL})


ENGINES = {"kokoro": Kokoro, "openai": OpenAI, "elevenlabs": ElevenLabs}


# --- assembly ----------------------------------------------------------------------

def silence(seconds: float) -> bytes:
    return b"\x00\x00" * int(RATE * seconds)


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


def ffmetadata(title: str, spans: list[tuple[float, float, str]]) -> str:
    def esc(value: str) -> str:
        return re.sub(r"([=;#\\])", r"\\\1", value)

    out = [";FFMETADATA1", f"title={esc(title)}"]
    for start, end, name in spans:
        out += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(start * 1000)}",
                f"END={int(end * 1000)}", f"title={esc(name)}"]
    return "\n".join(out) + "\n"


def encode(pcm: bytes, metadata: str, target: Path, speed: float, bitrate: str = "96k") -> None:
    """Speed up (pitch unchanged), normalise to -16 LUFS and write an MP3 with chapters.

    `metadata` times must already be on the sped-up timeline.
    """
    with tempfile.TemporaryDirectory() as tmp:
        meta = Path(tmp) / "meta.txt"
        meta.write_text(metadata, encoding="utf-8")
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y",
             "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "pipe:0",
             "-i", str(meta), "-map_metadata", "1", "-map_chapters", "1",
             "-af", f"atempo={speed},loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100",
             "-b:a", bitrate,
             "-f", "mp3", str(target)],
            input=pcm, check=True)


def stamp(seconds: float) -> str:
    minutes, secs = divmod(int(seconds), 60)
    return f"{minutes:02d}:{secs:02d}"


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
