"""Offline tests: `python3 test_podcast.py` (stdlib only; the encode test needs ffmpeg)."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import podcast

SCRIPT = """---
title: Demo; part=1
speakers: Alex=af_heart, Sam
pronounce: VCSEL=vix-el
---
<!-- a note
     over two lines -->
## Start
Alex: A VCSEL emits from its surface.
Sam: So, not from the edge?
## End
Alex: Right.
"""


class ParseTest(unittest.TestCase):
    def test_parses_speakers_chapters_and_turns(self):
        episode = podcast.parse(SCRIPT)
        self.assertEqual(episode.title, "Demo; part=1")
        self.assertEqual(episode.chapters, ["Start", "End"])
        self.assertEqual([t.speaker for t in episode.turns], ["Alex", "Sam", "Alex"])
        self.assertEqual(podcast.assign_voices(episode, "kokoro"),
                         {"Alex": "af_heart", "Sam": "am_michael"})

    def test_rejects_what_would_be_read_aloud(self):
        for bad in ["see https://x.io", "**bold**", "[laughs] ha", "<Person1>hi</Person1>"]:
            with self.assertRaisesRegex(podcast.ScriptError, "line 4: contains"):
                podcast.parse(f"---\nspeakers: A\n---\nA: {bad}")

    def test_undeclared_speaker_and_missing_speakers(self):
        with self.assertRaisesRegex(podcast.ScriptError, "line 4"):
            podcast.parse("---\nspeakers: A\n---\nNote: hello")
        with self.assertRaisesRegex(podcast.ScriptError, "speakers"):
            podcast.parse("A: hello")

    def test_rejects_a_chapter_with_no_turns(self):
        with self.assertRaisesRegex(podcast.ScriptError, "'Empty' has no turns"):
            podcast.parse("---\nspeakers: A\n---\n## Empty\n## Full\nA: hi")

    def test_pronounce_matches_whole_words_only(self):
        self.assertEqual(podcast.spoken("AI said MAIN", {"AI": "A I"}), "A I said MAIN")

    def test_chunks_keep_every_word_within_the_limit(self):
        text = "One sentence here. " * 60 + "x" * 900
        parts = podcast.chunks(text)
        self.assertTrue(all(len(p) <= podcast.MAX_CHUNK for p in parts))
        self.assertEqual("".join(parts).replace(" ", ""), text.replace(" ", ""))


class AssembleTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.episode = podcast.parse(SCRIPT)
        self.calls = []

    def synth(self, text, voice):
        self.calls.append((text, voice))
        return b"\x01\x00" * podcast.RATE  # one second

    def assemble(self):
        voices = podcast.assign_voices(self.episode, "kokoro")
        return podcast.assemble(self.episode, voices, self.synth, "kokoro", self.tmp)

    def test_chapter_times_pronunciation_and_cache(self):
        pcm, spans = self.assemble()
        self.assertEqual(self.calls[0], ("A vix-el emits from its surface.", "af_heart"))
        self.assertEqual([name for *_, name in spans], ["Start", "End"])
        self.assertAlmostEqual(spans[1][0], 1 + 0.3 + 1 + 0.9)
        self.assertAlmostEqual(spans[1][1], len(pcm) / 2 / podcast.RATE)
        self.assemble()
        self.assertEqual(len(self.calls), 3, "second render must come from the cache")
        self.assertIn("**Sam:** So, not from the edge?", podcast.transcript(self.episode, spans))
        self.assertIn("A VCSEL emits", podcast.transcript(self.episode, spans))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg")
    def test_encode_writes_mp3_with_chapters(self):
        pcm, spans = self.assemble()
        target = self.tmp / "e.mp3"
        podcast.encode(pcm, podcast.ffmetadata(self.episode.title, spans), target, 1.0)
        info = json.loads(subprocess.check_output(
            ["ffprobe", "-v", "error", "-of", "json", "-show_chapters", "-show_format",
             str(target)]))
        self.assertEqual([c["tags"]["title"] for c in info["chapters"]], ["Start", "End"])
        self.assertEqual(info["format"]["tags"]["title"], "Demo; part=1")


class SpeedTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "needs ffmpeg")
    def test_render_defaults_to_1_25x_with_matching_chapters(self):
        class Tone:
            def __call__(self, text, voice):
                return b"\x01\x00" * podcast.RATE * 5

        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "e.md"
            script.write_text(SCRIPT, encoding="utf-8")
            with mock.patch.dict(podcast.ENGINES, {"kokoro": Tone}):
                self.assertEqual(podcast.main(["render", str(script)]), 0)
            info = json.loads(subprocess.check_output(
                ["ffprobe", "-v", "error", "-of", "json", "-show_chapters", "-show_format",
                 str(Path(tmp) / "e.mp3")]))
        natural = 5 * 3 + 0.3 + 0.9
        self.assertAlmostEqual(float(info["format"]["duration"]), natural / 1.25, delta=0.15)
        self.assertAlmostEqual(float(info["chapters"][1]["start_time"]),
                               (5 + 0.3 + 5 + 0.9) / 1.25, delta=0.01)


class CloudEngineTest(unittest.TestCase):
    """Request shape only; no network."""

    def sent(self, engine, env, voice):
        with mock.patch.dict("os.environ", env), \
                mock.patch("urllib.request.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = b"\x00\x00"
            self.assertEqual(engine()("hi", voice), b"\x00\x00")
        request = urlopen.call_args.args[0]
        return request, json.loads(request.data)

    def test_openai(self):
        request, body = self.sent(podcast.OpenAI, {"OPENAI_API_KEY": "k"}, "nova")
        self.assertEqual(request.full_url, "https://api.openai.com/v1/audio/speech")
        self.assertEqual((body["voice"], body["response_format"]), ("nova", "pcm"))

    def test_elevenlabs(self):
        request, body = self.sent(podcast.ElevenLabs, {"ELEVENLABS_API_KEY": "k"}, "abc123")
        self.assertIn("/text-to-speech/abc123?output_format=pcm_24000", request.full_url)
        self.assertEqual(body["text"], "hi")
        with self.assertRaises(podcast.ScriptError):
            podcast.ElevenLabs()("hi", "../x")


if __name__ == "__main__":
    unittest.main()
