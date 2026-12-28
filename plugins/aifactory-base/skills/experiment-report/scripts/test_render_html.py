"""Tests for render_html.py: python3 -m unittest discover -s <this folder>."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

import docs_theme
import render_html

PNG = b"\x89PNG\r\n\x1a\n"


class PageTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / ".git").mkdir()

    def site(self, config="export default {}"):
        folder = self.root / "docs/.vitepress/theme"
        folder.mkdir(parents=True, exist_ok=True)
        (folder.parent / "config.ts").write_text(config)
        (folder / "custom.css").write_text(":root{--vp-c-brand-1:#92500a}.dark{--vp-c-brand-1:#ffb454}")

    def page(self, body="<p>x</p>"):
        return render_html.page(body, "T", self.root)

    def test_fallback_palettes_start_in_the_system_theme(self):
        html = self.page()
        self.assertIn(':root{--bg:#ffffff;--ink:#191919;--muted:#666666;--link:#1b64be;', html)
        self.assertIn(':root[data-report-theme=dark]{--bg:#000000;--ink:#efefef;', html)
        self.assertIn('data-report-theme="light" data-appearance="auto"', html)
        self.assertIn("store=false", html)
        self.assertIn('id="theme"', html)

    def test_docs_palettes(self):
        self.site()
        html = self.page()
        self.assertIn("--link:#92500a;--soft:#f6f6f7;--line:#e2e2e3;color-scheme:light", html)
        self.assertIn("--bg:#1b1b1f;--ink:#dfdfd6;--muted:#98989f;--link:#ffb454;", html)
        self.assertIn("store=true", html)
        self.assertIn("vitepress-theme-appearance", html)

    def test_forced_and_dark_sites(self):
        self.site("export default {appearance: 'force-dark'}")
        html = self.page()
        self.assertIn('data-report-theme="dark" data-appearance="force-dark"', html)
        self.assertNotIn('id="theme"', html)
        self.site("export default {appearance: 'dark'}")
        html = self.page()
        self.assertIn('data-report-theme="dark" data-appearance="dark"', html)
        self.assertIn('id="theme"', html)

    def test_names_other_tools_rely_on(self):
        html = self.page()
        for part in ("</head>", 'id="theme"', "data-report-theme", "themechange", *docs_theme.REPORT_NAMES.values()):
            self.assertIn(part, html)

    def test_print_uses_the_light_palette_and_hides_controls(self):
        printed = self.page().split("@media print{")[1].split("</style>")[0]
        self.assertIn(":root,:root[data-report-theme]{--bg:#ffffff;--ink:#191919;", printed)
        self.assertIn(".themebar,#zoom,#zoom[open]{display:none}", printed)

    def test_button_is_in_the_flow_and_outside_main(self):
        html = self.page()
        self.assertNotIn("position:fixed", html)
        self.assertNotRegex(html, r"(?m)(^|[}])button\{")
        self.assertLess(html.index('id="theme"'), html.index("<main>"))
        self.assertLess(html.index("</main>"), html.index('<dialog id="zoom"'))

    def test_every_table_is_wrapped_and_balanced(self):
        body = ('<table><tr><td>a</td></tr></table>\n<table style="width:100%;" class="x">\n'
                '<tr><td><table ><tr><td>b</td></tr></table></td></tr></table>\n<!-- <table> -->')
        main = self.page(body).split("<main>")[1].split("</main>")[0]
        self.assertEqual(main.count('<div class="table"><table'), 3)
        self.assertEqual(main.count("</table></div>"), 3)
        self.assertEqual(main.count("<div"), main.count("</div>"))
        self.assertIn("<!-- <table> -->", main)

    def test_equal_column_widths_are_dropped_and_chosen_ones_stay(self):
        equal = '<colgroup>\n<col style="width: 33%" />\n<col style="width: 34%" />\n</colgroup>\n'
        chosen = '<colgroup>\n<col style="width: 20%" />\n<col style="width: 80%" />\n</colgroup>\n'
        plain = "<colgroup><col /><col /></colgroup>"
        html = self.page(f"<table>{equal}</table><table>{chosen}</table><table>{plain}</table>")
        self.assertNotIn("width: 33%", html)
        self.assertIn("width: 20%", html)
        self.assertIn(plain, html)

    def test_images_in_links_are_not_enlarged(self):
        html = self.page()
        self.assertIn("if(img.closest('a'))return", html)

    def test_colors_from_the_site_cannot_leave_the_style_block(self):
        self.site()
        (self.root / "docs/.vitepress/theme/custom.css").write_text(
            ":root{--vp-c-bg:red;}</style><script>alert(1)</script>}")
        self.assertNotIn("alert(1)", self.page())


@unittest.skipUnless(importlib.util.find_spec("matplotlib"), "matplotlib is not installed")
class SurfaceTest(unittest.TestCase):
    def test_use_surfaces(self):
        import figures

        before = figures.LIGHT, figures.DARK, figures.THEMES
        self.addCleanup(lambda: [setattr(figures, n, v) for n, v in zip(("LIGHT", "DARK", "THEMES"), before)])
        figures.use_surfaces(dark="#1b1b1f")
        self.assertEqual([t.surface for t in figures.THEMES], ["#ffffff", "#1b1b1f"])
        with self.assertRaises(ValueError):
            figures.use_surfaces(light="white")


if __name__ == "__main__":
    unittest.main()
