#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10,<3.14"
# dependencies = ["kokoro-onnx==0.6.1", "numpy>=1.26", "pyyaml>=6"]
# ///
"""Read pages aloud, word for word, and put a player at the top of each.

    uv run tts.py pending docs/guide.md     # what needs your words: figures, tables, dialogue
    uv run tts.py show    docs/guide.md     # print exactly what will be read
    uv run tts.py render  docs/guide.md     # -> audio/out/docs/guide.mp3, .txt, .json
    uv run tts.py status  docs/*.md         # what is missing or out of date
    uv run tts.py player  docs/guide.md --src guide.mp3 --transcript guide.txt

Run it from the repository's root. --audio (default: audio/) holds cast.yml, the notes you write
and, in out/, the recordings.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pages  # noqa: E402
import speech  # noqa: E402
from speech import ScriptError  # noqa: E402

DEFAULT_VOICE = "bf_emma"


def cast_for(audio: Path) -> speech.Cast:
    """audio/cast.yml, or a lone narrator when there is none."""
    path = audio / "cast.yml"
    if path.is_file():
        return speech.load_cast(path)
    voice = speech.Voice("narrator", DEFAULT_VOICE)
    return speech.Cast("kokoro", "kokoro-v1.0", {"Narrator": voice, "Minor": voice}, {})


def relative(page: Path) -> Path:
    """The page's path under the current directory, which names its notes and recording."""
    try:
        return page.resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        return Path(page.name)


def notes_path(audio: Path, page: Path) -> Path:
    return audio / "notes" / relative(page).with_suffix(".yml")


def build(page: Path, audio: Path, cast: speech.Cast, dialogue: bool | None,
          paper: bool = False, references: str = "skip") -> pages.Narration:
    return pages.narrate(page, cast, pages.load_notes(notes_path(audio, page)),
                         source=relative(page).as_posix(), dialogue=dialogue, paper=paper,
                         references=references)


def facts(page: Path, made: pages.Narration, cast: speech.Cast) -> tuple[speech.Script, dict]:
    script = speech.parse(made.script, cast)
    return script, {"text_sha256": speech.sha(speech.body(page.read_text("utf-8"))),
                    "script_sha256": speech.sha(made.script),
                    "cast_sha256": speech.cast_print(script, cast)}


def known(folder: Path, page: Path) -> dict:
    record = folder / relative(page).with_suffix(".json")
    if not record.is_file() or not record.with_suffix(".mp3").is_file():
        return {}
    return json.loads(record.read_text("utf-8"))


def pending(page: Path, audio: Path, made: pages.Narration) -> str:
    return (f"{relative(page)} needs your words. Add these to {notes_path(audio, page)}:\n\n"
            + pages.describe(made.pending))


def render(page: Path, audio: Path, cast: speech.Cast, dialogue: bool | None = None,
           skip_pending: bool = False, synth=None, paper: bool = False,
           references: str = "skip") -> Path:
    speech.need_ffmpeg()
    made = build(page, audio, cast, dialogue, paper, references)
    if made.pending and not skip_pending:
        raise ScriptError(pending(page, audio, made))
    script, current = facts(page, made, cast)
    out = audio / "out"
    target = out / relative(page).with_suffix(".mp3")
    old = known(out, page)
    if old and all(old.get(k) == v for k, v in current.items()):
        print(f"{target}: unchanged")
        return target
    pcm, spans = speech.assemble(script, cast, synth or speech.synthesizer(cast.engine),
                                 out / ".clips")
    target.parent.mkdir(parents=True, exist_ok=True)
    speech.encode(pcm, speech.ffmetadata(script.title, spans), target, 1.0, speech.BITRATE)
    narrator = cast.voices["Narrator"]
    lines = [("" if cast.voices[t.speaker] is narrator else f"{t.speaker}: ") + t.text
             for t in script.turns]
    target.with_suffix(".txt").write_text("\n\n".join(lines) + "\n", "utf-8")
    seconds = len(pcm) / 2 / speech.RATE
    target.with_suffix(".json").write_text(json.dumps(
        {"title": script.title, "seconds": round(seconds, 1), **current}, indent=2) + "\n", "utf-8")
    print(f"{target}  ({speech.stamp(seconds)}, {target.stat().st_size / 1e6:.1f} MB)")
    return target


def problem(page: Path, audio: Path, cast: speech.Cast, folder: Path,
            dialogue: bool | None = None, paper: bool = False,
            references: str = "skip") -> str:
    """Why the page's recording can't be published as it is, or ""."""
    old = known(folder, page)
    if not old:
        return "not recorded"
    made = build(page, audio, cast, dialogue, paper, references)
    _, current = facts(page, made, cast)
    for key, why in [("text_sha256", "the page changed"),
                     ("cast_sha256", "the cast changed"),
                     ("script_sha256", "what is read changed (notes or reading rules)")]:
        if old.get(key) != current[key]:
            return why
    return ""


def ignore_output(audio: Path) -> None:
    """Recordings stay off the main branch unless the user says otherwise."""
    audio.mkdir(parents=True, exist_ok=True)
    ignore = audio / ".gitignore"
    have = ignore.read_text("utf-8").splitlines() if ignore.is_file() else []
    if "out/" not in have:
        ignore.write_text("\n".join([*have, "out/"]) + "\n", "utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--audio", type=Path, default=Path("audio"))
    parser.add_argument("--paper", action="store_true",
                        help="a white or academic paper: skip the byline block and citation marks")
    parser.add_argument("--references", choices=pages.REFERENCES_MODES, default="skip",
                        help="how to handle References / Bibliography / Works Cited / How to Cite "
                             "/ Sources sections: skip (default), summary (ask for a high-level "
                             "highlight in notes), or read verbatim")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("pending", "show", "render", "status", "audit"):
        command = sub.add_parser(name)
        command.add_argument("pages", type=Path, nargs="+")
        command.add_argument("--dialogue", action=argparse.BooleanOptionalAction, default=None,
                             help="ask who speaks each quoted line (default: when the cast has "
                                  "characters)")
        if name == "show":
            command.add_argument("--spoken", action="store_true",
                                 help="preview the normalized text sent to the voice engine")
        if name == "audit":
            command.add_argument("--strict", action="store_true",
                                 help="exit non-zero if any unaddressed token is flagged")
        if name == "render":
            command.add_argument("--skip-pending", action="store_true",
                                 help="record without the missing explanations")
        if name == "status":
            command.add_argument("--recordings", type=Path,
                                 help="check these, such as a published audio/ folder")
    player = sub.add_parser("player")
    player.add_argument("page", type=Path)
    player.add_argument("--src", required=True, help="the MP3's address as the page will use it")
    player.add_argument("--transcript", required=True)
    player.add_argument("--link-only", action="store_true",
                        help="a link with no player, for pages that strip audio, such as on GitHub")
    args = parser.parse_args(argv)
    try:
        if args.command == "player":
            result = pages.add_player(args.page, args.src, args.transcript, args.link_only)
            print(f"{args.page}: {result}")
            return 0
        cast = cast_for(args.audio)
        failed = 0
        for page in args.pages:
            if args.command == "show":
                made = build(page, args.audio, cast, args.dialogue, args.paper, args.references)
                if args.spoken:
                    script = speech.parse(made.script, cast)
                    for turn in script.turns:
                        print(f"{turn.speaker}: {speech.spoken(turn.text, cast.pronounce)}")
                else:
                    print(made.script)
            elif args.command == "audit":
                made = build(page, args.audio, cast, args.dialogue, args.paper, args.references)
                script = speech.parse(made.script, cast)
                combined = "\n".join(turn.text for turn in script.turns)
                report = speech.audit_text(combined, cast.pronounce)
                found = {k: v for k, v in report.items() if v}
                if not found:
                    print(f"{page}: nothing flagged")
                else:
                    failed += int(args.strict)
                    print(f"{page}:")
                    labels = {
                        "all_caps": "unknown all-caps",
                        "mixed_tech": "mixed-case/alphanumeric",
                        "symbols": "remaining symbols",
                        "number_units": "possible unexpanded units",
                    }
                    for key, items in found.items():
                        print(f"  {labels[key]}: {', '.join(items)}")
            elif args.command == "pending":
                made = build(page, args.audio, cast, args.dialogue, args.paper, args.references)
                failed += bool(made.pending)
                print(pending(page, args.audio, made) if made.pending else f"{page}: nothing pending")
            elif args.command == "status":
                why = problem(page, args.audio, cast, args.recordings or args.audio / "out",
                              args.dialogue, args.paper, args.references)
                failed += bool(why)
                print(f"{page}: {why or 'ready'}")
            else:
                ignore_output(args.audio)
                render(page, args.audio, cast, args.dialogue, args.skip_pending, paper=args.paper,
                       references=args.references)
        return int(failed > 0)
    except (ScriptError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
