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
        _, slides, report = build.parse(DECK)
        self.assertIsNone(report)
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


class DetailedModeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / ".git").mkdir()
        self.deck = self.root / "presentations/paper-full"
        self.deck.mkdir(parents=True)
        self.paper_dir = self.root / "papers/demo/paper"
        (self.paper_dir / "figures").mkdir(parents=True)
        (self.paper_dir / "figures/fig1.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
        (self.paper_dir / "readout.md").write_text(
            "# Demo Paper\n\n"
            "## Abstract\n\nFirst sentence, e.g. a test [@ref1]. Second sentence.\n\n"
            "## 1. Introduction\n\nIntro paragraph with $380.1\\text{ nm}$ laser.\n\n"
            "## 2. Method\n\nMethod body.\n\n"
            "## References\n\nIgnored reference list.\n"
        )
        (self.paper_dir / "cast.yml").write_text(
            "# comment\n"
            "engine: kokoro\n"
            "narrator: { voice: bm_george, speed: 1.0 }\n"
            "pronounce:\n"
            "  VCSEL: vix-ell\n"
            "  GaN: G-A-N\n"
        )
        preset = json.loads((build.ASSETS / "styles/black.json").read_text())
        preset["pronounce"] = {"VCSEL": "old-pron", "RepoTerm": "repo-term"}
        tpl = self.root / build.TEMPLATE
        tpl.parent.mkdir(parents=True, exist_ok=True)
        tpl.write_text(json.dumps(preset))

    def test_cast_yaml_merges_with_template_and_meta(self):
        meta = {"cast": "../../papers/demo/paper/cast.yml", "pronounce": {"GaN": "gan-override"}}
        template = json.loads((self.root / build.TEMPLATE).read_text())
        cast = build.load_cast(self.deck, meta)
        engine, voice, pronounce = build.voice_settings(template, meta, cast)
        self.assertEqual(engine, "kokoro")
        self.assertEqual(voice, "bm_george")
        self.assertEqual(pronounce["RepoTerm"], "repo-term")
        self.assertEqual(pronounce["VCSEL"], "vix-ell")
        self.assertEqual(pronounce["GaN"], "gan-override")

    def test_detailed_mode_binding_coverage_and_external_figures(self):
        deck_html = (
            '<script type="application/json" id="deck-meta">'
            '{"mode": "detailed", "source": "../../papers/demo/paper/readout.md", '
            '"cast": "../../papers/demo/paper/cast.yml"}</script>\n'
            '<section data-source-section="Abstract"><h1>Demo</h1>'
            '<img src="../../papers/demo/paper/figures/fig1.svg">'
            '<aside class="notes">Extra bridge sentence.</aside></section>\n'
            '<section data-source-section="1"><h2>Intro</h2></section>\n'
            '<section data-visual-only="true" data-hold="5"><h2>Pause</h2></section>\n'
        )
        (self.deck / "deck.html").write_text(deck_html)
        meta, slides, report = build.parse(deck_html, deck_dir=self.deck)
        self.assertEqual(meta["mode"], "detailed")
        # Abbreviation e.g. must not split mid-sentence, citations stripped, bridge appended
        self.assertEqual(
            slides[0]["say"],
            ["First sentence, e.g. a test.", "Second sentence.", "Extra bridge sentence."],
        )
        self.assertIn("380.1 nm laser.", slides[1]["say"][0])
        self.assertEqual(slides[2]["say"], [])
        self.assertTrue(slides[2]["visual_only"])
        self.assertEqual(report["eligible_sections"], 3)
        self.assertEqual(report["covered_sections"], 2)
        self.assertEqual(report["duplicates"], [])
        self.assertEqual(len(report["unmapped"]), 1)
        self.assertIn("2", report["unmapped"][0])

        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            out_html = build.build(self.deck, paper=True)
        self.assertIn("coverage: 2/3 sections", err.getvalue())
        self.assertIn("media/ext-", out_html.read_text())

    def test_playback_speed_control_is_rendered(self):
        deck_html = '<section class="t-title"><h1>Hi</h1><aside class="notes">Hello.</aside></section>'
        (self.deck / "deck.html").write_text(deck_html)
        with contextlib.redirect_stderr(io.StringIO()):
            out_html = build.build(self.deck, paper=True).read_text()
        self.assertIn('class="spd" aria-label="Playback speed"', out_html)
        self.assertIn('value="1.5"', out_html)
        self.assertIn('audio.playbackRate = speed', out_html)
        self.assertIn('audio.preservesPitch = true', out_html)

    def test_static_qa_warns_on_undefined_classes(self):
        deck_css = (build.ASSETS / "engine/deck.css").read_text("utf-8")
        bad = [{"body": '<div class="card"><div class="fig-wrap"><img></div></div>'}]
        good = [{"body": '<div class="trio left"><div><b>Title</b><span>Text</span></div></div>'}]
        warnings = build.check_slide_markup(bad, deck_css)
        self.assertEqual(len(warnings), 1)
        self.assertIn("card", warnings[0])
        self.assertIn("fig-wrap", warnings[0])
        self.assertEqual(build.check_slide_markup(good, deck_css), [])

    def test_fullscreen_fallback_is_rendered(self):
        deck_html = '<section class="t-title"><h1>Hi</h1><aside class="notes">Hello.</aside></section>'
        (self.deck / "deck.html").write_text(deck_html)
        with contextlib.redirect_stderr(io.StringIO()):
            out_html = build.build(self.deck, paper=True).read_text()
        self.assertIn('.deckbox.is-fs', out_html)
        self.assertIn('setPseudoFs(true)', out_html)
        self.assertIn('webkitRequestFullscreen', out_html)

    def test_source_table_injection_and_reference_qa(self):
        (self.paper_dir / "readout.md").write_text(
            "# Demo Paper\n\n"
            "## 1. Results\n\n"
            "See Table 1 for metrics and $t = \\lambda / (4n)$.\n\n"
            "| Name | Val | Extra |\n"
            "| --- | --- | --- |\n"
            "| A | 1 | skip |\n"
            "| B | 2 | skip |\n"
            "| C | 3 | skip |\n\n"
            "**Table 1.** Summary metrics.\n"
        )
        deck_html = (
            '<script type="application/json" id="deck-meta">'
            '{"mode": "detailed", "source": "../../papers/demo/paper/readout.md"}</script>\n'
            '<section data-source-section="1"><h2>Results</h2></section>\n'
            '<section data-visual-only="true" data-hold="8"><h2>Table 1</h2>'
            '<div data-source-table="1" data-table-rows="1-2" data-table-cols="0,1"></div></section>\n'
        )
        (self.deck / "deck.html").write_text(deck_html)
        _, slides, _ = build.parse(deck_html, deck_dir=self.deck)
        self.assertIn("lambda / (4n)", " ".join(slides[0]["say"]))
        self.assertNotIn("\\lambda", " ".join(slides[0]["say"]))
        self.assertIn('<table class="data-tbl">', slides[1]["body"])
        self.assertIn("<td>A</td><td>1</td>", slides[1]["body"])
        self.assertIn("<td>B</td><td>2</td>", slides[1]["body"])
        self.assertNotIn("<td>C</td>", slides[1]["body"])
        self.assertNotIn("skip", slides[1]["body"])
        self.assertEqual(build.check_reference_coverage(slides), [])
        # Removing the visual-only table slide should trigger a QA warning
        self.assertEqual(len(build.check_reference_coverage(slides[:1])), 1)

    def test_theme_aware_svg_is_inlined_with_dark_selector(self):
        svg_path = self.paper_dir / "figures/themed.svg"
        svg_path.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" class="paper-fig" viewBox="0 0 100 50" '
            'style="width:100%;"><style>.dark svg.paper-fig { --fig-bg: #000; }</style>'
            '<rect width="100" height="50" fill="var(--fig-bg,#fff)"/></svg>'
        )
        deck_html = (
            '<section><h2>Fig</h2>'
            '<img src="../../papers/demo/paper/figures/themed.svg" alt="themed">'
            '<aside class="notes">Figure 1.</aside></section>'
        )
        (self.deck / "deck.html").write_text(deck_html)
        with contextlib.redirect_stderr(io.StringIO()):
            out_html = build.build(self.deck, paper=True).read_text()
        self.assertIn(":root[data-report-theme=dark] svg.paper-fig", out_html)
        self.assertNotIn('figures/themed.svg', out_html)


if __name__ == "__main__":
    unittest.main()
