"""Offline tests: `uv run --with pyyaml python test_audiobook.py` (rendering needs ffmpeg)."""

import json
import math
import os
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

import audiobook
import podcast

try:
    import yaml
except ImportError:
    yaml = None

CAST = """engine: kokoro
narrator: { voice: bf_emma }
characters:
  Mara: { voice: af_heart, speed: 1.05, aliases: [Captain Voss] }
  Idris: { voice: bm_george }
minor: narrator
pronounce: { Voss: voss }
"""
CHAPTER = """---
title: The Door
---
Mara stopped at the door. "Who is there?" she said.

"Only me," said Idris.
"""
SCRIPT = """---
title: The Door
source: chapters/01-door.md
---
Narrator: Mara stopped at the door.
Captain Voss: Who is there?
Narrator: she said.
Idris: Only me,
Narrator: said Idris.
"""


def tone(text, voice):
    """A stand-in for speech: a short tone whose pitch depends on the voice."""
    pitch = 200 + sum(map(ord, voice.voice)) % 300
    return b"".join(struct.pack("<h", int(8000 * math.sin(pitch * i / 3800)))
                    for i in range(podcast.RATE // 2))


@unittest.skipUnless(yaml, "needs pyyaml")
class AudiobookTest(unittest.TestCase):
    def setUp(self):
        self.book = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.book)
        self.paths = audiobook.Book(self.book, self.book / "chapters", self.book / "audio")
        self.write("audio/cast.yml", CAST)
        self.write("chapters/01-door.md", CHAPTER)
        self.script = self.write("audio/scripts/01-door.md", SCRIPT)

    def write(self, name, text):
        path = self.book / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, "utf-8")
        return path

    def cast(self):
        return audiobook.load_cast(self.book / "audio" / "cast.yml")

    def refuses(self, text, message):
        with self.assertRaisesRegex(podcast.ScriptError, message):
            audiobook.parse(text, self.cast())

    def test_alias_uses_the_same_voice(self):
        voices = self.cast().voices
        self.assertIs(voices["Mara"], voices["Captain Voss"])

    def test_speaker_order_does_not_change_voices(self):
        first = {k: v.voice for k, v in self.cast().voices.items()}
        self.write("audio/cast.yml", CAST.replace(
            "  Mara: { voice: af_heart, speed: 1.05, aliases: [Captain Voss] }\n"
            "  Idris: { voice: bm_george }\n",
            "  Idris: { voice: bm_george }\n"
            "  Mara: { voice: af_heart, speed: 1.05, aliases: [Captain Voss] }\n"))
        self.assertEqual(first, {k: v.voice for k, v in self.cast().voices.items()})

    def test_a_character_who_sounds_like_the_narrator_is_named(self):
        self.assertEqual(audiobook.alike(self.cast()), [])
        self.write("audio/cast.yml", CAST.replace("bm_george", "bf_isabella"))
        self.assertIn("Idris (bf_isabella)", audiobook.alike(self.cast())[0])

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is needed")
    def test_published_recordings_are_checked_against_the_cast(self):
        audiobook.render(self.paths, self.script, self.cast(), synth=tone)
        published = self.book / "published"
        shutil.copytree(self.paths.out, published, ignore=shutil.ignore_patterns(".*"))
        shutil.rmtree(self.paths.out)  # as in a new session
        self.write("chapters/index.md", "# Contents\n")

        def problems():
            return [p for _, p, _ in audiobook.survey(self.paths, self.cast(), published)]

        self.assertEqual(problems(), [""])
        self.write("audio/cast.yml", CAST.replace("bm_george", "am_puck"))
        self.assertEqual(problems(), ["the cast changed since it was recorded"])

    def test_unlisted_speaker_stops(self):
        self.refuses(SCRIPT + "Stranger: Hello.\n", "no one in the cast")

    def test_two_characters_cannot_share_a_voice(self):
        self.write("audio/cast.yml", CAST.replace("bm_george", "af_heart"))
        with self.assertRaisesRegex(podcast.ScriptError, "same voice as Mara"):
            self.cast()

    def test_markup_and_links_are_refused(self):
        self.refuses(SCRIPT + "Narrator: see https://example.com\n", "a URL")

    def test_front_matter_is_required(self):
        self.refuses("Narrator: Hi.\n", "front matter")

    def test_kept_words_notices_a_cut(self):
        source = audiobook.body(CHAPTER)
        full = audiobook.parse(SCRIPT, self.cast())
        self.assertEqual(audiobook.kept(source, full), 1.0)
        cut = audiobook.parse(SCRIPT.replace("Narrator: Mara stopped at the door.\n", ""),
                              self.cast())
        self.assertLess(audiobook.kept(source, cut), audiobook.KEPT_WORDS)

    def test_cast_print_ignores_voices_the_chapter_does_not_use(self):
        script = audiobook.parse(SCRIPT, self.cast())
        before = audiobook.cast_print(script, self.cast())
        self.write("audio/cast.yml", CAST.replace(
            "minor:", "  Ada: { voice: am_puck }\nminor:"))
        self.assertEqual(before, audiobook.cast_print(script, self.cast()))
        self.write("audio/cast.yml", CAST.replace("bm_george", "bm_lewis"))
        self.assertNotEqual(before, audiobook.cast_print(script, self.cast()))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg and ffprobe")
    def test_render_status_and_combine(self):
        self.write("chapters/02-end.md", "The end.\n")
        second = self.write("audio/scripts/02-end.md",
                            "---\ntitle: End\nsource: chapters/02-end.md\n---\nNarrator: The end.\n")
        audiobook.render(self.paths, self.script, self.cast(), tone)
        self.assertEqual([p for _, p, _ in audiobook.survey(self.paths, self.cast())],
                         ["", "not recorded"])
        with self.assertRaisesRegex(podcast.ScriptError, "02-end: not recorded"):
            audiobook.combine(self.paths, self.cast(), "m4b", "T", "A", None)
        audiobook.render(self.paths, second, self.cast(), tone)
        for kind in ("m4b", "mp3"):
            target = audiobook.combine(self.paths, self.cast(), kind, "My; Book", "An Author", None)
            info = json.loads(subprocess.run(
                ["ffprobe", "-v", "error", "-show_chapters", "-show_format", "-of", "json",
                 str(target)], check=True, capture_output=True, text=True).stdout)
            self.assertEqual([c["tags"]["title"] for c in info["chapters"]], ["The Door", "End"])
            self.assertEqual(info["format"]["tags"]["title"], "My; Book")
            self.assertEqual(info["format"]["tags"]["artist"], "An Author")

        self.write("chapters/01-door.md", CHAPTER.replace("door", "gate"))
        self.assertIn("chapter changed", audiobook.survey(self.paths, self.cast())[0][1])
        self.write("chapters/01-door.md", CHAPTER.replace("title: The Door", "title: Door"))
        self.assertEqual("", audiobook.survey(self.paths, self.cast())[0][1])
        self.write("audio/cast.yml", CAST.replace("bm_george", "bm_lewis"))
        problems = [p for _, p, _ in audiobook.survey(self.paths, self.cast())]
        self.assertIn("cast changed", problems[0])
        self.assertEqual("", problems[1])


    def test_draft_takes_its_words_from_the_chapter(self):
        self.write("chapters/02-end.md", "# The End\n\nThey went home.\n")
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.book)
        cast = self.cast()
        target = audiobook.draft(self.paths, Path("chapters/02-end.md"), cast)
        script = audiobook.parse(target.read_text(), cast)
        self.assertEqual([t.text for t in script.turns], ["The End.", "They went home."])

    def test_draft_skips_references_and_check_ignores_them(self):
        self.write("chapters/03-refs.md",
                   "# Chapter Three\n\nThey reached the shore.\n\n"
                   "## References\n\n1. Long citation alpha beta gamma delta epsilon.\n"
                   "2. Another citation zeta eta theta iota kappa.\n")
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.book)
        cast = self.cast()
        target = audiobook.draft(self.paths, Path("chapters/03-refs.md"), cast)
        script = audiobook.parse(target.read_text(), cast)
        self.assertEqual([t.text for t in script.turns], ["Chapter Three.", "They reached the shore."])
        checked, text = audiobook.check(self.paths, target, cast)
        self.assertEqual(audiobook.kept(audiobook.pages.strip_references(text), checked), 1.0)

    def test_draft_references_summary_and_read(self):
        self.write("chapters/04-refs.md",
                   "# Chapter Four\n\nSummary text.\n\n"
                   "## Bibliography\n\n1. Source one.\n2. Source two.\n")
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.book)
        cast = self.cast()
        with self.assertRaisesRegex(podcast.ScriptError, "references: highlight"):
            audiobook.draft(self.paths, Path("chapters/04-refs.md"), cast, references="summary")
        target = audiobook.draft(self.paths, Path("chapters/04-refs.md"), cast, references="read")
        script = audiobook.parse(target.read_text(), cast)
        self.assertIn("Bibliography.", [t.text for t in script.turns])
        self.assertIn("Source one.", [t.text for t in script.turns])

    def test_title_page_comes_first_in_status(self):
        self.write("back-cover.md", "# The Door\n\nWho is there?\n")
        cast = audiobook.load_cast(self.book / "audio/cast.yml")
        rows = audiobook.survey(self.paths, cast)
        self.assertEqual([name for name, _, _ in rows], ["back-cover", "01-door"])
        self.assertEqual(rows[0][1], "not recorded")

if __name__ == "__main__":
    unittest.main()
