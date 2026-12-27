# Update the READMEs whenever you add a skill

Whenever you add, rename, or remove a skill under `plugins/aifactory-base/skills/`, update the docs in the same pull request:

- **Root `README.md`**: add or change the skill's bullet under `## Skills`.
- **`plugins/aifactory-base/README.md`**: add or change the skill's row in the `## Skills` table, linking the name to its `SKILL.md`.
- **Docs site**: add or change the skill in `docs/.vitepress/skills.mts`, `docs/skills/index.md` and, if it uses or is used by another skill, `docs/guide/architecture.md`. Skill pages are built from each `SKILL.md`; don't copy skill text into `docs/`. After the merge, publish the site (see `billing-pages-publish.md`).
- **`plugins/aifactory-base/.claude-plugin/plugin.json`**: bump `version` (semver). A new skill is a minor bump.
- **`plugins/aifactory-base/NOTICE.md`**: if the skill is adapted from someone else's work, add their attribution and license text, and say what you changed.

Keep each README entry to one line that says what the skill does and when to use it. Update the `Status` blurb in the root `README.md` if it no longer describes the repo.

Before opening the pull request, run:

```bash
claude plugin validate --strict .
claude plugin validate --strict plugins/aifactory-base
python3 tests/test_pack.py
npm run docs:build
```
