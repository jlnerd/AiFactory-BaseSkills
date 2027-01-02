"""Turn a Markdown, HTML or plain-text page into a narration script, and put its player on it.

The wording is taken from the page by this code, never rewritten. What a voice can't read as written
(a figure, table, equation or code block) and who speaks each line of dialogue come from a notes
file that the agent writes. Notes are keyed by a hash of the block they describe, so they are reused
until that block changes.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

from speech import PLAYER, Cast, ScriptError, body, sha, words

VISUAL = ("figure", "image", "table", "code", "equation")
EXPLAINABLE = (*VISUAL, "references")
REFERENCES_MODES = ("skip", "summary", "read")
MARK = "\x00"
QUOTED = re.compile(r"“[^”]*\w[^”]*”|\"[^\"]*\w[^\"]*\"")


@dataclass
class Block:
    kind: str  # heading, text, references, or one of VISUAL
    text: str  # what the page says; for a visual or references block, what to read if it has no note
    raw: str = ""  # a visual/references block's source, shown to whoever writes its note
    level: int = 0  # heading level 1..6 for heading blocks

    @property
    def id(self) -> str:
        return sha(f"{self.kind}\n{(self.raw or self.text).strip()}")[:12]


@dataclass
class Narration:
    title: str
    script: str
    pending: list[tuple[Block, str]] = field(default_factory=list)  # (block, what is needed)
    used: int = 0  # notes that went into the script


# --- reading Markdown --------------------------------------------------------------

def _table_rows(rows: list[str]) -> str:
    """A table read row by row, "header: cell", for when nobody has summed it up."""
    out, header = [], []
    for line in rows:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not header:
            header = cells
        elif not all(re.fullmatch(r":?-+:?", c) for c in cells):
            out.append(" ".join(f"{h}: {c.rstrip('.')}." for h, c in zip(header, cells) if c))
    return "\x01".join(out)


# Whole regions that are shown, not read. Order matters: code first, so nothing is found inside it.
REGIONS = [
    ("code", re.compile(r"^[ \t]*(```|~~~)[^\n]*\n.*?^[ \t]*\1[ \t]*$", re.S | re.M)),
    (None, re.compile(r"<!--.*?-->|<(script|style)\b.*?</\1>", re.S)),
    ("equation", re.compile(r"^[ \t]*\$\$.*?\$\$[ \t]*$", re.S | re.M)),
    ("figure", re.compile(r"<([A-Z]\w*Figure|figure|picture)\b[^>]*?(?:/>|>.*?</\1>)", re.S)),
    ("figure", re.compile(r"<svg\b.*?</svg>", re.S)),
    ("table", re.compile(r"<table\b.*?</table>", re.S)),
    ("image", re.compile(r"^[ \t]*(?:!\[[^\]]*\]\([^)]*\)(?:\{[^}\n]*\})?|<img\b[^>]*>)[ \t]*$", re.M)),
]


# --- references sections -----------------------------------------------------------

REFERENCES_TITLE = (
    r"(?:\d+\.?[ \t]+)?(?:"
    r"(?:References|Bibliography|Works Cited|How to Cite)"
    r"(?:[ \t]+(?:and|&)[ \t]+(?:Notes|Sources|Further Reading|Citations|Links))?"
    r"|Sources"
    r")"
)
REFERENCES_HEADING = re.compile(
    rf"^{REFERENCES_TITLE}(?:[ \t]*[({{\[].*|[ \t]*:.*)?[ \t]*$",
    re.I,
)
BACK_MATTER = re.compile(
    rf"^(#{{1,6}})[ \t]+{REFERENCES_TITLE}(?:[ \t]*[({{\[].*|[ \t]*:.*)?[ \t]*(?:\n.*?)?"
    r"(?=^(?!\1#)#{1,6}[ \t]|\Z)",
    re.S | re.M | re.I,
)


def _heading_label(text: str) -> str:
    label = re.sub(r"[ \t]*\{[#.][^}\n]*\}[ \t]*$", "", text)
    label = re.sub(r"<[^>]+>|[*_`]", "", label).strip()
    return label


def is_references_heading(text: str) -> bool:
    """True when a heading starts a References, Bibliography, Works Cited, How to Cite or Sources section."""
    return bool(REFERENCES_HEADING.match(_heading_label(text)))


def strip_references(markdown: str) -> str:
    """Remove reference sections from Markdown while leaving fenced code blocks untouched."""
    masked = re.sub(r"^[ \t]*(```|~~~)[^\n]*\n.*?^[ \t]*\1[ \t]*$",
                    lambda m: m.group().replace("#", "\x02"), markdown, flags=re.S | re.M)
    stripped = BACK_MATTER.sub("", masked)
    return stripped.replace("\x02", "#")


def filter_references(found: list[Block], mode: str = "skip") -> list[Block]:
    """Handle references sections according to `mode`: 'skip', 'summary', or 'read'."""
    if mode == "read":
        return found
    if mode not in ("skip", "summary"):
        raise ValueError(f"unknown references mode: {mode!r} (expected one of {REFERENCES_MODES})")
    out: list[Block] = []
    i = 0
    while i < len(found):
        block = found[i]
        if block.kind == "heading" and is_references_heading(block.text):
            cut_level = block.level or 6
            section = [block]
            i += 1
            while i < len(found):
                nxt = found[i]
                if nxt.kind == "heading" and (nxt.level or 6) <= cut_level:
                    break
                section.append(nxt)
                i += 1
            if mode == "summary":
                label = _heading_label(block.text).rstrip(":. ")
                entries = sum(1 for b in section[1:] if b.kind != "heading")
                if entries == 1:
                    fallback = f"This document includes a {label} section with 1 entry, skipped here for listening."
                elif entries > 1:
                    fallback = f"This document includes a {label} section with {entries} entries, skipped here for listening."
                else:
                    fallback = f"This document includes a {label} section, skipped here for listening."
                raw = "\n".join((b.raw or b.text).strip() for b in section if (b.raw or b.text).strip())
                out.append(Block("references", fallback, raw))
            continue
        out.append(block)
        i += 1
    return out


# --- papers ------------------------------------------------------------------------

FURNITURE = re.compile(r"^<div class=\"(?:paper-meta|podcast|readout)\">.*?^</div>[ \t]*$", re.S | re.M)
_MARK_NUMBERS = r"\[\d+(?:[ \t]*[,–-][ \t]*\d+)*\]"
# A citation mark, or a run of them ([1][2]); one followed by ( : or [ is a Markdown link.
NUMBERED = re.compile(rf"[ \t]?(?:(?:{_MARK_NUMBERS}){{2,}}(?![(\[])|{_MARK_NUMBERS}(?![(:\[]))")
CITEKEY = re.compile(r"[ \t]?\[[^\[\]\n]*(?<![\w.])@[\w][^\[\]\n]*\]")
TEX = {"times": "times", "cdot": "times", "le": "at most", "leq": "at most", "ge": "at least",
       "geq": "at least", "approx": "about", "sim": "about", "pm": "plus or minus",
       "to": "to", "rightarrow": "to", "sum": "the sum of", "infty": "infinity"}


_SUPER_EXP = {"-1": "⁻¹", "-2": "⁻²", "-3": "⁻³", "2": "²", "3": "³"}


def _maths(match: re.Match) -> str:
    """Inline TeX as clean text: Greek letters, units, degrees, and common operators."""
    text = match[1]
    # LaTeX thousands separators and escaped punctuation / spacing
    text = text.replace("{,}", ",").replace(r"\%", "%").replace(r"\$", "$")
    text = re.sub(r"\\(?:quad|qquad|[,;:! ])", " ", text)
    # Unwrap \text{...}, \mathrm{...}, etc.
    text = re.sub(r"\\(?:mathrm|mathbf|mathit|text|operatorname)\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\\(?:mathrm|mathbf|mathit|text|operatorname)\b", "", text)
    # Degree symbols: ^\circ C -> °C, ^\circ F -> °F, standalone ^\circ -> °
    text = re.sub(r"\^(?:\{\s*\\circ\s*\}|\\circ)\s*([CF])(?![A-Za-z])", r"°\1", text)
    text = re.sub(r"\^(?:\{\s*\\circ\s*\}|\\circ)", "°", text)
    # Micro prefix glued to SI base unit: \mu m -> µm, \mu s -> µs, \mu W -> µW
    text = re.sub(r"\\mu\s*([msWAVgLFHJTNKΩ])(?![A-Za-z])", r"µ\1", text)
    text = re.sub(r"\\mu(?![A-Za-z])", "µ", text)
    # Unit exponents like cm^{-1}, cm^{-3}, cm^2 -> cm⁻¹, cm⁻³, cm²
    text = re.sub(
        r"([A-Za-zµμΩ]+)\^(?:\{(-?[123])\}|([23]))(?![0-9])",
        lambda m: m[1] + _SUPER_EXP.get(m[2] or m[3], f"^{m[2] or m[3]}"),
        text,
    )
    text = re.sub(r"\\([A-Za-z]+)", lambda m: f" {TEX.get(m[1], m[1])} ", text)
    text = text.replace("=", " equals ").replace("<", " less than ").replace(">", " greater than ")
    text = re.sub(r"[{}\\]", "", text.replace("^", " to the ").replace("_", " "))
    text = " ".join(text.split())
    text = re.sub(r"\s+(°[CF]?|%)", r"\1", text)
    text = re.sub(r"(\d)\s+°([CF])(?![A-Za-z])", r"\1 °\2", text)
    text = re.sub(r"(\d)\s+(µ[msWAVgLFHJTNKΩ])(?![A-Za-z])", r"\1 \2", text)
    return text


def paper_text(text: str, strip_references_section: bool = True) -> str:
    """A paper as it is read aloud: no byline block, citation marks, or (optionally) reference list."""
    text = FURNITURE.sub("", text.replace("\r\n", "\n"))
    text = re.sub(r"^:::+[ \t]*\w+[ \t]+Abstract[ \t]*$", "## Abstract", text, flags=re.M | re.I)
    if strip_references_section:
        text = strip_references(text)
    text = CITEKEY.sub("", NUMBERED.sub("", text))
    text = re.sub(r"[ \t]*\{[#.][^}\n]*\}[ \t]*$", "", text, flags=re.M)
    return re.sub(r"(?<![$\\\w])\$(?![\s$])([^$\n]+?)(?<![\s\\])\$(?![\w$])", _maths, text)


def markdown_blocks(text: str, paper: bool = False, references: str = "skip") -> list[Block]:
    text = paper_text(body(text), strip_references_section=False) if paper else body(text)
    held_regions: list[Block] = []

    def hold(kind):
        def swap(match: re.Match) -> str:
            if kind is None:
                return ""
            held_regions.append(Block(kind, "", match.group().strip()))
            return f"\n\n{MARK}{len(held_regions) - 1}{MARK}\n\n"
        return swap

    for kind, pattern in REGIONS:
        text = pattern.sub(hold(kind), text)

    found: list[Block] = []
    kind, held, table = "text", [], []
    for line in [*text.splitlines(), ""]:
        stripped = re.sub(r"^\s*> ?", "", line)
        item = re.match(r"\s*(?:[-*+]|\d+\.) (.*)", stripped)
        heading = re.match(r"(#{1,6}) (.*)", stripped)
        row = stripped.startswith("|")
        region = re.fullmatch(rf"{MARK}(\d+){MARK}", stripped.strip())
        skip = stripped.startswith(":::") or re.fullmatch(r"\s*\[\^?[^\]]+\]:.*", stripped)
        if held and (not stripped.strip() or item or heading or row or region or skip
                     or line.startswith(">")):
            found.append(Block(kind, " ".join(held)))
            held = []
        if table and not row:
            found.append(Block("table", _table_rows(table), "\n".join(table)))
            table = []
        if skip:
            continue
        if region:
            found.append(held_regions[int(region[1])])
        elif heading:
            found.append(Block("heading", heading[2], level=len(heading[1])))
        elif row:
            table.append(stripped)
        elif item:
            kind, held = "text", [item[1]]
        elif stripped.strip() and not re.fullmatch(r"[-*_]{3,}|={3,}", stripped.strip()):
            if not held:
                kind = "text"
            held.append(stripped.strip())
    return filter_references(found, references)


# --- reading HTML and plain text ---------------------------------------------------

class _Html(HTMLParser):
    SKIP = {"script", "style", "nav", "footer", "aside", "noscript", "template", "audio", "video",
            "button", "form"}
    WHOLE = {"figure": "figure", "svg": "figure", "table": "table", "pre": "code", "math": "equation"}
    BREAKS = {"p", "li", "blockquote", "div", "section", "article", "main", "br", "dt", "dd", "ul",
              "ol", "header", "body", "h1", "h2", "h3", "h4", "h5", "h6"}
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source",
            "track", "wbr"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[Block] = []
        self.words: list[str] = []
        self.stack: list[str] = []  # open SKIP or WHOLE elements
        self.raw: list[str] = []

    def flush(self, kind: str = "text", level: int = 0) -> None:
        text = " ".join("".join(self.words).split())
        if text:
            self.blocks.append(Block(kind, text, level=level))
        self.words = []

    def handle_starttag(self, tag, attrs):
        if self.stack:
            self.raw.append(self.get_starttag_text())
            if tag == self.stack[-1] or tag in self.SKIP:
                self.stack.append(tag)
            return
        if tag in self.SKIP or tag in self.WHOLE:
            self.flush()
            self.stack, self.raw = [tag], [self.get_starttag_text()]
        elif tag == "img":
            self.flush()
            self.blocks.append(Block("image", "", self.get_starttag_text()))
        elif tag in self.BREAKS:
            self.flush()

    def handle_startendtag(self, tag, attrs):
        if tag not in self.SKIP and tag not in self.WHOLE:
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if self.stack:
            self.raw.append(f"</{tag}>")
            if tag == self.stack[-1]:
                self.stack.pop()
                if not self.stack and tag in self.WHOLE:
                    self.blocks.append(Block(self.WHOLE[tag], "", "".join(self.raw)))
            return
        if heading := re.fullmatch(r"h([1-6])", tag):
            self.flush("heading", level=int(heading[1]))
        elif tag in self.BREAKS:
            self.flush()

    def handle_data(self, data):
        (self.raw if self.stack else self.words).append(data)


def html_blocks(text: str, references: str = "skip") -> list[Block]:
    text = PLAYER.sub("", text.replace("\r\n", "\n"))
    main = re.search(r"<(main|article)\b[^>]*>.*</\1>", text, re.S)
    if main:
        text = main.group()
    else:
        text = re.sub(r"<head\b.*?</head>", "", text, flags=re.S)
    parser = _Html()
    parser.feed(text)
    parser.close()
    parser.flush()
    return filter_references(parser.blocks, references)


def blocks(path: Path, paper: bool = False, references: str = "skip") -> list[Block]:
    text = path.read_text("utf-8")
    suffix = path.suffix.lower()
    if suffix in (".html", ".htm"):
        return html_blocks(text, references)
    if suffix == ".txt":
        return [Block("text", " ".join(p.split())) for p in re.split(r"\n\s*\n", body(text))
                if p.strip()]
    return markdown_blocks(text, paper, references)


# --- words as a voice should say them ----------------------------------------------

def speakable(text: str) -> str:
    """One paragraph or list item with its markup gone and nothing reworded."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)|\[\^[^\]]*\]|<!--.*?-->", "", text)
    text = re.sub(r"\[([^\[\]]*)\]\([^()\s]*(?:\([^()]*\))?[^()\s]*(?: \"[^\"]*\")?\)", r"\1", text)
    text = re.sub(r"\[([^\[\]]*)\]\[[^\]]*\]", r"\1", text)
    text = re.sub(r"<(https?://[^>]+)>", r"\1", text)
    text = re.sub(r"</?[A-Za-z][^>]*>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"https?://(?:www\.)?([^/\s)]+)[^\s)]*?(?=[.,;:]?(?:[\s)]|$))", r"a link to \1",
                  text)
    text = re.sub(r"(?<!\w)__?(?=\S)|(?<=\S)__?(?!\w)", "", text)
    text = re.sub(r"#(?=\d)", "number ", text)
    text = re.sub(r"[`*]|~~", "", text).replace("#", " hash ")
    text = re.sub(r"(?<!\w)\$(?=\\?[A-Za-z])([^$]+)\$(?!\w)", r"\1", text)
    text = re.sub(r"[\[\]]", "", text).replace("__", " ")
    text = re.sub(r"\s+([.,;:!?)])", r"\1", " ".join(text.split()))
    return text if not text or re.search(r"[.?!:,;…][\"”')]*$", text) else text + "."


# --- the script --------------------------------------------------------------------

def load_notes(path: Path | None) -> dict[str, str]:
    import yaml

    if not path or not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text("utf-8")) or {}
    if not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
        raise ScriptError(f"{path}: expected `block id: words to say` entries")
    return {str(k): v for k, v in data.items()}


def _lines(note: str, cast: Cast) -> list[tuple[str, str]]:
    """A note as (speaker, words) lines. Unlabelled lines go to the narrator."""
    labels = sorted(cast.voices, key=len, reverse=True)
    out: list[tuple[str, str]] = []
    for line in filter(None, (x.strip() for x in note.splitlines())):
        label = next((x for x in labels if line.startswith(x + ":")), None)
        if label:
            out.append((label, line[len(label) + 1:].strip()))
        elif out:
            out[-1] = (out[-1][0], f"{out[-1][1]} {line}")
        else:
            out.append(("Narrator", line))
    return out


def narrate(path: Path, cast: Cast, notes: dict[str, str] | None = None, *, source: str = "",
            clean=speakable, dialogue: bool | None = None, paper: bool = False,
            references: str = "skip") -> Narration:
    """The narration script for a page, plus whatever the notes don't cover yet.

    `clean` turns a block's text into spoken words; a repository with its own reading rules passes
    its own. `dialogue` asks who speaks every quoted line; by default it does when the cast has
    characters. `paper` leaves out a paper's byline block and citation marks. `references`
    controls how References / Bibliography / Works Cited / How to Cite / Sources sections are
    handled: 'skip' (default), 'summary' (pending high-level note with a brief fallback), or
    'read' (read verbatim).
    A block still lacking a note is read with its fallback: a table row by row, a figure
    not at all.
    """
    notes = notes or {}
    if dialogue is None:
        dialogue = len({v.voice for v in cast.voices.values()}) > 1
    found = blocks(path, paper, references)
    heading = next((b for b in found if b.kind == "heading"), None)
    front = re.match(r"---\n(?:.*\n)*?title: *(.+?) *\n(?:.*\n)*?---\n",
                     path.read_text("utf-8"))
    title = (clean(heading.text) if heading else front[1].strip("\"'") if front
             else path.stem.replace("-", " ")).rstrip(".")
    out = Narration(title, "")
    lines = ["---", f"title: {title}", f"source: {source or path.as_posix()}", "---"]

    for block in found:
        note = notes.get(block.id)
        if block.kind in EXPLAINABLE:
            if note is None:
                out.pending.append((block, "explain"))
                for part in filter(None, block.text.split("\x01")):
                    if spoken := clean(part):
                        lines.append(f"Narrator: {spoken}")
                continue
            out.used += 1
            lines += [f"{who}: {said}" for who, said in _lines(clean_note(note, cast, clean), cast)]
            continue
        spoken = clean(block.text)
        if not spoken:
            continue
        if block.kind == "heading":
            lines += [f"## {spoken.rstrip('.')}", f"Narrator: {spoken}"]
        elif note is not None:
            said = _lines(note, cast)
            if words(" ".join(w for _, w in said)) != words(spoken):
                raise ScriptError(f"note {block.id} must keep the paragraph's exact words and only "
                                  f"add speaker labels: {spoken[:80]!r}")
            out.used += 1
            lines += [f"{who}: {clean(w) if len(words(w)) else w}" for who, w in said]
        else:
            said = _lines(spoken, cast)
            if said[0][0] == "Narrator" and dialogue and QUOTED.search(spoken):
                out.pending.append((block, "speakers"))
            lines += [f"{who}: {w}" for who, w in said if w]
    out.script = "\n".join(lines) + "\n"
    return out


def clean_note(note: str, cast: Cast, clean) -> str:
    return "\n".join(f"{who}: {clean(said)}" for who, said in _lines(note, cast))


def describe(pending: list[tuple[Block, str]]) -> str:
    """What the agent has to write, as a notes file to fill in."""
    out = []
    for block, need in pending:
        source = (block.raw or block.text).strip()
        if len(source) > 1500:
            source = source[:1500] + " ..."
        if block.kind == "references":
            ask = "references: highlight the main types of sources in one or two sentences, without reading citations aloud"
        elif need == "explain":
            ask = f"{block.kind}: say what it shows in two or three sentences"
        else:
            ask = "dialogue: copy the exact words, one `Speaker: words` line per speaker"
        out.append(f"# {ask}\n" + "".join(f"#   {x}\n" for x in source.splitlines())
                   + f"{block.id}: |\n  \n")
    return "\n".join(out)


# --- the player --------------------------------------------------------------------

OWN_PLAYER = re.compile(r"<audio\b|<(?:Podcast|Audio|Readout)Player\b")


def player_html(src: str, transcript: str, markdown: bool, link_only: bool) -> str:
    src, transcript = html.escape(src), html.escape(transcript)
    links = f"[transcript]({transcript})" if markdown else f'<a href="{transcript}">transcript</a>'
    listen = f"[Listen]({src})" if markdown else f'<a href="{src}">Listen</a>'
    note = f"🎧 {listen} · {links}. Synthetic voices."
    note = note if markdown else f"<p>{note}</p>"
    audio = "" if link_only else f'<audio controls preload="metadata" src="{src}"></audio>\n\n'
    return f"\n<!-- tts-player -->\n{audio}{note}\n<!-- /tts-player -->\n"


def add_player(path: Path, src: str, transcript: str, link_only: bool = False) -> str:
    """Put a player at the top of the page, under its title, or update the one put there before."""
    text = path.read_text("utf-8")
    markdown = path.suffix.lower() not in (".html", ".htm")
    block = player_html(src, transcript, markdown, link_only)
    if PLAYER.search(text):
        new = PLAYER.sub(lambda _: block, text, count=1)
        if new == text:
            return "unchanged"
        path.write_text(new, "utf-8")
        return "updated"
    if OWN_PLAYER.search(re.sub(r"```.*?```|`[^`]*`", "", text, flags=re.S)):
        return "has its own player"
    if markdown:
        # Blank out code so that a "# comment" inside it isn't taken for the title.
        masked = re.sub(r"```.*?```|\A---\n.*?\n---\n", lambda m: re.sub(r"[^\n]", " ", m[0]),
                        text, flags=re.S)
        front = re.match(r"---\n.*?\n---\n", text, re.S)
        title = re.search(r"^# .*\n", masked, re.M)
        at = title.end() if title else front.end() if front else 0
    else:
        match = re.search(r"</h1>", text) or re.search(r"<body\b[^>]*>", text)
        at = match.end() if match else 0
    path.write_text(text[:at] + block + text[at:], "utf-8")
    return "added"
