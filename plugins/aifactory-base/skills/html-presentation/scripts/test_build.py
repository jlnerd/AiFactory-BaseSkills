"""Tests for build.py: python3 -m unittest discover -s <this folder>."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import build

DECK = """<script type="application/json" id="deck-meta">{"arc": "reveal"}</script>
<!-- <section>ignored</section> -->
<section class="t-title"><h1>Hello <b>there</b></h1>
<video data-clip="media/a.mp4"></video>
<aside class="notes">First one. Version 1.5 is second.</aside></section>
"""


class BuildTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / ".git").mkdir()
        self.deck = self.root / "presentations/talk"
        (self.deck / "media").mkdir(parents=True)
        (self.deck / "media/a.mp4").write_bytes(b"clip")
        (self.deck / "deck.html").write_text(DECK)

    def template(self, public_ok=False):
        preset = json.loads((build.ASSETS / "styles/black.json").read_text())
        preset["publish"]["public_ok"] = public_ok
        path = self.root / build.TEMPLATE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(preset))

    def run_build(self, **options):
        with contextlib.redirect_stderr(io.StringIO()):
            return build.build(self.deck, **options)

    def test_parse_splits_sentences_and_keeps_decimals(self):
        _, slides = build.parse(DECK)
        self.assertEqual(len(slides), 1)
        self.assertEqual(slides[0]["say"], ["First one.", "Version 1.5 is second."])
        self.assertEqual(slides[0]["title"], "Hello there")
        self.assertNotIn("aside", slides[0]["body"])

    def test_slide_without_notes_is_refused(self):
        with self.assertRaisesRegex(build.DeckError, "presenter notes"):
            build.parse("<section><h1>x</h1></section>")

    def test_needs_template_unless_sampling(self):
        with self.assertRaisesRegex(build.DeckError, "interview"):
            self.run_build()
        self.assertTrue(self.run_build(style="black").is_file())

    def test_docs_is_refused_until_publishing_is_allowed(self):
        self.template()
        self.assertEqual(self.run_build().parent, self.deck / "dist")
        with self.assertRaisesRegex(build.DeckError, "public_ok"):
            self.run_build(out=self.root / "docs/public/x")
        self.template(public_ok=True)
        self.assertEqual(self.run_build().parent, self.root / "docs/public/presentations/talk")

    def test_paper_deck_is_published_without_opening_other_decks(self):
        self.template()
        self.assertEqual(self.run_build(paper=True).parent, self.root / "docs/public/presentations/talk")
        self.assertEqual(self.run_build().parent, self.deck / "dist")

    def test_folder_and_single_file_media(self):
        self.template()
        page = self.run_build()
        self.assertEqual((page.parent / "media/a.mp4").read_bytes(), b"clip")
        single = self.run_build(single=True, out=self.root / "one")
        self.assertIn('src="data:video/mp4;base64,', single.read_text())

    def test_narration_is_used_only_while_the_text_matches(self):
        self.template()
        key = build.narration_key(["First one.", "Version 1.5 is second."], "kokoro", "af_heart", {})
        folder = self.deck / "narration"
        folder.mkdir()
        (folder / f"{key}.mp3").write_bytes(b"sound")
        (folder / "narration.json").write_text(json.dumps({key: {"cue": [0, 1], "dur": 2}}))
        self.assertIn(f"media/{key}.mp3", self.run_build().read_text())
        (self.deck / "deck.html").write_text(DECK.replace("First one.", "Changed."))
        self.assertNotIn(f"media/{key}.mp3", self.run_build().read_text())

    def test_media_outside_the_deck_is_refused(self):
        self.template()
        (self.root / "presentations/secret.txt").write_text("x")
        (self.deck / "deck.html").write_text(DECK.replace("media/a.mp4", "media/../../secret.txt"))
        with self.assertRaisesRegex(build.DeckError, "missing media"):
            self.run_build()

    def docs_site(self, config="export default {}"):
        folder = self.root / "docs/.vitepress/theme"
        folder.mkdir(parents=True, exist_ok=True)
        (folder.parent / "config.mts").write_text(config)
        (folder / "custom.css").write_text(":root{--vp-c-brand-1:#92500a}.dark{--vp-c-brand-1:#ffb454;--vp-c-bg:#000}")

    def edit_template(self, **changes):
        self.template()
        path = self.root / build.TEMPLATE
        path.write_text(json.dumps({**json.loads(path.read_text()), **changes}))

    def page(self, **options):
        return self.run_build(**options).read_text()

    def assert_two_themes(self, html, accent):
        self.assertIn(f"--accent:{accent}", html)
        self.assertIn(":root[data-report-theme=dark]{", html)
        self.assertIn('id="theme"', html)

    def assert_one_theme(self, html, accent, mode):
        self.assertIn(f"--accent:{accent}", html)
        self.assertIn(f'data-report-theme="{mode}"><head>', html)
        self.assertNotIn('id="theme"', html)
        self.assertNotIn("data-appearance=\"", html)

    def test_without_a_docs_site_the_template_colors_stay(self):
        self.template()
        self.assert_one_theme(self.page(), "#2997ff", "dark")

    def test_docs_colors_win_over_a_template(self):
        self.template()
        self.docs_site()
        html = self.page()
        self.assert_two_themes(html, "#92500a")
        self.assertIn("--accent:#ffb454", html)
        self.assertIn("--bg:#000;", html)
        self.assertIn('data-report-theme="light" data-appearance="auto"', html)
        self.assertIn("store=true", html)

    def test_palette_template_and_presets_keep_their_own(self):
        self.docs_site()
        self.edit_template(palette="template")
        self.assert_one_theme(self.page(), "#2997ff", "dark")
        self.template()
        self.assert_one_theme(self.page(style="journal"), "#0b6e8a", "light")

    def test_paired_colors(self):
        pair = {"light": {"bg": "#fff", "accent": "#123456"}, "dark": {"bg": "#000", "accent": "#abcdef"}}
        self.edit_template(colors=pair)
        html = self.page()
        self.assert_two_themes(html, "#123456")
        self.assertIn("--accent:#abcdef", html)
        self.assertIn("store=false", html)
        self.edit_template(colors={**pair, "dark": {"bg": "#000"}})
        with self.assertRaisesRegex(build.DeckError, "same colours"):
            self.page()

    def test_forced_appearance_fixes_the_theme(self):
        self.template()
        for appearance, accent, mode in (("false", "#92500a", "light"), ("'force-dark'", "#ffb454", "dark")):
            self.docs_site(f"export default {{appearance: {appearance}}}")
            self.assert_one_theme(self.page(), accent, mode)
        self.docs_site("export default {appearance: 'force-auto'}")
        html = self.page()
        self.assertIn('data-appearance="force-auto"', html)
        self.assertNotIn('id="theme"', html)

    def test_docs_colors_keep_the_template_extra_colors(self):
        self.edit_template(colors={"bg": "#111111", "warn": "#ff0000"})
        self.docs_site()
        html = self.page()
        self.assertEqual(html.count("--warn:#ff0000"), 2)
        self.assertNotIn("--bg:#111111", html)

    def test_style_docs_samples_before_a_template_exists(self):
        with self.assertRaisesRegex(build.DeckError, "docs site"):
            self.page(style="docs")
        self.docs_site()
        self.assert_two_themes(self.page(style="docs"), "#92500a")

    def test_bad_color_is_refused(self):
        for bad in ("red;}</style><script>", 5):
            self.edit_template(colors={"bg": bad})
            with self.assertRaisesRegex(build.DeckError, "hex"):
                self.page()
        self.edit_template(colors={"a:b}": "#fff"})
        with self.assertRaisesRegex(build.DeckError, "name"):
            self.page()


if __name__ == "__main__":
    unittest.main()
