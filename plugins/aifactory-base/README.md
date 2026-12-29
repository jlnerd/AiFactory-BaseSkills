# aifactory-base

The base plugin of the [AiFactory BaseSkills](https://github.com/jlnerd/AiFactory-BaseSkills) marketplace. It packages the core Claude Code skills an AI software factory relies on to take work from idea to shipped code, so every factory project can install one shared, versioned set of skills instead of copying them between repositories.

## Install

```
/plugin install aifactory-base --marketplace jlnerd/AiFactory-BaseSkills
```

For claude.ai, the desktop app and older Claude Code versions, see the [install guide](https://jlnerd.github.io/AiFactory-BaseSkills/guide/install).

Skills are invoked as `/aifactory-base:<skill-name>`, or picked up automatically by Claude when a task matches a skill's description. No setup or credentials are needed; `podcast`, `text-to-speech` and `audiobook` also need `ffmpeg` and `uv`.

## Skills

| Skill | What it does |
| --- | --- |
| [`new-work`](skills/new-work/SKILL.md) | Finds the next work worth doing in a repository or across a project, ranks it, files what you pick and asks before starting sessions. Preferences are kept in each repository. |
| [`plan-through-questioning`](skills/plan-through-questioning/SKILL.md) | Interviews you in rounds until a plan, design, or loose idea is fully worked out, offering concept mockups when the idea is a new game. Adapted from Matt Pocock's `grill-me`; see [NOTICE.md](NOTICE.md). |
| [`big-plan`](skills/big-plan/SKILL.md) | Has an Opus sub-agent write a multi-part SDLC plan for a task: requirements, design, implementation, simplify and performance passes, tests, security, docs, and live QA that loops back until it passes. The plan is never committed. |
| [`run-multi-phase-issue`](skills/run-multi-phase-issue/SKILL.md) | Takes a GitHub issue to a merged pull request by orchestrating one fresh-context sub-agent per SDLC phase (plan, implement, simplify, performance, tests, security, docs, live QA, ship, review, review response, integrate learnings, merge, follow-ups), with a prefixed progress comment per phase. Merges automatically when CI is green and review is resolved. |
| [`run-single-phase-issue`](skills/run-single-phase-issue/SKILL.md) | Takes a small, well-scoped GitHub issue to a merged pull request in one pass: an Opus Plan sub-agent writes the plan, then one agent implements with tests, simplifies, opens the PR, and merges on green CI and resolved review. Stops and recommends `run-multi-phase-issue` when the issue is too big. |
| [`performance-review-and-fix`](skills/performance-review-and-fix/SKILL.md) | Profiles code for CPU, memory, I/O, and build or bundle bottlenecks, then fixes them in an autonomous, test-guarded, measured loop. Use when something is slow or heavy. |
| [`integrate-learnings`](skills/integrate-learnings/SKILL.md) | Folds session learnings into `CLAUDE.md` and `.claude/rules/`, then compacts the instruction corpus under a token budget (default 20K, estimated) by moving detail into docs behind pointers. Offered after a merged PR or a corrected session; never edits without your yes. |
| [`wayfinder`](skills/wayfinder/SKILL.md) | Charts an effort too big for one session as a prioritized map of `[wayfinder:{type}:{map}:P{n}]` tickets on GitHub, resolves decision tickets by questioning, runs implement tickets through `run-multi-phase-issue` (follow-ups through `run-single-phase-issue`), then loops whole-map QA until it passes, and always finishes with an HTML report (an experiment report when warranted) with a spoken readout, plus an HTML presentation. UI looks are settled by choosing among rendered mockups before any UI is built. For a new game, charting can optionally include concept mockups. Each ticket runs in a fresh context (a sub-agent, or a separate session for implement tickets). Manual-invoke only, with one human go before execution. Adapted from Matt Pocock's `wayfinder`; see [NOTICE.md](NOTICE.md). |
| [`podcast`](skills/podcast/SKILL.md) | Makes a podcast episode (MP3 with chapters, plus transcript) from files, a slide deck, PDF, web page, repository or topic. Claude writes the script; speech runs locally (Kokoro) by default, with optional OpenAI or ElevenLabs voices. Use for `/podcast`, "turn this into a podcast" or an audio overview. |
| [`text-to-speech`](skills/text-to-speech/SKILL.md) | Reads any page or text aloud, with character voices and explained figures, and puts a player on the page. `audiobook` and `podcast` build on it. |
| [`audiobook`](skills/audiobook/SKILL.md) | Narrates a book or long document word for word, one chapter at a time, in voices fixed by a cast file, with a check for dropped words, a list of out-of-date recordings, and an optional combined M4B or MP3. Use when text should be read aloud as written; for a conversation about it, use `podcast`. |
| [`experiment-report`](skills/experiment-report/SKILL.md) | Writes a machine learning experiment up as a structured Markdown report with light and dark figures, rendering checks in both, sourced reporting standards and statistics, a mechanical checker, optional self-contained HTML in the docs site's colours, a required review of the first draft by four independent sub-agents, and a spoken readout playable from the top (made with `text-to-speech`). Use to write up or review an experiment, benchmark or ablation. |
| [`academic-paper`](skills/academic-paper/SKILL.md) | Takes a research idea to a submission-ready paper (NeurIPS, ICML, ICLR style, or a journal) by wrapping `wayfinder`: three or more research rounds, a protocol frozen before experiments, experiment reports, the written paper, then a fresh panel of reviewers, a reproducer and an auditor looped with fixes until an exit bar is met. Checks citations, claims, anonymity and length; ships the paper as one HTML page with a spoken readout at the top (PDF export on request). Also writes research-review papers, sourced syntheses with no experiments, in waves of agents with independent source checking. Manual-invoke only. |
| [`html-presentation`](skills/html-presentation/SKILL.md) | Narrated HTML slide deck with demo clips, presenter notes, Play mode and MP4 export, in a per-repository design template, with four story arcs and a guarded publish to GitHub Pages. |
