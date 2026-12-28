#!/usr/bin/env python3
"""Offline tests for new_work.py: unreadable repositories and closing references."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import new_work


def fake_gh(unread=(), pulls=()):
    def gh(path, *, params=""):
        _, owner, name, kind = path.split("/")[:4]
        if f"{owner}/{name}" in unread:
            raise new_work.GhError(f"gh api {path}: HTTP 404")
        return list(pulls) if kind == "pulls" else []

    return gh


class UnreadRepos(unittest.TestCase):
    def run_scan(self, repos, unread):
        with tempfile.TemporaryDirectory() as tmp:
            out = str(Path(tmp) / "scan.json")
            args = ["scan", "--out", out]
            for repo in repos:
                args += ["--repo", repo]
            text = io.StringIO()
            with mock.patch.object(new_work, "gh", fake_gh(unread)), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = new_work.main(args)
            with contextlib.redirect_stdout(text):
                self.assertEqual(new_work.main(["summary", "--scan", out]), 0)
            return code, json.loads(Path(out).read_text()), text.getvalue()

    def test_nothing_readable_fails_and_is_named(self):
        repos = ["acme/a", "acme/b"]
        code, data, summary = self.run_scan(repos, unread=repos)
        self.assertEqual(code, 1)
        self.assertEqual(len(data["notes"]), 2)
        self.assertIn("not read (2):", summary)
        for repo in repos:
            self.assertIn(f"{repo}: could not read", summary)

    def test_partial_scan_succeeds_and_names_the_unread_repo(self):
        code, data, summary = self.run_scan(["acme/a", "acme/b"], unread=["acme/b"])
        self.assertEqual(code, 0)
        self.assertEqual(data["repos"], ["acme/a"])
        self.assertIn("acme/b: could not read", summary)

    def test_readable_but_empty_repo_succeeds(self):
        code, _, summary = self.run_scan(["acme/a"], unread=[])
        self.assertEqual(code, 0)
        self.assertNotIn("not read", summary)


class ClosingReferences(unittest.TestCase):
    def test_accepted_forms(self):
        words = "close closes closed fix fixes fixed resolve resolves resolved".split()
        forms = [f"{word} #5" for word in words] + [
            "Part of #5",
            "Closes: #5",
            "Fixes acme/a#5",
            "Fixes ACME/A#5",
            "Closes https://github.com/acme/a/issues/5",
            "Not ready before. Closes #5",
        ]
        for body in forms:
            with self.subTest(body=body):
                self.assertEqual(new_work.closing_numbers(body, "acme/a"), {"5"})

    def test_ignored_forms(self):
        for body in [
            "This does not close #5",
            "It doesn't close #5",
            "It doesn\u2019t fix #5",
            "This does not fully close #5",
            "This does not close or fix #5",
            "This never fixes #5",
            "This does not\nclose #5",
            "No longer closes #5",
            "prefix #5",
            "disclose #5",
            "closes 5 bugs",
        ]:
            with self.subTest(body=body):
                self.assertEqual(new_work.closing_numbers(body, "acme/a"), set())

    def test_another_repos_issue_is_not_attributed_here(self):
        for body in ["Closes acme/b#5", "Closes https://github.com/acme/b/issues/5"]:
            with self.subTest(body=body):
                pulls = [{"number": 1, "body": body, "head": {"ref": "topic"}}]
                with mock.patch.object(new_work, "gh", fake_gh(pulls=pulls)):
                    self.assertEqual(new_work.linked_prs_for("acme/a"), {})


if __name__ == "__main__":
    unittest.main()
