"""Tests for check_render.py, in a real browser: python3 -m unittest discover -s <this folder>."""

import base64
import importlib.util
import os
import struct
import tempfile
import unittest
import wave
import zlib
from pathlib import Path

import check_render
import render_html

READY = all(importlib.util.find_spec(name) for name in ("playwright", "markdown_it"))


def png(color):
    """A one-colour 64x64 PNG."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    rows = (b"\x00" + bytes(color) * 64) * 64
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


@unittest.skipUnless(READY, "playwright and markdown-it-py are not installed")
class CheckRenderTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / ".git").mkdir()
        with wave.open(str(self.root / "a.wav"), "wb") as sound:
            sound.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
            sound.writeframes(b"\x00\x00" * 8000)

    def page(self, body="", config=None, edit=lambda html: html, warnings=None):
        if config is not None:
            (self.root / "docs/.vitepress").mkdir(parents=True, exist_ok=True)
            (self.root / "docs/.vitepress/config.ts").write_text(config)
        figure = "".join(
            f'<img class="{mode}" alt="f" src="data:image/png;base64,{base64.b64encode(png(c)).decode()}">'
            for mode, c in (("light", (255, 255, 255)), ("dark", (0, 0, 0))))
        source = self.root / "page.html"
        source.write_text(edit(render_html.page(f"<p>{figure}</p><p>{'word ' * 400}</p>{body}<h2>s</h2>",
                                                "T", self.root, link_audio=True)))
        return check_render.check(source, self.root / "shots", os.environ.get("CHROMIUM_PATH"), warnings)

    def test_linked_audio_beside_the_page_loads_and_a_missing_file_fails(self):
        audio = '<audio controls src="a.wav"></audio>'
        self.assertEqual(self.page(audio), [])
        self.assertTrue((self.root / "shots/lightbox-dark.png").is_file())
        (self.root / "a.wav").unlink()
        self.assertEqual(self.page(audio), ["dark: the audio player does not load its file",
                                            "light: the audio player does not load its file"])

    def test_docs_site_start_modes(self):
        for appearance in ("'dark'", "true", "'force-dark'", "false", "'force-auto'"):
            warnings = []
            errors = self.page(config=f"export default {{appearance: {appearance}}}", warnings=warnings)
            self.assertEqual(errors, [], appearance)
            self.assertEqual(bool(warnings), appearance != "false", appearance)  # black figure, #1b1b1f page

    def test_wrong_start_is_reported(self):
        always_dark = "<script>document.documentElement.dataset.reportTheme='dark'</script></head>"
        errors = self.page(edit=lambda html: html.replace("</head>", always_dark))
        self.assertIn("light: the page does not start in light mode", errors)

    def test_button_over_text_is_reported(self):
        fixed = "<style>.themebar{position:fixed;top:0;right:0}</style></head>"
        errors = self.page(edit=lambda html: html.replace("</head>", fixed))
        self.assertTrue(any("button covers" in e for e in errors), errors)

    def test_hand_built_page_with_linked_figures_and_no_enlarged_view(self):
        for mode, color in (("light", (255, 255, 255)), ("dark", (0, 0, 0))):
            (self.root / f"f {mode}.png").write_bytes(png(color))
        figure = "".join(f'<img class="{mode}" alt="f" src="f%20{mode}.png">' for mode in ("light", "dark"))
        head = ("<style>body{background:#fff}:root[data-report-theme=dark] body{background:#000}"
                "img.dark,:root[data-report-theme=dark] img.light{display:none}"
                ":root[data-report-theme=dark] img.dark{display:inline}</style>"
                "<script>var d=document.documentElement;"
                "d.dataset.reportTheme=matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';"
                "function flip(){d.dataset.reportTheme=d.dataset.reportTheme==='dark'?'light':'dark'}</script>")
        source = self.root / "page.html"
        source.write_text(f'<!doctype html><html><head><meta name="viewport" content="width=device-width">{head}'
                          f'</head><body><button id="theme" onclick="flip()">t</button><main>{figure}</main></body></html>')
        warnings = []
        errors = check_render.check(source, self.root / "shots", os.environ.get("CHROMIUM_PATH"), warnings)
        self.assertEqual(errors, [])
        self.assertIn("dark: tapping a figure does not open it enlarged", warnings)


@unittest.skipUnless(READY, "playwright and markdown-it-py are not installed")
class PageBehaviourTest(unittest.TestCase):
    """What a reader gets: the saved theme choice, the system theme and the enlarged figure."""

    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright

        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        cls.browser = check_render._launch(cls.playwright, os.environ.get("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / ".git").mkdir()

    def open(self, config=None, scheme="dark", saved=None):
        if config is not None:
            (self.root / "docs/.vitepress").mkdir(parents=True, exist_ok=True)
            (self.root / "docs/.vitepress/config.ts").write_text(config)
        pair = "".join(f'<img class="{mode}" alt="{mode}" src="data:image/png;base64,'
                       f'{base64.b64encode(png(c)).decode()}">'
                       for mode, c in (("light", (255, 255, 255)), ("dark", (0, 0, 0))))
        linked = f'<a href="#x"><img alt="linked" src="data:image/png;base64,{base64.b64encode(png((9, 9, 9))).decode()}"></a>'
        source = self.root / "page.html"
        source.write_text(render_html.page(f"<p>{pair}</p><p>{linked}</p>", "T", self.root))
        context = self.browser.new_context(color_scheme=scheme)
        self.addCleanup(context.close)
        if saved:
            context.add_init_script(f"localStorage.setItem('vitepress-theme-appearance', '{saved}')")
        page = context.new_page()
        self.errors = []
        page.on("pageerror", lambda e: self.errors.append(str(e)))
        page.goto(source.as_uri())
        return page

    def theme(self, page):
        return page.evaluate("document.documentElement.dataset.reportTheme")

    def test_the_saved_docs_choice_beats_the_system_and_the_site(self):
        self.assertEqual(self.theme(self.open("export default {}", "dark", saved="light")), "light")
        self.assertEqual(self.theme(self.open("export default {appearance: 'dark'}", "light", saved="light")), "light")
        self.assertEqual(self.theme(self.open("export default {appearance: 'dark'}", "light", saved="auto")), "light")
        self.assertEqual(self.theme(self.open("export default {}", "light", saved="nonsense")), "light")

    def test_forced_sites_ignore_the_saved_choice(self):
        self.assertEqual(self.theme(self.open("export default {appearance: 'force-dark'}", "light", "light")), "dark")
        self.assertEqual(self.theme(self.open("export default {appearance: false}", "dark", "dark")), "light")
        self.assertEqual(self.theme(self.open("export default {appearance: 'force-auto'}", "light", "dark")), "light")

    def test_the_button_saves_the_choice_only_on_docs_pages(self):
        stored = "localStorage.getItem('vitepress-theme-appearance')"
        page = self.open("export default {}", "light")
        page.click("#theme")
        self.assertEqual((self.theme(page), page.evaluate(stored)), ("dark", "dark"))
        page.click("#theme")  # back to what the system shows
        self.assertEqual((self.theme(page), page.evaluate(stored)), ("light", "auto"))

    def test_a_page_without_docs_follows_the_system_until_told_otherwise(self):
        page = self.open(scheme="light", saved="dark")  # the docs key is not ours to read here
        self.assertEqual(self.theme(page), "light")
        page.emulate_media(color_scheme="dark")
        page.wait_for_function("document.documentElement.dataset.reportTheme === 'dark'")
        page.click("#theme")
        page.emulate_media(color_scheme="light")
        page.emulate_media(color_scheme="dark")
        self.assertEqual(self.theme(page), "light")
        self.assertEqual(page.evaluate("localStorage.getItem('vitepress-theme-appearance')"), "dark")

    def test_button_partly_over_text_is_found(self):
        context = self.browser.new_context(viewport={"width": 375, "height": 800})
        self.addCleanup(context.close)
        page = context.new_page()
        for position in ("fixed", "absolute"):
            for filler in (0, 2000):
                page.set_content(f'<body style="margin:0"><button id="theme" style="position:{position};'
                                 'top:10px;right:0">Light / dark</button>'
                                 '<h1 style="margin:0;font-size:60px;line-height:1.2;text-align:right">Title</h1>'
                                 f'<div style="height:{filler}px"></div></body>')
                self.assertEqual(page.evaluate(check_render.OVERLAP), ["Title"], (position, filler))
        page.set_content('<button id="theme">t</button><p style="margin-top:60px">below</p>')
        self.assertEqual(page.evaluate(check_render.OVERLAP), [])

    def test_blocked_storage_still_switches(self):
        page = self.open("export default {}", "light")
        page.evaluate("Object.defineProperty(window, 'localStorage', {get() { throw new Error('blocked') }})")
        page.click("#theme")
        self.assertEqual(self.theme(page), "dark")
        self.assertEqual(self.errors, [])

    def test_figures_enlarge_by_keyboard_and_close_returning_focus(self):
        page = self.open(scheme="dark")
        figure = page.locator("main img.dark")
        self.assertEqual(figure.get_attribute("role"), "button")
        self.assertIsNone(page.locator("main a img").get_attribute("tabindex"))
        for key in ("Enter", "Space"):
            figure.focus()
            page.keyboard.press(key)
            self.assertEqual(page.locator("dialog[open] img").get_attribute("alt"), "dark", key)
            page.evaluate("reportTheme.toggle()")  # the open figure follows the theme
            self.assertEqual(page.locator("dialog[open] img").get_attribute("alt"), "light", key)
            page.evaluate("reportTheme.toggle()")
            page.keyboard.press("Escape")
            page.wait_for_function("!document.querySelector('#zoom img')")
            self.assertEqual(page.evaluate("document.activeElement.alt"), "dark", key)
        figure.click()
        page.click("#zoom .view")
        self.assertEqual(page.locator("dialog[open]").count(), 0)
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
