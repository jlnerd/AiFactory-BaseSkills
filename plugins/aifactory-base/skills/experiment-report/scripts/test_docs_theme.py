"""Tests for docs_theme.py: python3 -m unittest discover -s <this folder>."""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import docs_theme

LIGHT = {"bg": "#ffffff", "text": "#3c3c43", "muted": "#67676c", "brand": "#3451b2",
         "soft": "#f6f6f7", "line": "#e2e2e3"}
DARK = {"bg": "#1b1b1f", "text": "#dfdfd6", "muted": "#98989f", "brand": "#a8b1ff",
        "soft": "#202127", "line": "#2e2e32"}


class DocsThemeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / ".git").mkdir()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def site(self, css="", config="export default {}", entry="import './custom.css'"):
        self.write("docs/.vitepress/config.mts", config)
        self.write("docs/.vitepress/theme/index.ts", entry)
        self.write("docs/.vitepress/theme/custom.css", css)

    def find(self):
        self.warnings = io.StringIO()
        with contextlib.redirect_stderr(self.warnings):
            return docs_theme.find(self.root)

    def test_no_site(self):
        self.assertIsNone(self.find())

    def test_defaults(self):
        self.site()
        theme = self.find()
        self.assertEqual((theme.light, theme.dark, theme.appearance), (LIGHT, DARK, "auto"))
        self.assertEqual(self.warnings.getvalue(), "")

    def test_found_from_a_folder_below_and_for_a_root_level_site(self):
        self.write(".vitepress/config.js", "export default {}")
        self.write("a/b/paper.md", "x")
        self.assertIsNotNone(docs_theme.find(self.root / "a/b/paper.md"))

    def test_never_reads_above_the_git_root(self):
        self.site()
        inner = self.root / "inner"
        (inner / ".git").mkdir(parents=True)
        self.assertIsNone(docs_theme.find(inner))

    def test_site_overrides_and_root_beats_the_default_dark(self):
        self.site(":root { --vp-c-brand-1: #92500a; }\n.dark { --vp-c-bg: #000 }")
        theme = self.find()
        self.assertEqual((theme.light["brand"], theme.dark["brand"]), ("#92500a", "#92500a"))
        self.assertEqual((theme.light["bg"], theme.dark["bg"]), ("#ffffff", "#000"))

    def test_specificity_beats_order(self):
        self.site(":root.dark{--vp-c-bg:#111} :root{--vp-c-bg:#eee} html:not(.dark){--vp-c-divider:#ccc}")
        theme = self.find()
        self.assertEqual((theme.light["bg"], theme.dark["bg"]), ("#eee", "#111"))
        self.assertEqual((theme.light["line"], theme.dark["line"]), ("#ccc", "#2e2e32"))

    def test_comments_at_rules_and_selector_lists(self):
        self.site("/* :root{--vp-c-bg:#f00} */\n@media print { :root { --vp-c-bg: #0f0 } }\n"
                  "@import url('https://example.com/a{b}.css');\n.x::before{content:'}'}\n"
                  ":root,\n  .dark { --vp-c-text-2: rgb(1, 2, 3) !important; }")
        theme = self.find()
        self.assertEqual(theme.light["bg"], "#ffffff")
        self.assertEqual((theme.light["muted"], theme.dark["muted"]), ("rgb(1, 2, 3)", "rgb(1, 2, 3)"))

    def test_var_chains_fallbacks_and_named_colors(self):
        self.site(":root{--a:var(--b);--b:hsl(10deg 20% 30%);--vp-c-bg:var(--a);"
                  "--vp-c-bg-soft:var(--none, var(--none2, #abc));--vp-c-brand-1:var(--vp-c-green-1)}")
        theme = self.find()
        self.assertEqual((theme.light["bg"], theme.light["soft"]), ("hsl(10deg 20% 30%)", "#abc"))
        self.assertEqual((theme.light["brand"], theme.dark["brand"]), ("#18794e", "#3dd68c"))

    def test_loops_and_unsupported_values_fall_back_with_a_warning(self):
        self.site(":root{--a:var(--b);--b:var(--a);--vp-c-bg:var(--a);"
                  "--vp-c-brand-1:color-mix(in srgb, red 10%, blue)}"
                  ".dark{--vp-c-divider:red;}</style><script>}")
        theme = self.find()
        self.assertEqual((theme.light, theme.dark["brand"], theme.dark["line"]), (LIGHT, "#a8b1ff", "#2e2e32"))
        for name in ("--vp-c-bg", "--vp-c-brand-1", "--vp-c-divider"):
            self.assertIn(name, self.warnings.getvalue())

    def test_only_colors_pass(self):
        for value in ("#fff", "#11223344", "rgba(0, 0, 0, .5)", "hsl(1 2% 3% / 40%)"):
            self.assertTrue(docs_theme.is_color(value), value)
        for value in ("red", "#ff", "red;}</style><script>", "rgb(url(x))", "#fff;}", "rgb(1,2,3)}", 5):
            self.assertFalse(docs_theme.is_color(value), value)

    def test_malformed_input_does_not_hang(self):
        many = 100_000
        self.site(css=":root{--a: x" + " " * many + "y}\n" + '"\\' * many,
                  entry="import './custom.css'\nimport" + " " * many + "\n" + "\\`" * many,
                  config="\\'" * many)
        start = time.monotonic()
        self.assertEqual(self.find().light, LIGHT)
        self.assertLess(time.monotonic() - start, 10)

    def test_import_order_and_nothing_outside_the_theme_folder(self):
        self.write("docs/.vitepress/outside.css", ":root{--vp-c-bg:#f00}")
        self.site(entry="import T from 'vitepress/theme'\n// import './z.css'\n"
                        "import './b.css'\nimport './a.css'\nimport '../outside.css'")
        self.write("docs/.vitepress/theme/a.css", ":root{--vp-c-divider:#aaa}")
        self.write("docs/.vitepress/theme/b.css", "@import './c.css'; :root{--vp-c-divider:#bbb}")
        self.write("docs/.vitepress/theme/c.css", ":root{--vp-c-text-1:#ccc}")
        self.write("docs/.vitepress/theme/z.css", ":root{--vp-c-text-2:#ddd}")
        light = self.find().light
        self.assertIn("outside.css", self.warnings.getvalue())
        self.assertEqual((light["bg"], light["line"], light["text"], light["muted"]),
                         ("#ffffff", "#aaa", "#ccc", "#67676c"))

    def test_every_css_file_when_the_entry_imports_none(self):
        self.site(entry="import T from 'vitepress/theme'")
        self.write("docs/.vitepress/theme/z.css", ":root{--vp-c-bg:#123456}")
        self.assertEqual(self.find().light["bg"], "#123456")

    def test_appearance(self):
        cases = {"": "auto", "appearance: true,": "auto", "appearance: false,": "force-light",
                 "appearance: 'dark',": "dark", 'appearance: "force-dark",': "force-dark",
                 "appearance: 'force-auto'": "force-auto", "appearance: { initialValue: 'dark' },": "dark",
                 "appearance: { initialValue: 'light' },": "light", "appearance: { disableTransition: false },": "auto",
                 "appearance: someVariable,": "auto", "// appearance: false\n": "auto",
                 "head: [['a', { href: 'https://x' }]], appearance: 'dark',": "dark"}
        for line, expected in cases.items():
            self.site(config=f"export default defineConfig({{\n  {line}\n}})")
            self.assertEqual(self.find().appearance, expected, line)

    def test_config_without_a_theme_folder_is_the_default_theme(self):
        self.write("docs/.vitepress/config.mjs", "export default {}")
        self.assertEqual(self.find().light, LIGHT)

    def test_command_line_prints_json_with_and_without_a_site(self):
        def printed():
            out = subprocess.run([sys.executable, docs_theme.__file__, str(self.root)],
                                 capture_output=True, text=True, check=True)
            return json.loads(out.stdout)

        found = printed()
        self.assertEqual((found["light"], found["source"]), (docs_theme.FALLBACK_LIGHT, None))
        self.site()
        found = printed()
        self.assertEqual((found["light"], found["dark"], found["appearance"]), (LIGHT, DARK, "auto"))
        self.assertTrue(found["source"].endswith("config.mts"))

    def test_this_repository(self):
        repo = Path(__file__).resolve().parents[5]
        if not (repo / "docs/.vitepress").is_dir():
            self.skipTest("not run from the plugin's repository")
        with contextlib.redirect_stderr(io.StringIO()):
            theme = docs_theme.find(Path(__file__).parent)
        self.assertEqual(theme.light, {**LIGHT, "brand": "#92500a"})
        self.assertEqual(theme.dark, {**DARK, "bg": "#000000", "soft": "#101013", "line": "#222228",
                                      "brand": "#ffb454"})
        self.assertEqual(theme.appearance, "auto")


if __name__ == "__main__":
    unittest.main()
