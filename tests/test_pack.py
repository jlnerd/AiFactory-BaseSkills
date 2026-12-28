#!/usr/bin/env python3
"""Offline checks for the aifactory-base plugin: manifests, skills, links, and Antigravity compatibility."""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugins/aifactory-base"
SKILLS = sorted(p.name for p in (PLUGIN / "skills").iterdir() if p.is_dir())
MAX_RULE_BYTES = 24000


class Pack(unittest.TestCase):
    def test_every_skill_has_valid_frontmatter(self):
        for name in SKILLS:
            skill_md = PLUGIN / "skills" / name / "SKILL.md"
            self.assertTrue(skill_md.is_file(), f"missing {skill_md}")
            text = skill_md.read_text(encoding="utf-8")
            m = re.match(r"^---\n(.*?)\n---", text, re.S)
            self.assertIsNotNone(m, f"{skill_md}: missing YAML frontmatter")
            fm = m.group(1)
            self.assertIn(f"name: {name}", fm, f"{skill_md}: name must match folder {name}")
            self.assertRegex(fm, r"(?m)^description:\s*\S+", f"{skill_md}: missing description")

    def test_relative_links_resolve(self):
        for file in PLUGIN.rglob("*.md"):
            text = re.sub(r"```.*?```", "", file.read_text(encoding="utf-8"), flags=re.S)
            for link in re.findall(r"\]\((?!https?:|#|mailto:)([^)#]+)", text):
                if "{" in link or "<" in link:
                    continue
                self.assertTrue((file.parent / link).exists(), f"{file}: {link}")

    def test_docs_site_lists_every_skill(self):
        sidebar = (ROOT / "docs/.vitepress/skills.mts").read_text(encoding="utf-8")
        index = (ROOT / "docs/skills/index.md").read_text(encoding="utf-8")
        for name in SKILLS:
            self.assertIn(f"'{name}'", sidebar, f"{name}: add it to docs/.vitepress/skills.mts")
            self.assertIn(f"(./{name})", index, f"{name}: add it to docs/skills/index.md")

    def test_new_work_selftest(self):
        script = PLUGIN / "skills/new-work/scripts/new_work.py"
        run = subprocess.run([sys.executable, str(script), "selftest"], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_every_script_suite_passes(self):
        suites = sorted(PLUGIN.glob("skills/*/scripts/test_*.py"))
        self.assertTrue(suites, "no script test suites found")
        for suite in suites:
            name = suite.relative_to(PLUGIN / "skills")
            with self.subTest(suite=str(name)):
                # One process each: the suites import their siblings and change directory.
                run = subprocess.run([sys.executable, suite.name, "-v"], cwd=suite.parent,
                                     capture_output=True, text=True)
                for line in run.stderr.splitlines():
                    if "... skipped" in line or line.startswith("skipped "):
                        print(f"{name}: {line}", file=sys.stderr)
                self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_manifests_agree(self):
        market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"))
        claude_plugin = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
        agy_plugin = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(market["plugins"][0]["name"], claude_plugin["name"])
        self.assertEqual(claude_plugin["name"], agy_plugin["name"])

    def test_agents_config_resolves(self):
        cfg_path = ROOT / ".agents/plugins.json"
        self.assertTrue(cfg_path.is_file(), f"missing {cfg_path}")
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        for entry in cfg.get("entries", []):
            target = ROOT / entry["path"]
            self.assertTrue(target.is_dir(), f"{cfg_path}: missing path {entry['path']}")
            self.assertTrue(any((p / "plugin.json").is_file() for p in target.iterdir() if p.is_dir()),
                            f"{cfg_path}: no plugin.json under {entry['path']}")

    def test_agents_md_under_cap_if_present(self):
        agents_md = ROOT / "AGENTS.md"
        if agents_md.is_file():
            size = len(agents_md.read_bytes())
            self.assertLessEqual(size, MAX_RULE_BYTES, f"AGENTS.md is {size} bytes (max {MAX_RULE_BYTES})")


if __name__ == "__main__":
    unittest.main()
