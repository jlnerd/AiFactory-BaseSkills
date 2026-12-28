"""Slide layout in a real browser: python3 -m unittest discover -s <this folder>.

Needs Python Playwright; the check_deck.cjs tests also need Node with Playwright
(set NODE_PATH if it is installed outside the project).
"""

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import build

SCRIPTS = Path(__file__).resolve().parent
ARCS = ("claim-and-proof", "reveal", "answer-first", "live-problem")
SHORT, LONG = "A short headline", "A much longer headline that needs a second line to fit on the slide"
TRACK = '<ol class="track"><li class="done">One</li><li class="cur">Two</li><li>Three</li></ol>'
NOTES = '<aside class="notes">Note.</aside>'
# The split rule before #84, which let text spill out of a card.
OLD_SPLIT = "<style>.split{flex:1;max-height:350px}.split>div{padding:40px}</style></head>"

BROWSER = importlib.util.find_spec("playwright") is not None
NODE = bool(shutil.which("node")) and subprocess.run(
    ["node", "-e", "require('playwright')"], capture_output=True).returncode == 0


def split(bullet, source):
    card = "<div><b>Side</b><ul>" + f"<li>{bullet}</li>" * 3 + "</ul></div>"
    return f'<div class="split">{card}{card}</div>' + ('<p class="src">Source: a file</p>' if source else "")


def table(cell):
    row = f"<tr><td>{cell}</td><td>{cell}</td><td>12.5</td></tr>"
    return "<table><tr><th>Name</th><th>What</th><th>N</th></tr>" + row * 4 + "</table>"


def clip(size):
    return (f'<figure class="clip {size}"><video data-clip="media/a.mp4"></video>'
            "<figcaption>A caption</figcaption></figure>")


def matrix():
    """(name, body) of every slide in the layout matrix."""
    wrapped = "a bullet long enough to wrap on to a second line"
    for head in (SHORT, LONG):
        h = f"<h2>{head}</h2>"
        for bullet in ("short", wrapped):
            for source in (False, True):
                yield f"split {bullet[:5]} {source}", h + split(bullet, source)
        yield "table one line", h + table("value")
        yield "table wrapped", h + table("a cell with enough words in it to wrap on to another line")
    for size in ("", "full", "wide"):
        yield f"clip {size}", f"<h2>{SHORT}</h2>" + clip(size)
        yield f"track clip {size}", TRACK + f"<h2>{SHORT}</h2>" + clip(size)


class DeckCase(unittest.TestCase):
    def deck(self, slides, arc, template=None):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        (root / ".git").mkdir()
        (root / "media").mkdir()
        if shutil.which("ffmpeg"):
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=size=1920x1080:duration=0.2",
                            "-pix_fmt", "yuv420p", str(root / "media/a.mp4")], check=True)
        else:
            (root / "media/a.mp4").write_bytes(b"clip")
        meta = f'<script type="application/json" id="deck-meta">{json.dumps({"arc": arc})}</script>'
        (root / "deck.html").write_text(meta + "".join(f"<section>{s}{NOTES}</section>" for s in slides))
        preset = json.loads((build.ASSETS / "styles/black.json").read_text())
        preset.update(template or {})
        path = root / build.TEMPLATE
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(preset))
        with contextlib.redirect_stderr(io.StringIO()):
            return build.build(root, out=root / "out")


@unittest.skipUnless(BROWSER, "playwright is not installed")
class LayoutTest(DeckCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright

        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        import check_render  # build.py put experiment-report's scripts on the path

        cls.browser = check_render._launch(cls.playwright, os.environ.get("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def open(self, target):
        page = self.browser.new_page(viewport={"width": 1280, "height": 720})
        self.addCleanup(page.close)
        page.goto(target.as_uri() + "#export")
        page.evaluate("document.fonts.ready.then(() => 1)")
        return page

    def test_matrix_stays_on_the_slide_in_every_arc(self):
        names, bodies = zip(*matrix())
        for arc in ARCS:
            page = self.open(self.deck(bodies, arc))
            for n, name in enumerate(names):
                page.evaluate("n => deckAPI.slide(n)", n)
                with self.subTest(arc=arc, slide=name):
                    self.assertEqual(page.evaluate("""() => {
                      const s = document.querySelector('.s.on'), f = s.getBoundingClientRect(), out = [];
                      const boxes = [...s.children].map(e => [e.tagName, e.getBoundingClientRect(), e]);
                      for (const [tag, r] of boxes)
                        if (r.top < f.top - 1 || r.bottom > f.bottom + 1 || r.left < f.left - 1 || r.right > f.right + 1)
                          out.push(tag + ' off the slide');
                      const flow = boxes.filter(([, , e]) => getComputedStyle(e).position === 'static');
                      for (let a = 1; a < flow.length; a++)
                        if (flow[a][1].top < flow[a - 1][1].bottom - 2) out.push('blocks overlap');
                      for (const c of s.querySelectorAll('.split>div'))
                        if (c.scrollHeight > c.clientHeight + 1) out.push('text spills out of a card');
                      return out;
                    }"""), [])

    def test_clip_sizes(self):
        slides = [f"<h2>{SHORT}</h2>{clip(size)}" for size in ("", "full", "wide")]
        for arc in ARCS:
            for track in ("", TRACK):
                page = self.open(self.deck([track + s for s in slides], arc))
                sizes = []
                for n in range(3):
                    page.evaluate("n => deckAPI.slide(n)", n)
                    sizes.append(page.evaluate(
                        "() => { const v = document.querySelector('.s.on video'); return [v.offsetWidth, v.offsetHeight] }"))
                plain, full, wide = sizes
                with self.subTest(arc=arc, track=bool(track)):
                    self.assertGreater(full[0] * full[1], plain[0] * plain[1])
                    self.assertLessEqual(full[0], 1080)
                    self.assertAlmostEqual(full[0] / full[1], 16 / 9, delta=0.02)
                    self.assertEqual(wide, [1120, 320])

    def test_only_tables_that_would_run_off_are_compacted(self):
        page = self.open(self.deck([f"<h2>{SHORT}</h2>{table('value')}",
                                    f"<h2>{LONG}</h2>{table('words that wrap ' * 4)}"], "claim-and-proof"))
        self.assertEqual(page.evaluate("[...document.querySelectorAll('.s')].map(s => s.classList.contains('tight'))"),
                         [False, True])

    def test_image_pairs_follow_the_theme(self):
        slide = '<h2>x</h2><img class="light" alt="l"><img class="dark" alt="d">'
        shown = "() => [...document.querySelectorAll('.s img')].map(i => getComputedStyle(i).display !== 'none')"
        pair = {"light": {"bg": "#fff", "fg": "#000"}, "dark": {"bg": "#000", "fg": "#fff"}}
        page = self.open(self.deck([slide], "reveal", {"colors": pair}))
        for theme, expected in (("light", [True, False]), ("dark", [False, True])):
            page.evaluate("t => document.documentElement.dataset.reportTheme = t", theme)
            self.assertEqual(page.evaluate(shown), expected, theme)
        flat = self.open(self.deck([slide], "reveal"))  # one dark theme, no button
        self.assertEqual(flat.evaluate(shown), [False, True])

    def test_theme_button_leaves_playback_keys_alone(self):
        pair = {"light": {"bg": "#fff"}, "dark": {"bg": "#000"}}
        target = self.deck(["<h2>a</h2>", "<h2>b</h2>"], "reveal", {"colors": pair})
        page = self.browser.new_page(color_scheme="light")
        self.addCleanup(page.close)
        page.goto(target.as_uri())
        page.click("#theme")
        self.assertEqual(page.evaluate("document.documentElement.dataset.reportTheme"), "dark")
        page.keyboard.press("ArrowRight")
        self.assertEqual(page.inner_text(".num"), "2 / 2")


@unittest.skipUnless(NODE, "node with playwright is not installed")
class CheckDeckTest(DeckCase):
    def check(self, target, *options):
        out = subprocess.run(["node", str(SCRIPTS / "check_deck.cjs"), str(target.parent), *options],
                             capture_output=True, text=True, timeout=120)
        # Nothing here is narrated, which the check rightly reports.
        return [line for line in out.stdout.splitlines() if "not narrated" not in line], out.stderr

    def test_spilling_card_is_reported_and_the_new_css_is_clean(self):
        target = self.deck([f"<h2>{SHORT}</h2>{split('a bullet long enough to wrap on to a second line', False)}"],
                           "claim-and-proof")
        self.assertEqual(self.check(target), ([], ""))
        target.write_text(target.read_text().replace("</head>", OLD_SPLIT))
        self.assertIn("slide 1: text spills out of a card", self.check(target)[0])

    def test_sheets_for_each_theme(self):
        pair = {"light": {"bg": "#fff", "fg": "#000"}, "dark": {"bg": "#000", "fg": "#fff"}}
        target = self.deck(["<h2>a</h2>"], "reveal", {"colors": pair})
        sheet = target.parent.parent / "sheet.png"
        light = sheet.with_name("sheet-light.png")
        self.check(target, "--sheet", str(sheet))
        self.assertTrue(sheet.is_file() and light.is_file())
        self.assertNotEqual(sheet.read_bytes(), light.read_bytes())
        sheet.unlink(), light.unlink()
        self.check(target, "--sheet", str(sheet), "--theme", "light")
        self.assertTrue(sheet.is_file() and not light.exists())
        self.assertIn("--theme must be", self.check(target, "--theme", "sepia")[1])


@unittest.skipUnless(NODE and shutil.which("ffmpeg"), "needs node with playwright, and ffmpeg")
class ExportVideoTest(unittest.TestCase):
    def brightness(self, appearance, *options):
        """The grey level of an exported frame of a deck that is white in light and black in dark."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=duration=0.3",
                        str(root / "a.wav")], check=True)
        api = ("window.deckAPI={count:1,state(){},slide:()=>({audio:'a.wav',dur:0.3,hold:0,cue:[0],say:['x']})}")
        (root / "index.html").write_text(
            f'<!doctype html><html data-appearance="{appearance}"><head>{build.docs_theme.head_script(True)}'
            "<style>body{background:#fff}:root[data-report-theme=dark] body{background:#000}</style>"
            f"<script>{api}</script></head><body></body></html>")
        out = root / "out.mp4"
        subprocess.run(["node", str(SCRIPTS / "export_video.cjs"), str(root), str(out), *options],
                       check=True, capture_output=True, timeout=120)
        frame = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-frames:v", "1", "-vf", "scale=1:1",
                                "-f", "rawvideo", "-pix_fmt", "gray", "-"], check=True, capture_output=True)
        return "light" if frame.stdout[0] > 128 else "dark"

    def test_the_video_starts_in_the_deck_theme(self):
        for appearance, expected in (("light", "light"), ("force-light", "light"),
                                     ("dark", "dark"), ("auto", "dark")):
            self.assertEqual(self.brightness(appearance), expected, appearance)
        self.assertEqual(self.brightness("light", "--theme", "dark"), "dark")


if __name__ == "__main__":
    unittest.main()
