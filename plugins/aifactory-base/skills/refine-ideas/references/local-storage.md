# Local storage fallback for refine-ideas

Use this layout when there is no target repository, when the user wants brainstorms kept local/private, or when a public repository fails the privacy check.

## Directory layout

```text
.refine-ideas/<slug>/
  board.md                         # root intake & live index (same sections as GitHub board)
  tickets/
    001-questioning-<topic>.md     # one markdown file per ticket
    002-research-<topic>.md
    003-prototype-<topic>.md
    004-synthesis-round-1.md
  prototypes/
    003-<topic>/                   # rough HTML mockups, outlines, or throwaway sketches
  synthesis/
    round-1/
      handoff.md                   # structured Markdown handoff dossier
      index.html                   # self-contained HTML report
```

If `.refine-ideas/` sits inside a git repository, check `.gitignore` (or remind the user not to stage it) so private brainstorms are never committed accidentally. Never commit `.refine-ideas/` to the default branch.

## Ticket file format

Every file in `tickets/` mirrors the GitHub issue metadata in YAML frontmatter:

```markdown
---
id: 2
type: research
priority: P1
status: open        # open | claimed | closed
blocked_by: []      # integer ticket ids
title: Survey prior approaches to local-first sync
---

## Prompt / question
<sharp question or research brief>

## Resolution
<added when closed: concise cited findings, decision summary, or artifact link>
```

Keep ticket IDs monotonically increasing (`001`, `002`, `003`, ...). Match the exact title convention when referencing tickets: `[refine-ideas:{type}:{slug}:P{priority}] {title}`.

## Operations

- **Create board**: Create `.refine-ideas/<slug>/board.md` with YAML frontmatter (`slug`, `status: open`, `ready: false`, `domain_lens`, `next_id: 1`) and the standard board sections (`Raw notes / seed`, `Working direction`, `Candidate destinations`, `Domain lens`, `Decisions so far`, `Not yet specified`, `Out of scope`).
- **Frontier**: List files under `tickets/` with `status: open` whose `blocked_by` IDs are all `status: closed`. Sort by `priority` (`P0` → `P3`), then `id`.
- **Claim**: Update `status: claimed` before dispatching the sub-agent.
- **Resolve**: Append the resolution under `## Resolution`, set `status: closed`, and append one line `- [<title>](tickets/<filename>): <one-line gist>` to `board.md` under `## Decisions so far`.
- **Ready gate**: Set `ready: true` in `board.md` frontmatter when a `synthesis` round awaits the user's satisfaction check; flip back to `false` if looping.
- **Close / handoff**: Append the handoff summary to `board.md`, set `ready: false` and `status: closed`, and link `synthesis/round-<N>/handoff.md` and the downstream target.
- **Resume**: Given `.refine-ideas/<slug>/` (or just the slug in the current workspace), read `board.md` and scan `tickets/` frontmatter to continue from the frontier.
