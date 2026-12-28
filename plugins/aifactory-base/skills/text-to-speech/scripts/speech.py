"""The shared speech library of the `text-to-speech` skill: engines, casts, narration and audio.

`tts.py` (pages), the `audiobook` skill (books) and the `podcast` skill (conversations) all use it.
"""

from __future__ import annotations

import difflib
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


BITRATE = "64k"
SAME_SPEAKER_PAUSE = 0.55  # seconds between paragraphs
SPEAKER_PAUSE = 0.3
SECTION_PAUSE = 1.4
KEPT_WORDS = 0.9  # below this share of the source's words, the narration is not "as written"
# The player that `tts.py player` puts on a page. It is not part of the page's text.
PLAYER = re.compile(r"\n<!-- tts-player -->.*?<!-- /tts-player -->\n", re.S)


class ScriptError(Exception):
    """A problem the user (or the agent writing the script) can fix."""


@dataclass
class Turn:
    speaker: str
    text: str
    chapter: int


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


# Things a voice would read out literally, so they are errors rather than speech.
UNSPEAKABLE = [
    (re.compile(r"https?://"), "a URL (name the site instead)"),
    (re.compile(r"[`*#]|__"), "Markdown markup"),
    (re.compile(r"\[[^\]]*\]"), "a [bracketed] stage direction or placeholder"),
    (re.compile(r"</?[A-Za-z][^>]*>"), "an XML or HTML tag"),
]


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


def silence(seconds: float) -> bytes:
    return b"\x00\x00" * int(RATE * seconds)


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


def sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def body(markdown: str) -> str:
    """A chapter without its front matter. Its hash decides whether a recording is current."""
    text = markdown.replace("\r\n", "\n")
    text = PLAYER.sub("", text)  # adding a player must not make the recording out of date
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
    if engine not in ENGINES:
        raise ScriptError(f"{path}: engine must be one of {', '.join(ENGINES)}")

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
        for pattern, what in UNSPEAKABLE:
            if pattern.search(text):
                raise ScriptError(f"line {number}: contains {what}")
        if not script.sections:
            script.sections.append(script.title)
        script.turns.append(Turn(label, text, len(script.sections) - 1))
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
    synth = ENGINES[engine]()
    if engine != "kokoro":
        return lambda text, voice: synth(text, voice.voice)

    def speak(text: str, voice: Voice) -> bytes:
        if voice.voice not in synth.model.get_voices():
            raise ScriptError(f"unknown Kokoro voice {voice.voice!r}")
        lang = KOKORO_LANGS.get(voice.voice[:1])
        if lang is None:
            raise ScriptError(f"voice {voice.voice!r}: unsupported Kokoro language")
        audio, rate = synth.model.create(text, voice=voice.voice, speed=voice.speed, lang=lang)
        if rate != RATE:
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
            audio += silence(SECTION_PAUSE if fresh else SAME_SPEAKER_PAUSE
                                     if last == turn.speaker else SPEAKER_PAUSE)
        if fresh:
            starts.append(len(audio) / 2 / RATE)
        voice = cast.voices[turn.speaker]
        for piece in chunks(spoken(turn.text, cast.pronounce)):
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
    ends = starts[1:] + [len(audio) / 2 / RATE]
    return bytes(audio), list(zip(starts, ends, script.sections))


def need_ffmpeg() -> None:
    if not shutil.which("ffmpeg"):
        raise ScriptError("ffmpeg is not installed (apt-get install ffmpeg / brew install ffmpeg)")
