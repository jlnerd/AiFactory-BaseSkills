"""Offline tests for white-paper/scripts/check-paper.mjs (run via tests/test_pack.py)."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "check-paper.mjs"
NODE = unittest.skipUnless(shutil.which("node"), "node is not installed")

ABSTRACT = " ".join(["word"] * 170)
BODY = " ".join(["evidence"] * 1600)


def make_paper(
    title: str = "A Concrete Claim",
    slug: str = "my-paper",
    extra_body: str = "",
    readout: bool = True,
    frontmatter_extra: str = "",
    tags_html: str = '<span class="tag">Systems</span> <span class="tag">ML</span>',
) -> str:
    player = f'<ReadoutPlayer src="/white-papers/{slug}/readout.mp3" />\n\n' if readout else ""
    return f"""---
title: '{title}'
description: 'One concrete finding summarizing the paper.'
outline: [2, 3]
{frontmatter_extra}---

# {title}

{player}<div class="paper-meta">

**Author Name** · January 2027 · 8 min read

{tags_html}

</div>

::: info Abstract
{ABSTRACT}
:::

## Introduction

This introduces the claim and cites prior work [1].

## Approach

{BODY}

{extra_body}

## Conclusion

Restates the thesis.

## References

1. Author, A. "Title." *Venue*, 2026. [Link](https://example.info/paper)

## How to Cite

> Author, A. (2027). *{title}*. https://site.test/white-papers/{slug}
"""


@NODE
class CheckPaperTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "docs/.vitepress").mkdir(parents=True)
        (self.root / "docs/white-papers").mkdir(parents=True)
        (self.root / "docs/public/white-papers/my-paper").mkdir(parents=True)
        (self.root / "docs/public/white-papers/my-paper/a.svg").write_text("<svg/>", encoding="utf-8")
        (self.root / "docs/public/white-papers/my-paper/b.svg").write_text("<svg/>", encoding="utf-8")

    def run_check(self, paper: Path, *flags: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["node", str(SCRIPT), str(paper), "--root", str(self.root), *flags],
            capture_output=True,
            text=True,
        )

    def write_config(self, text: str):
        (self.root / "docs/.vitepress/config.mts").write_text(text, encoding="utf-8")

    def test_clean_publish_without_publications_ts(self):
        paper = self.root / "docs/white-papers/my-paper.md"
        paper.write_text(make_paper(), encoding="utf-8")
        res = self.run_check(paper, "--publish")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("PASS: 0 error(s)", res.stdout)

    def test_autodetects_vitepress_base_and_rejects_prefix(self):
        self.write_config("const base = process.env.VITEPRESS_BASE || '/MySite/'\n")
        paper = self.root / "docs/white-papers/my-paper.md"
        paper.write_text(make_paper(extra_body="See [x](/MySite/white-papers/my-paper)."), encoding="utf-8")
        res = self.run_check(paper)
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("Drop the /MySite/ prefix", res.stdout)

    def test_base_flag_overrides_detection(self):
        paper = self.root / "docs/white-papers/my-paper.md"
        paper.write_text(make_paper(extra_body="See [x](/Custom/white-papers/my-paper)."), encoding="utf-8")
        res = self.run_check(paper, "--base", "/Custom/")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("Drop the /Custom/ prefix", res.stdout)

    def test_img_alt_checked_per_tag_not_per_line(self):
        paper = self.root / "docs/white-papers/my-paper.md"
        two_imgs = '<img src="/white-papers/my-paper/a.svg" alt="ok"> <img src="/white-papers/my-paper/b.svg">'
        paper.write_text(make_paper(extra_body=two_imgs), encoding="utf-8")
        res = self.run_check(paper)
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertIn("Image has no alt text", res.stdout)

    def test_meta_tag_count_ignores_body_tags(self):
        paper = self.root / "docs/white-papers/my-paper.md"
        body_tags = " ".join('<span class="tag">Noise</span>' for _ in range(6))
        paper.write_text(make_paper(extra_body=body_tags), encoding="utf-8")
        res = self.run_check(paper)
        self.assertEqual(res.returncode, 0, res.stdout)
        self.assertNotIn("tag chips; two to four", res.stdout)

    def test_no_readout_flag_and_frontmatter(self):
        paper = self.root / "docs/white-papers/my-paper.md"
        paper.write_text(make_paper(readout=False), encoding="utf-8")
        self.assertEqual(self.run_check(paper, "--publish").returncode, 1)
        self.assertEqual(self.run_check(paper, "--publish", "--no-readout").returncode, 0)
        paper.write_text(make_paper(readout=False, frontmatter_extra="readout: false\n"), encoding="utf-8")
        self.assertEqual(self.run_check(paper, "--publish").returncode, 0)

    def test_publications_and_papers_index_checked_when_present(self):
        (self.root / "docs/white-papers/index.md").write_text("---\npapers: []\n---\n# Papers\n", encoding="utf-8")
        (self.root / "docs/.vitepress/publications.ts").write_text("export const groups = []\n", encoding="utf-8")
        paper = self.root / "docs/white-papers/my-paper.md"
        paper.write_text(make_paper(), encoding="utf-8")
        res = self.run_check(paper, "--publish")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("No entry with link: /white-papers/my-paper", res.stdout)
        self.assertIn("No entry for '/white-papers/my-paper' in docs/.vitepress/publications.ts", res.stdout)

    def test_placeholders_warn_in_review_and_fail_in_publish(self):
        paper = self.root / "docs/white-papers/my-paper.md"
        paper.write_text(make_paper(extra_body="[Result: fill p95 latency]"), encoding="utf-8")
        review = self.run_check(paper)
        self.assertEqual(review.returncode, 0, review.stdout)
        self.assertIn("1 open placeholder(s)", review.stdout)
        pub = self.run_check(paper, "--publish")
        self.assertEqual(pub.returncode, 1, pub.stdout)
        self.assertIn("Placeholder left: [Result: fill p95 latency]", pub.stdout)

    def test_citations_and_em_dash_warnings(self):
        paper = self.root / "docs/white-papers/my-paper.md"
        paper.write_text(make_paper(extra_body="Bad ref [9] and an em dash — here."), encoding="utf-8")
        res = self.run_check(paper)
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("Citation [9] has no entry", res.stdout)
        self.assertIn("Em dash", res.stdout)


if __name__ == "__main__":
    unittest.main()
