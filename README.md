# AiFactory BaseSkills

<iframe src="https://github.com/sponsors/jlnerd/button" title="Sponsor jlnerd" height="32" width="114" style="border: 0; border-radius: 6px;"></iframe>

Find this useful? [Sponsor my work](https://github.com/sponsors/jlnerd) to support continued development.

Core [Claude Code](https://code.claude.com) skills for running an **AI software factory**, where Claude agents take work from idea to shipped code.

This repository is a Claude Code **plugin marketplace**. It currently publishes one plugin, `aifactory-base`, which holds the base skills that every factory project shares.

Included skills: `new-work`, `refine-ideas`, `plan-through-questioning`, `big-plan`, `run-multi-phase-issue`, `run-single-phase-issue`, `performance-review-and-fix`, `integrate-learnings`, `wayfinder`, `podcast`, `text-to-speech`, `audiobook`, `experiment-report`, `academic-paper`, `white-paper`, and `html-presentation`.

**Docs:** <https://jlnerd.github.io/AiFactory-BaseSkills/>

## Install

### claude.ai and the Claude desktop app

This adds the plugin to your account, so you have it in chat, Cowork and Claude Code, including cloud sessions.

1. Open [Customize > Plugins](https://claude.ai/customize/plugins).
2. Select **Add > Add marketplace > Add from a repository** and enter `jlnerd/AiFactory-BaseSkills`.
3. Add the `aifactory-base` plugin from that marketplace.
4. Start a new session.

### Claude Code

Skip this if you added the plugin on claude.ai and Claude Code is signed in to the same account: it syncs on its own. A plugin installed this way stays on that machine.

In a session (2.1.275 or later):

```text
/plugin install aifactory-base --marketplace jlnerd/AiFactory-BaseSkills
```

From a shell or setup script (2.1.292 or later):

```bash
claude plugin install aifactory-base --marketplace jlnerd/AiFactory-BaseSkills
```

On older versions, add the marketplace and then install:

```text
/plugin marketplace add jlnerd/AiFactory-BaseSkills
/plugin install aifactory-base@aifactory-base
```

### Check that it worked

Skills are named after the plugin, for example `/aifactory-base:big-plan`. Type `/` to see them, or run `claude plugin list` in a shell.

## Skills

- `new-work`: finds and ranks the next work worth doing in a repository or across a project (issues, improvements, studies), files what you pick and asks before starting sessions. Use it when you wonder what to do next.
- `refine-ideas`: turns loose ideas, brainstorms, and notes into a structured Markdown dossier and self-contained HTML report through loops of ticketed questioning, research, and prototypes (on GitHub Issues or `.refine-ideas/<slug>/`), then hands off to the right downstream skill (`wayfinder`, `academic-paper`, `white-paper`, `experiment-report`, `html-presentation`, `big-plan`, issue runners, `podcast`, or `audiobook`). Use it before you know the destination.
- `plan-through-questioning`: interviews you in rounds until a plan is fully worked out, offering concept mockups when the idea is a new game. Adapted from Matt Pocock's [grill-me](https://github.com/mattpocock/skills) (MIT); see [NOTICE.md](plugins/aifactory-base/NOTICE.md).
- `big-plan`: an Opus sub-agent writes a full SDLC plan for a task (requirements through live QA, with simplify and performance passes); never committed, posted to the issue if there is one. Run it after `plan-through-questioning` if you want an interview first.
- `run-multi-phase-issue`: orchestrates one sub-agent per SDLC phase to take a GitHub issue to a merged pull request, with a prefixed progress comment per phase. It merges on green CI and resolved review without asking.
- `run-single-phase-issue`: takes a small, well-scoped GitHub issue to a merged pull request in one pass, with one agent plus an Opus Plan sub-agent for the plan and a simplify pass. It merges on green CI and resolved review without asking; for big issues use `run-multi-phase-issue`.
- `performance-review-and-fix`: profiles code to find bottlenecks, then fixes them in a test-guarded, measured loop to cut CPU/wall time, memory, I/O, and build or bundle cost.
- `integrate-learnings`: folds session learnings into `CLAUDE.md` and `.claude/rules/`, then compacts the instruction corpus under a token budget (default 20K) by moving detail into docs behind pointers. Use after a merged PR or a corrected session.
- `wayfinder`: charts an effort too big for one session as a prioritized map of `[wayfinder:{type}:{map}:P{n}]` tickets on GitHub, resolves decision tickets by questioning, runs implement tickets through `run-multi-phase-issue` (follow-ups through `run-single-phase-issue`), then loops whole-map QA until it passes, and always finishes with an HTML report (an experiment report when warranted) with a spoken readout, plus an HTML presentation. UI looks are settled by choosing among rendered mockups before any UI is built. For a new game, charting can optionally include concept mockups. Each ticket runs in a fresh context (a sub-agent, or a separate session for implement tickets). Manual-invoke only; adapted from Matt Pocock's [wayfinder](https://github.com/mattpocock/skills) (MIT); see [NOTICE.md](plugins/aifactory-base/NOTICE.md).
- `podcast`: turns any context (Markdown, a slide deck, PDF, web page, repository or topic) into a two-host MP3 with chapters and a transcript, voiced locally with Kokoro or, on request, OpenAI or ElevenLabs. Run it with `/podcast`. Pipeline adapted from [Podcastfy](https://github.com/souzatharsis/podcastfy) (Apache-2.0); see [NOTICE.md](plugins/aifactory-base/NOTICE.md).
- `text-to-speech`: reads any page or text aloud in its own words, with characters' voices for dialogue and plain-speech explanations of figures and tables, and puts a player at the top of the page. Use it for a readout of anything.
- `audiobook`: reads a book or long document aloud word for word, one chapter at a time, with one narrator, optional character voices held constant by a cast file, and an optional single M4B or MP3 of the whole book. The book form of `text-to-speech`.
- `experiment-report`: writes a machine learning experiment up as a Markdown report with dark and light figures checked in both modes and HTML in the docs site's colours, sound statistics, has independent sub-agents review the first draft, and puts a spoken readout of the report at the top by default. Use it to write up or review an experiment, benchmark or ablation.
- `academic-paper`: takes a research idea to a submission-ready paper by wrapping `wayfinder`: default research rounds, a frozen protocol, experiments with reports, the paper, then simulated peer review and reproduction looped with fixes, shipped as an HTML page with a spoken readout of the paper at the top (PDF export on request). Also writes research-review papers (sourced syntheses with no experiments) in waves of agents with independent source checking. Manual-invoke only.
- `white-paper`: briefs, writes, independently reviews, and opens a pull request for practitioner white papers on any VitePress or docs site (`docs/white-papers/`), with inline SVG figures, a spoken readout (`text-to-speech`), an optional companion deck (`html-presentation`), preprint-aware literature search, and an adaptive mechanical checker (`check-paper.mjs`).
- `html-presentation`: makes a narrated HTML slide deck with recorded demos, presenter notes, a Play button and an optional MP4, in a design template the repository keeps (first run interviews you with rendered samples), using one of four story arcs, publishable to GitHub Pages. Use for presentations, talks and demo walkthroughs.

## Repository layout

```
.
├── .claude-plugin/
│   └── marketplace.json          # marketplace catalog: lists the plugins below
├── plugins/
│   └── aifactory-base/
│       ├── .claude-plugin/
│       │   └── plugin.json       # plugin manifest: name, version, metadata
│       ├── skills/               # one folder per skill, each with a SKILL.md
│       └── README.md
├── docs/                         # VitePress site
├── .github/workflows/validate.yml  # CI: validates the marketplace and every plugin
└── LICENSE
```

## Development

Validate the marketplace and plugin locally with the Claude Code CLI, the same checks CI runs:

```bash
claude plugin validate --strict .
claude plugin validate --strict plugins/aifactory-base
python3 tests/test_pack.py
npm ci && npm run docs:build
```

`test_pack.py` also runs every skill's `scripts/test_*.py`. Tests that need ffmpeg, pandoc or pyyaml skip without them.

Preview the docs with `npm run docs:dev`. The site is served from the `gh-pages` branch.

### Adding a skill

1. Create `plugins/aifactory-base/skills/<skill-name>/SKILL.md` with YAML frontmatter containing `name` and `description`. The description is what Claude matches requests against, so say *when* to use the skill.
2. Put any supporting files (scripts, references, templates) in the same skill folder.
3. Add the skill to `docs/.vitepress/skills.mts` and `docs/skills/index.md`, then run the commands above.
4. Bump `version` in `plugins/aifactory-base/.claude-plugin/plugin.json` following [semver](https://semver.org).

## Contributing

Issues and pull requests are welcome. Every pull request must pass the **Validate** workflow.

## License

[Apache License 2.0](LICENSE)

## About the author

Learn more about John Leonard on his [Portfolio page](https://jlnerd.github.io/Portfolio/).
