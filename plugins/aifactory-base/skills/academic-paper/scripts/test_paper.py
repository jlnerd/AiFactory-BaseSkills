"""Offline tests for the paper checkers: python3 -m unittest discover -s scripts"""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import check_citations as cc
import check_paper as cp
import paperlib as pl

PANDOC = unittest.skipUnless(shutil.which("pandoc"), "pandoc is not installed")


class Tmp(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.dir = Path(holder.name)

    def write(self, name, text):
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return path


class Tokens(Tmp):
    def test_results_and_numbering(self):
        self.write("main.json", json.dumps({"acc": {"value": 0.5, "format": "{:.1%}"}, "n": 10}))
        values = pl.load_results(self.dir)
        text, problems = pl.expand("{{res:main.acc}} of {{res:main.n}}; Figure {{fig:b}}. "
                                   "Figure {{def:fig:a}}. {{fig:a}} Figure {{def:fig:b}}.", values)
        self.assertEqual((text, problems), ("50.0% of 10; Figure 2. Figure 1. 1 Figure 2.", []))

    def test_problems(self):
        for body in ("{{res:main.no}}", "{{fig:gone}}", "{{def:tab:t}}"):
            self.assertEqual(len(pl.expand(body, {})[1]), 1, body)

    def test_unformatted_float_is_refused(self):
        self.write("a.json", '{"x": 0.1}')
        with self.assertRaises(ValueError):
            pl.load_results(self.dir)

    def test_bib_nested_braces_and_bare_values(self):
        entry = pl.parse_bib('@article{k, title={A {GPU} study}, year=2024, doi="10.1/x"}')["k"]
        self.assertEqual((entry["title"], entry["year"], entry["doi"]),
                         ("A GPU study", "2024", "10.1/x"))


@PANDOC
class Paper(Tmp):
    def check(self, body, anonymous=False):
        self.write("refs.bib", "@misc{a, title={T}, author={Doe, J}, year={2020}}")
        return cp.check_text(self.write("paper.md", "# T\n\n" + body), {}, anonymous)

    def test_clean_and_math_code_and_email_are_not_citations(self):
        body = "As shown [@a]. $x_{{1}} = 2.5$ `@nope` mail x@example.org"
        self.assertEqual(self.check(body), ([], []))

    def test_each_error(self):
        for body in ("TODO", "[@zz]", "{{fig:gone}}", "![x](none.png)"):
            self.assertTrue(self.check(body)[0], body)

    def test_anonymity(self):
        for body in ("x@example.org", "github.com/someone/repo", "our previous work",
                     "**Authors:** Jane Doe", "## Acknowledgements"):
            self.assertTrue(self.check(body, anonymous=True)[0], body)
        self.assertEqual(self.check("**Authors:** Anonymous", anonymous=True)[0], [])

    def test_typed_numbers_warn(self):
        self.assertEqual(len(self.check("we get 97.1%")[1]), 1)

    def test_word_count_stops_at_references(self):
        self.assertEqual(cp.body_words("one two\n\n## References\n\nthree"), 2)

    def test_build(self):
        import build_paper

        self.write("refs.bib", "@misc{a, title={Zebra}, author={Doe, Jo}, year={2020}}")
        source = self.write("paper.md", "# My title\n\nWe get {{res:main.n}} [@a]. $x^2$\n")
        self.write("main.json", '{"n": 42}')
        html = build_paper.build(source, self.dir)
        # No docs site: the page starts in the system's theme, light without scripts.
        for part in ("<title>My title</title>", "We get 42", "Zebra", "<math",
                     'data-report-theme="light" data-appearance="auto"',
                     "matchMedia('(prefers-color-scheme: dark)')", ":root[data-report-theme=dark]{--bg:#000000"):
            self.assertIn(part, html)

    def test_wide_table_has_no_equal_columns(self):
        import build_paper

        long = "a long cell " * 8
        source = self.write("paper.md", f"# T\n\n| a | b |\n|---|---|\n| {long} | {long} |\n")
        self.assertIn("<colgroup>", pl.pandoc(source.read_text(), "-t", "html5", "--wrap=none"))
        html = build_paper.build(source, self.dir)
        self.assertNotIn("<colgroup>", html)
        self.assertEqual(html.count('<div class="table"><table'), 1)
        self.assertEqual(html.count("</table></div>"), 1)


class Claims(Tmp):
    def test_claims(self):
        self.write("r.json", "{}")
        head = "| id | claim | evidence | status |\n"
        (self.dir / "results").mkdir()
        self.write("results/r.json", "{}")
        head += "| --- | --- | --- | --- |\n"
        good = self.write("claims.md", head + "| C1 | x | results/r.json | supported |\n| C2 | y | | dropped |\n")
        self.assertEqual(cp.check_claims(good), [])
        ok = "| C1 | x | results/r.json | supported |\n"
        for row in ("| C2 | x | | supported |", "| C2 | x | results/no.json | supported |",
                    "| C2 | x | r.json | supported |", "| C2 | x | /etc/hostname | supported |",
                    "| C2 | x | results/r.json | planned |", "| **C2** | x | | planned |"):
            self.assertEqual(len(cp.check_claims(self.write("c.md", head + ok + row))), 1, row)
        dropped = self.write("d.md", head + "| C1 | x | | dropped |\n")
        self.assertEqual(len(cp.check_claims(dropped)), 1)



class Citations(unittest.TestCase):
    ENTRY = {"title": "Deep learning", "author": "LeCun, Yann and Bengio, Yoshua",
             "year": "2015", "doi": "10.1038/nature14539"}
    RECORD = {"title": "Deep learning", "authors": ["LeCun", "Bengio"], "year": 2015,
              "source": "crossref"}

    def status(self, record=RECORD, **change):
        return cc.compare({**self.ENTRY, **change}, record)[0]

    def test_match_and_mismatches(self):
        self.assertEqual(self.status(), "verified")
        self.assertEqual(self.status(author="Yann LeCun"), "verified")
        self.assertEqual(self.status(author="Goodfellow, Ian"), "mismatch")
        self.assertEqual(self.status(title="Shallow forests"), "mismatch")
        self.assertEqual(self.status(year="2001"), "mismatch")
        self.assertEqual(self.status(record=None), "missing")
        oliver = {**self.RECORD, "authors": ["Oliver"]}
        self.assertEqual(self.status(record=oliver, author="Li, Wei"), "mismatch")
        glued = {**self.RECORD, "authors": ["LeCunYann"]}
        self.assertEqual(self.status(record=glued), "verified")
        self.assertEqual(self.status(author=""), "unchecked")
        self.assertEqual(self.status(year=""), "unchecked")

    def test_no_identifier_and_no_match_is_unchecked_not_missing(self):
        self.assertEqual(self.status(record={**self.RECORD, "title": "Other"}, doi=""),
                         "unchecked")

    def test_arxiv_id(self):
        self.assertEqual(cc.arxiv_id({"eprint": "1706.03762v5"}), "1706.03762")
        self.assertEqual(cc.arxiv_id({"journal": "arXiv preprint arXiv:2602.05930"}), "2602.05930")
        self.assertIsNone(cc.arxiv_id({"url": "https://example.org/2024.12345"}))

    def test_hal_and_iacr_ids(self):
        self.assertEqual(cc.hal_id({"url": "https://hal.science/hal-01000001v2"}), "hal-01000001")
        self.assertEqual(cc.hal_id({"hal_id": "HAL-01234567"}), "hal-01234567")
        self.assertIsNone(cc.hal_id({"url": "https://example.org/paper"}))
        self.assertEqual(cc.iacr_id({"url": "https://eprint.iacr.org/2020/001"}), "2020/001")
        self.assertEqual(cc.iacr_id({"eprint": "2024/1234", "howpublished": "Cryptology ePrint Archive"}), "2024/1234")
        self.assertEqual(cc.iacr_id({"eprint": "2023/42", "eprinttype": "IACR"}), None)
        self.assertIsNone(cc.iacr_id({"note": "seen 2024/1234"}))

    def test_datacite_hal_and_iacr_parsers(self):
        dc = cc.from_datacite({
            "data": {"attributes": {
                "titles": [{"title": "Functional traits of tree species"}],
                "creators": [{"familyName": "Both", "name": "Both, Sabine"}, {"name": "Doe, Jane"}],
                "publicationYear": 2019,
            }}
        })
        self.assertEqual(dc, {"title": "Functional traits of tree species", "authors": ["Both", "Doe"],
                              "year": 2019, "source": "datacite"})
        self.assertIsNone(cc.from_datacite({"data": {"attributes": {"titles": []}}}))
        hal = cc.from_hal({
            "title_s": ["Harmonic/Percussive Separation"],
            "authFullName_s": ["Derry Fitzgerald", "Antoine Liutkus"],
            "producedDateY_i": 2014,
        })
        self.assertEqual(hal, {"title": "Harmonic/Percussive Separation",
                               "authors": ["Fitzgerald", "Liutkus"], "year": 2014, "source": "hal"})
        iacr_html = (
            '<meta content="Elliptic Curves &amp; Order" name="citation_title">'
            '<meta name="citation_author" content="Manoj Gyawali">'
            "<meta name='citation_publication_date' content='2020/01/05'>"
        )
        self.assertEqual(cc.from_iacr(iacr_html), {
            "title": "Elliptic Curves & Order", "authors": ["Gyawali"], "year": 2020, "source": "iacr"
        })
        self.assertIsNone(cc.from_iacr("<html></html>"))

    def test_lookup_datacite_fallback_hal_and_iacr(self):
        from unittest import mock

        dc_body = json.dumps({"data": {"attributes": {
            "titles": [{"title": "Zenodo study"}],
            "creators": [{"familyName": "Lovelace"}],
            "publicationYear": 2025,
        }}}).encode("utf-8")
        hal_body = json.dumps({"response": {"docs": [{
            "title_s": ["HAL note"], "authFullName_s": ["Ada Lovelace"], "producedDateY_i": 2024
        }]}}).encode("utf-8")
        iacr_body = (
            '<meta name="citation_title" content="Crypto paper">'
            '<meta name="citation_author" content="Ada Lovelace">'
            '<meta name="citation_publication_date" content="2020">'
        ).encode("utf-8")

        def fake_get(url):
            if "api.crossref.org" in url:
                return None
            if "api.datacite.org" in url:
                return dc_body
            if "api.archives-ouvertes.fr" in url:
                return hal_body
            if "eprint.iacr.org" in url:
                return iacr_body
            raise AssertionError(f"unexpected URL: {url}")

        with mock.patch.object(cc, "get", side_effect=fake_get):
            self.assertEqual(cc.lookup({"doi": "10.5281/zenodo.12345"})["source"], "datacite")
            self.assertEqual(cc.lookup({"url": "https://hal.science/hal-01000001"})["source"], "hal")
            self.assertEqual(cc.lookup({"url": "https://eprint.iacr.org/2020/001"})["source"], "iacr")
        self.assertEqual(cc.compare({"title": "X", "url": "https://hal.science/hal-01000001"}, None)[0], "missing")
        self.assertEqual(cc.compare({"title": "X", "url": "https://eprint.iacr.org/2020/001"}, None)[0], "missing")


if __name__ == "__main__":
    unittest.main()
