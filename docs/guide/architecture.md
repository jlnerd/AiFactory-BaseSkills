# Architecture

The repository is a Claude Code plugin marketplace with one plugin, `aifactory-base`.

```
AiFactory-BaseSkills
  .claude-plugin/marketplace.json     lists the plugins
  plugins/aifactory-base/
    .claude-plugin/plugin.json        name and version
    skills/<name>/SKILL.md            one folder per skill
  tests/test_pack.py                  offline checks
  docs/                               this site
```

A skill is a `SKILL.md` with a name, a description that tells Claude when to use it, and instructions. Scripts, references and templates sit in the same folder.

## How the skills build on each other

| Skill | Uses |
| --- | --- |
| `new-work` | Hands picked work to the two issue skills or `wayfinder` |
| `refine-ideas` | `plan-through-questioning`, optional `text-to-speech`; hands refined dossiers to `wayfinder`, `academic-paper`, `white-paper`, `experiment-report`, `html-presentation`, `big-plan`, the two issue skills, `podcast`, or `audiobook` |
| `wayfinder` | `plan-through-questioning`, the two issue skills, `experiment-report`, `text-to-speech`, `html-presentation` |
| `academic-paper` | `wayfinder`, `experiment-report`, `text-to-speech`, `plan-through-questioning` |
| `white-paper` | `plan-through-questioning`, `academic-paper` (literature, preprint, visual references and citation checker), `text-to-speech`, optional `html-presentation` |
| `run-multi-phase-issue` | `big-plan`, `performance-review-and-fix`, `integrate-learnings`, `plan-through-questioning` |
| `run-single-phase-issue` | `plan-through-questioning`; hands big issues to `run-multi-phase-issue` |
| `big-plan` | Can follow `plan-through-questioning` |
| `experiment-report` | `text-to-speech` |
| `html-presentation` | `experiment-report` (reads the docs theme), `podcast` (voices the slides) |
| `audiobook`, `podcast` | `text-to-speech` |

A skill reads the one it builds on instead of copying it, so a fix in one place reaches the others.

## Other plugins

[GameDevSkills](https://github.com/jlnerd/GameDevSkills) builds its game pipeline on this plugin in the same way.
