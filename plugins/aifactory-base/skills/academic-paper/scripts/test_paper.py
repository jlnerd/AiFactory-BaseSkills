"""Offline tests for the paper checkers: python3 -m unittest discover -s scripts"""

import json
import tempfile
import unittest
from pathlib import Path

import check_citations as cc
import check_paper as cp
import make_macros as mm
from texlib import cite_keys, parse_bib, read_tex

BIB = {"a": {"type": "misc"}}
DOC = "\\begin{document}\n%s\n\\end{document}"


class Tmp(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.dir = Path(holder.name)

    def write(self, name, text):
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return path


class Reading(Tmp):
    def test_inputs_comments_and_cites(self):
        self.write("s.tex", "\\citep[see][]{b, c} % \\cite{hidden}")
        main = self.write("main.tex", "\\cite{a} 5\\% \\input{s}")
        self.assertEqual(cite_keys(read_tex(main)), ["a", "b", "c"])

    def test_bib_nested_braces_and_bare_values(self):
        entry = parse_bib('@article{k, title={A {GPU} study}, year=2024, doi="10.1/x"}')["k"]
        self.assertEqual((entry["title"], entry["year"], entry["doi"]),
                         ("A GPU study", "2024", "10.1/x"))


class Macros(Tmp):
    def test_names_and_formats(self):
        path = self.write("main.json", json.dumps(
            {"top1": {"mlp_v2": {"value": 0.5, "format": "{:.1%}"}}, "n": 10}))
        out = mm.build([path])
        self.assertIn("\\newcommand{\\resMainTopOneMlpVTwo}{50.0\\%}", out)
        self.assertIn("\\newcommand{\\resMainN}{10}", out)

    def test_unformatted_float_and_clash_are_refused(self):
        with self.assertRaises(ValueError):
            mm.build([self.write("a.json", '{"x": 0.1}')])
        with self.assertRaises(ValueError):
            mm.build([self.write("b.json", '{"x_y": 1, "xY": 2}')])


class Paper(Tmp):
    def errors(self, body, anonymous=False):
        return cp.check_tex(DOC % body, BIB, anonymous)[0]

    def test_clean(self):
        body = ("\\cite{a} \\ref{t}\\begin{table}\\caption{c}\\label{t}\\end{table}"
                "\\includegraphics[width=0.5\\linewidth]{f}")
        self.assertEqual(cp.check_tex(DOC % body, BIB, True), ([], []))

    def test_each_error(self):
        for body in ("TODO", "\\cite{zz}", "\\ref{gone}",
                     "\\begin{figure}\\caption{c}\\label{f}\\end{figure}"):
            self.assertEqual(len(self.errors(body)), 1, body)

    def test_anonymity(self):
        for body in ("x@example.org", "github.com/someone/repo", "our previous work",
                     "\\author{Jane Doe}", "\\section*{Acknowledgments}"):
            self.assertTrue(self.errors(body, anonymous=True), body)
            self.assertFalse(self.errors(body), body)

    def test_typed_numbers_warn_but_generated_macros_do_not(self):
        self.assertEqual(cp.check_tex(DOC % "\\newcommand{\\resA}{97.1\\%}", BIB, False)[1], [])
        self.assertEqual(len(cp.check_tex(DOC % "we get 97.1\\%", BIB, False)[1]), 1)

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

    def test_ordinary_latex_is_not_an_error(self):
        body = ("\\href{http://x.org}{y} \\citestyle{plain} $\\frac{{1}}{2}$ \\ref{p}"
                "\\begin{figure}\\label{sub}\\caption{c}\\label{p}\\end{figure}")
        self.assertEqual(self.errors(body), [])

    def test_author_with_extras_is_not_anonymous(self):
        for body in ("\\author{Jane Doe\\thanks{X}}", "\\author{Jane Doe \\\\ \\texttt{MIT}}"):
            self.assertTrue(self.errors(body, anonymous=True), body)
        self.assertFalse(self.errors("\\author{Anonymous Author(s) \\\\ Affiliation}", anonymous=True))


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


if __name__ == "__main__":
    unittest.main()
