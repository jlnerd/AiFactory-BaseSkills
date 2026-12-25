#!/usr/bin/env python3
"""Estimate the tokens in a repo's always-loaded agent instruction corpus.

Counts CLAUDE.md, CLAUDE.local.md, AGENTS.md, and GEMINI.md files (root and
nested), their @imports, and .claude/rules/*.md / .agents/rules/*.md files with
no `paths:` frontmatter. User-level ~/.claude and ~/.gemini/config files are
reported separately and never edited. Tokens are estimated at ~4 characters per
token (typically 10-20% off), so the output is labeled an estimate.

Usage: corpus_tokens.py [repo_root] [--budget N]
Exit status: 0 under budget, 1 over budget.
"""
import argparse
import os
import re
import sys

SKIP_DIRS = {".git", "node_modules", ".venv", "build", "dist", ".next"}
INSTRUCTION_FILES = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "GEMINI.md"}
IMPORT_RE = re.compile(r"(?<![\w`])@([\w./~-]+\.\w+)")


def est(text):
    return (len(text) + 3) // 4


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None


def path_scoped(text):
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    return bool(m and re.search(r"^paths\s*:", m.group(1), re.M))


def collect(root, seen, out, depth=0):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            p = os.path.join(dirpath, name)
            rel = os.path.relpath(p, root)
            in_rules = name.endswith(".md") and (
                rel.startswith(os.path.join(".claude", "rules") + os.sep)
                or rel.startswith(os.path.join(".agents", "rules") + os.sep)
            )
            if name in INSTRUCTION_FILES or in_rules:
                add(p, root, seen, out, depth, is_rule=in_rules)


def add(p, root, seen, out, depth, is_rule=False):
    p = os.path.realpath(p)
    if p in seen or depth > 4:
        return
    text = read(p)
    if text is None:
        return
    if is_rule and path_scoped(text):
        return
    seen.add(p)
    out.append((os.path.relpath(p, root), est(text)))
    for ref in IMPORT_RE.findall(text):
        q = os.path.expanduser(ref) if ref.startswith("~") else os.path.join(os.path.dirname(p), ref)
        if os.path.isfile(q) and q.endswith(".md"):
            add(q, root, seen, out, depth + 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--budget", type=int, default=20000)
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    seen, rows = set(), []
    collect(root, seen, rows)
    total = sum(t for _, t in rows)
    print("Estimated tokens (~4 chars/token; an estimate, not an API count)")
    for rel, t in sorted(rows, key=lambda r: -r[1]):
        print(f"{t:>8}  {rel}")
    print(f"{total:>8}  TOTAL repo corpus (budget {a.budget}: {'OVER' if total > a.budget else 'ok'})")
    user_paths = []
    claude_home = os.path.expanduser("~/.claude")
    user_paths.append(os.path.join(claude_home, "CLAUDE.md"))
    for dp, _, fs in os.walk(os.path.join(claude_home, "rules")):
        user_paths.extend(os.path.join(dp, f) for f in fs if f.endswith(".md"))
    gemini_home = os.path.expanduser("~/.gemini/config")
    for fname in ("GEMINI.md", "AGENTS.md"):
        user_paths.append(os.path.join(gemini_home, fname))
    for dp, _, fs in os.walk(os.path.join(gemini_home, "rules")):
        user_paths.extend(os.path.join(dp, f) for f in fs if f.endswith(".md"))
    user = []
    seen_user = set()
    for p in user_paths:
        rp = os.path.realpath(p)
        if rp in seen_user:
            continue
        t = read(p)
        if t is not None and not path_scoped(t):
            seen_user.add(rp)
            user.append((p, est(t)))
    if user:
        print("User-level (reported only, never edited):")
        for p, t in user:
            print(f"{t:>8}  {p}")
    sys.exit(1 if total > a.budget else 0)


if __name__ == "__main__":
    main()
