"""The shared speech library of the `text-to-speech` skill: engines, casts, narration and audio.

`tts.py` (pages), the `audiobook` skill (books) and the `podcast` skill (conversations) all use it.
"""

from __future__ import annotations

import difflib
import functools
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
    (re.compile(r"\\"), "a backslash / raw LaTeX command"),
]


PRONUNCIATIONS_PATH = Path(__file__).resolve().parent / "pronunciations.yml"
ROMAN_VALUES = {"I": "1", "II": "2", "III": "3", "IV": "4", "V": "5", "VI": "6", "VII": "7",
                "VIII": "8"}
_ROMAN_PART = r"(?:VIII|VII|VI|IV|V|III|II|I)"
_COMPOUND_WORDS = (
    r"nitrides?|arsenides?|phosphides?|antimonides?|oxides?|sulfides?|selenides?|tellurides?|"
    r"halides?|chalcogenides?|semiconductors?|alloys?"
)
_ELEMENTS = r"(?:N|P|As|Sb|Bi|O|S|Se|Te)"

# Composable SI unit grammar (prefix × base unit, optional exponent, optional /denominator ratio).
SI_PREFIXES = {
    "f": "femto", "p": "pico", "n": "nano", "µ": "micro", "μ": "micro", "u": "micro",
    "m": "milli", "c": "centi", "k": "kilo", "M": "mega", "G": "giga", "T": "tera",
}
SI_BASE_UNITS: dict[str, tuple[str, str]] = {
    "m": ("meter", "meters"),
    "s": ("second", "seconds"),
    "Hz": ("hertz", "hertz"),
    "W": ("watt", "watts"),
    "A": ("amp", "amps"),
    "V": ("volt", "volts"),
    "eV": ("electronvolt", "electronvolts"),
    "Ω": ("ohm", "ohms"),
    "g": ("gram", "grams"),
    "L": ("liter", "liters"),
    "Pa": ("pascal", "pascals"),
    "J": ("joule", "joules"),
    "N": ("newton", "newtons"),
    "F": ("farad", "farads"),
    "H": ("henry", "henries"),
    "T": ("tesla", "teslas"),
    "K": ("kelvin", "kelvin"),
    "B": ("byte", "bytes"),
    "bit": ("bit", "bits"),
    "bps": ("bits per second", "bits per second"),
}
_BARE_UNAMBIGUOUS = {"Hz", "eV", "Ω", "Pa", "bit", "bps"}
_U_ALLOWED_BASES = {"m", "s", "W", "A", "V", "g", "L", "F", "H", "J", "T", "Pa", "K", "Ω"}
_C_ALLOWED_BASES = {"m", "L"}
_EXPONENTS: dict[str, str] = {
    "²": "square ", "^2": "square ",
    "³": "cubic ", "^3": "cubic ",
    "⁻¹": "inverse ", "^-1": "inverse ",
    "⁻²": "per square ", "^-2": "per square ",
    "⁻³": "per cubic ", "^-3": "per cubic ",
}
_SUPERSCRIPT_TRANS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_DOC_REFS = {
    "Fig.": "Figure", "Figs.": "Figures",
    "Eq.": "Equation", "Eqs.": "Equations",
    "Tab.": "Table", "Tabs.": "Tables",
}

_DOPING_PREFIX = re.compile(r"(?<!\w)([npi])-(?=[A-Z])")
_SCI_NOTATION = re.compile(
    r"(?<![A-Za-z0-9_])(\d+(?:\.\d+)?)?[ \t]*(?:[×x][ \t]*10(?:\^(-?\d+)|([⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+)))"
    r"(?![A-Za-z0-9_])"
)
_SCI_TEN_POW = re.compile(
    r"(?<![A-Za-z0-9_])10(?:\^(-?\d+)|([⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+))(?![A-Za-z0-9_])"
)
_SCI_E = re.compile(
    r"(?<![A-Za-z0-9_])(\d+(?:\.\d+)?)[eE]([+-]?\d+)(?![A-Za-z0-9_])"
)
_DOC_REF_RE = re.compile(r"(?<!\w)(Figs?\.|Eqs?\.|Tabs?\.)[ \t]+(?=\d)")
_SECTION_REF = re.compile(r"§[ \t]*(?=\d)")
_TILDE_APPROX = re.compile(r"(?<!\w)~[ \t]*(?=[+\-−$£€¥]?(?:\d|\.\d))")
_APPROX_SIGN = re.compile(r"≈[ \t]*")
_MUCH_LESS = re.compile(r"≪[ \t]*")
_MUCH_GREATER = re.compile(r"≫[ \t]*")
_LE_SIGN = re.compile(r"(?:≤|<=)[ \t]*")
_GE_SIGN = re.compile(r"(?:≥|>=)[ \t]*")
_PM_SIGN = re.compile(r"±[ \t]*")
_BY_SIGN = re.compile(r"(?<![A-Za-z0-9_])(\d+(?:\.\d+)?)[ \t]*[×x][ \t]*(\d+(?:\.\d+)?)(?![A-Za-z0-9_])")
_ROMAN_WORD = re.compile(
    rf"(?<!\w)(VIII|VII|VI|IV|V|III|II)[-\u2013]({_COMPOUND_WORDS})(?!\w)", re.I
)
_ROMAN_CHAIN = re.compile(
    rf"(?<!\w)({_ROMAN_PART}(?:[-\u2013]{_ROMAN_PART})+)(s?)(?!\w)"
)
_ROMAN_ELEMENT = re.compile(
    rf"(?<!\w)(VIII|VII|VI|IV|V|III|II)[-\u2013]({_ELEMENTS})(?!\w)"
)
# Unknown vowel-less (and Y-less) all-caps initialisms, 2–6 letters, optional plural 's'.
_VOWELLESS_ACRONYM = re.compile(r"(?<!\w)([B-DF-HJ-NP-TV-XZ]{2,6})(s?)(?!\w)")
_SKIP_CONSONANT_WORDS = {"ST", "RD", "LN", "VS", "JR", "SR", "MR", "DR", "MS"}
_AUDIT_STOP_WORDS = {
    "a", "an", "at", "by", "do", "go", "if", "in", "is", "it", "no", "of", "on", "or", "so",
    "to", "up", "us", "we", "am", "pm", "and", "are", "but", "for", "has", "had", "not", "now",
    "out", "per", "the", "was", "who", "all", "any", "can", "day", "days", "may", "new", "one",
    "two", "six", "ten", "use", "via", "way", "yet", "its", "our", "more", "less", "than",
    "that", "this", "with", "from", "into", "over", "when", "were", "will", "each", "both",
    "most", "some", "such", "here", "then", "them", "they", "have", "been", "year", "only",
    "also", "used", "made", "time", "well", "very", "just", "like", "even", "much", "many",
    "high", "low", "long", "wide", "deep", "near", "far", "top", "end", "deg", "fold", "bit",
    "bits", "byte", "ohm", "ohms", "watt", "amp", "volt", "bar", "mol", "ppm", "ppb", "rpm",
    "fps", "dpi", "ppi", "cal", "kcal", "px", "pt", "em", "hr", "hrs",
}
_BARE_DEGREE = re.compile(r"(?<![A-Za-z0-9_])(-?\d+(?:,\d{3})*(?:\.\d+)?)[ \t]*°(?![CF]\b|[A-Za-z])")
_AUDIT_SYMBOL = re.compile(r"[\\~≈±×≤≥≪≫µμΩ°§→←∞\u0370-\u03ff\u2070-\u209f\u00b2\u00b3\u00b9]")
_AUDIT_ALL_CAPS = re.compile(r"(?<!\w)[A-Z]{2,}(?:s)?(?!\w)")
_AUDIT_MIXED_TECH = re.compile(
    r"(?<!\w)(?:[A-Za-z]+[0-9]+[A-Za-z0-9_-]*|[A-Za-z]*[a-z][A-Z][A-Za-z0-9]*)(?!\w)"
)
_AUDIT_NUM_UNIT = re.compile(r"(?<![A-Za-z0-9_])\d+(?:\.\d+)?[ \t]+([A-Za-z]{1,4})(?!\w)")


def _resolve_single_unit(token: str, special_units: dict[str, tuple[str, str]],
                         allow_bare: bool = False) -> tuple[str, str] | None:
    """Resolve one unit token (with optional exponent), e.g. 'cm⁻³', 'mA', 'K', '°C'."""
    if token in special_units:
        return special_units[token]
    exp_word = ""
    core = token
    for exp_sym in ("⁻¹", "⁻²", "⁻³", "^-1", "^-2", "^-3", "²", "³", "^2", "^3"):
        if token.endswith(exp_sym):
            exp_word = _EXPONENTS[exp_sym]
            core = token[:-len(exp_sym)]
            break
    base_pair: tuple[str, str] | None = None
    if core in special_units:
        base_pair = special_units[core]
    elif core in SI_BASE_UNITS and (allow_bare or exp_word or core in _BARE_UNAMBIGUOUS):
        base_pair = SI_BASE_UNITS[core]
    elif len(core) >= 2 and core[0] in SI_PREFIXES and core[1:] in SI_BASE_UNITS:
        prefix, base = core[0], core[1:]
        if not ((prefix == "u" and base not in _U_ALLOWED_BASES)
                or (prefix == "c" and base not in _C_ALLOWED_BASES)):
            pword = SI_PREFIXES[prefix]
            sing, plur = SI_BASE_UNITS[base]
            base_pair = (pword + sing, pword + plur)
    if base_pair is None:
        return None
    if not exp_word:
        return base_pair
    sing, plur = base_pair
    if exp_word.startswith("per "):
        return (exp_word + sing, exp_word + sing)
    return (exp_word + sing, exp_word + plur)


@functools.lru_cache(maxsize=1)
def load_pronunciations() -> tuple[dict[str, tuple[str, str]], dict[str, str]]:
    """Load the shared special units and curated terms index from pronunciations.yml."""
    if not PRONUNCIATIONS_PATH.is_file():
        return {}, {}
    try:
        import yaml
    except ImportError:
        return {}, {}
    data = yaml.safe_load(PRONUNCIATIONS_PATH.read_text("utf-8")) or {}
    units: dict[str, tuple[str, str]] = {}
    for key, val in (data.get("units") or {}).items():
        if isinstance(val, (list, tuple)) and len(val) == 2:
            units[str(key)] = (str(val[0]), str(val[1]))
    terms = {str(k): str(v) for k, v in (data.get("terms") or {}).items()}
    return units, terms


def _key_pattern(keys: dict[str, str]) -> re.Pattern:
    parts = []
    for k in sorted(keys, key=len, reverse=True):
        esc = re.escape(k)
        left = r"(?<!\w)" if re.match(r"\w", k) else ""
        right = r"(?!\w)" if re.search(r"\w$", k) else ""
        parts.append(f"{left}{esc}{right}")
    return re.compile("|".join(parts))


@functools.lru_cache(maxsize=1)
def _compiled_defaults():
    special_units, terms = load_pronunciations()
    base_keys = sorted(set(SI_BASE_UNITS) | set(special_units), key=len, reverse=True)
    prefix_chars = "".join(re.escape(p) for p in SI_PREFIXES)
    base_alt = "|".join(re.escape(b) for b in base_keys)
    exp_alt = "|".join(re.escape(e) for e in sorted(_EXPONENTS, key=len, reverse=True))
    unit_atom = rf"(?:[{prefix_chars}]?(?:{base_alt}))(?:{exp_alt})?"
    full_unit = rf"{unit_atom}(?:/{unit_atom})?"
    range_unit_re = re.compile(
        rf"(?<![A-Za-z0-9_])(-?\d+(?:,\d{{3}})*(?:\.\d+)?)[ \t]*[–-][ \t]*"
        rf"(-?\d+(?:,\d{{3}})*(?:\.\d+)?)[ \t\u00a0\u2009\u202f]*({full_unit})(?![A-Za-z0-9_])"
    )
    unit_re = re.compile(
        rf"(?<![A-Za-z0-9_])(-?\d+(?:,\d{{3}})*(?:\.\d+)?)"
        rf"[ \t\u00a0\u2009\u202f]*({full_unit})(?![A-Za-z0-9_])"
    )
    term_re = _key_pattern(terms) if terms else None
    return range_unit_re, unit_re, special_units, term_re, terms


def _is_one(number: str) -> bool:
    clean = number.replace(",", "")
    return "." not in clean and abs(int(clean)) == 1


def _singular_for_denom(word: str) -> str:
    return word.replace("degrees ", "degree ")


def _format_unit(unit: str, singular: bool, special_units: dict[str, tuple[str, str]]) -> str | None:
    if "/" in unit:
        num_u, den_u = unit.split("/", 1)
        num_pair = _resolve_single_unit(num_u, special_units, allow_bare=True)
        den_pair = _resolve_single_unit(den_u, special_units, allow_bare=True)
        if num_pair is None or den_pair is None:
            return None
        num_word = num_pair[0] if singular else num_pair[1]
        den_word = _singular_for_denom(den_pair[0])
        return f"{num_word} per {den_word}"
    pair = _resolve_single_unit(unit, special_units, allow_bare=False)
    if pair is None:
        return None
    return pair[0] if singular else pair[1]


def _exp_words(raw_exp: str) -> str:
    exp = raw_exp.translate(_SUPERSCRIPT_TRANS)
    if exp.startswith("-"):
        return f"minus {exp[1:]}"
    if exp.startswith("+"):
        return exp[1:]
    return exp


def _roman_sub(match: re.Match) -> str:
    num = ROMAN_VALUES.get(match.group(1).upper())
    if num is None:
        return match.group(0)
    return f"{num} {match.group(2).lower()}"


def _roman_chain_sub(match: re.Match) -> str:
    parts = re.split(r"[-\u2013]", match.group(1))
    digits = [ROMAN_VALUES[p] for p in parts]
    return " ".join(digits) + match.group(2)


def _roman_element_sub(match: re.Match) -> str:
    return f"{ROMAN_VALUES[match.group(1)]} {match.group(2)}"


def _vowelless_sub(match: re.Match) -> str:
    word, suffix = match.group(1), match.group(2)
    if word in _SKIP_CONSONANT_WORDS:
        return match.group(0)
    return " ".join(word) + suffix


def _normalize_grammars(text: str, range_unit_re: re.Pattern, unit_re: re.Pattern,
                        special_units: dict[str, tuple[str, str]]) -> str:
    # Document references and section marks
    text = _SECTION_REF.sub("section ", text)
    text = _DOC_REF_RE.sub(lambda m: f"{_DOC_REFS[m.group(1)]} ", text)
    # Scientific notation before × / range rules
    text = _SCI_NOTATION.sub(
        lambda m: (f"{m.group(1)} times 10 to the {_exp_words(m.group(2) or m.group(3))}"
                   if m.group(1) else f"10 to the {_exp_words(m.group(2) or m.group(3))}"),
        text,
    )
    text = _SCI_TEN_POW.sub(
        lambda m: f"10 to the {_exp_words(m.group(1) or m.group(2))}", text
    )
    text = _SCI_E.sub(
        lambda m: f"{m.group(1)} times 10 to the {_exp_words(m.group(2))}", text
    )
    # Comparison / math operators
    text = _TILDE_APPROX.sub("approximately ", text)
    text = _APPROX_SIGN.sub("approximately ", text)
    text = _MUCH_LESS.sub("much less than ", text)
    text = _MUCH_GREATER.sub("much greater than ", text)
    text = _LE_SIGN.sub("at most ", text)
    text = _GE_SIGN.sub("at least ", text)
    text = _PM_SIGN.sub("plus or minus ", text)
    text = _BY_SIGN.sub(r"\1 by \2", text)
    # Roman-numeral compounds
    text = _ROMAN_WORD.sub(_roman_sub, text)
    text = _ROMAN_CHAIN.sub(_roman_chain_sub, text)
    text = _ROMAN_ELEMENT.sub(_roman_element_sub, text)

    # Ranges followed by a recognized unit (e.g., "400–550 nm" -> "400 to 550 nanometers")
    def range_unit_sub(m: re.Match) -> str:
        low, high, unit = m.group(1), m.group(2), m.group(3)
        word = _format_unit(unit, singular=False, special_units=special_units)
        return m.group(0) if word is None else f"{low} to {high} {word}"

    text = range_unit_re.sub(range_unit_sub, text)

    # Number + unit (SI prefix × base unit, exponents, /denominator ratios, special units)
    def unit_sub(m: re.Match) -> str:
        number, unit = m.group(1), m.group(2)
        word = _format_unit(unit, singular=_is_one(number), special_units=special_units)
        return m.group(0) if word is None else f"{number} {word}"

    text = unit_re.sub(unit_sub, text)
    text = _BARE_DEGREE.sub(
        lambda m: f"{m.group(1)} {'degree' if _is_one(m.group(1)) else 'degrees'}",
        text,
    )
    return text


def spoken(text: str, pronounce: dict[str, str] | None = None) -> str:
    """Apply pronunciation respellings (audio only; the transcript keeps the original).

    Precedence (highest to lowest):
      1. Explicit entries in `pronounce` (from `cast.yml`)
      2. Shared curated entries in `pronunciations.yml`
      3. Composable grammars (doping prefixes, doc refs, scientific notation, operators,
         Roman-numeral compounds, ranges, and SI unit/exponent/ratio expansion)
      4. Heuristic spelling for unknown vowel-less acronyms (e.g., PWM -> P W M)
    """
    range_unit_re, unit_re, special_units, term_re, terms = _compiled_defaults()
    saved_cast: list[str] = []
    saved_terms: list[str] = []

    if pronounce:
        def stash_cast(m: re.Match) -> str:
            key = m.group(0)
            val = pronounce[key]
            nxt = text[m.end():m.end() + 1]
            if key in ("≈", "~") and val and not val[-1].isspace() and nxt.isdigit():
                val += " "
            saved_cast.append(val)
            return f"\x00C{len(saved_cast) - 1}\x00"

        text = _key_pattern(pronounce).sub(stash_cast, text)

    # Separate doping/layer prefixes before term lookup so n-GaN / p-DBR compose cleanly.
    text = _DOPING_PREFIX.sub(r"\1 ", text)

    if term_re is not None:
        def stash_term(m: re.Match) -> str:
            saved_terms.append(terms[m.group(0)])
            return f"\x00T{len(saved_terms) - 1}\x00"

        text = term_re.sub(stash_term, text)

    text = _normalize_grammars(text, range_unit_re, unit_re, special_units)
    text = _VOWELLESS_ACRONYM.sub(_vowelless_sub, text)

    if saved_terms:
        text = re.sub(r"\x00T(\d+)\x00", lambda m: saved_terms[int(m.group(1))], text)
    if saved_cast:
        text = re.sub(r"\x00C(\d+)\x00", lambda m: saved_cast[int(m.group(1))], text)
    return text


def audit_text(text: str, pronounce: dict[str, str] | None = None) -> dict[str, list[str]]:
    """Scan normalized spoken text for remaining tokens a voice engine may mispronounce."""
    after = spoken(text, pronounce)
    all_caps = sorted(set(_AUDIT_ALL_CAPS.findall(after)))
    mixed_tech = sorted(set(_AUDIT_MIXED_TECH.findall(after)))
    symbols = sorted(set(_AUDIT_SYMBOL.findall(after)))
    num_units = sorted({
        m.group(0) for m in _AUDIT_NUM_UNIT.finditer(after)
        if m.group(1).lower() not in _AUDIT_STOP_WORDS
    })
    return {
        "all_caps": all_caps,
        "mixed_tech": mixed_tech,
        "symbols": symbols,
        "number_units": num_units,
    }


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
    text = " ".join(t.text for t in script.turns)
    used = {label: [cast.voices[label].voice, cast.voices[label].speed]
            for label in {t.speaker for t in script.turns}}
    says = {k: v for k, v in cast.pronounce.items() if re.search(rf"(?<!\w){re.escape(k)}(?!\w)",
                                                                text)}
    effective = sha("\n".join(spoken(t.text, cast.pronounce) for t in script.turns))
    return sha(json.dumps([cast.engine, cast.model, used, says, effective], sort_keys=True))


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
