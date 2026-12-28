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


if __name__ == "__main__":
    unittest.main()
