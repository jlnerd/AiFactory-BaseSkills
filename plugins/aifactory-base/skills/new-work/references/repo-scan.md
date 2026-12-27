# Per-repository research brief

One pass per repository, about 25 tool calls at most. Read-only: it changes
nothing, on disk or on GitHub.

A sub-agent gets the repository name and local path, its rows from `scan.json`,
its preferences file and this brief. It reports in under 400 words and marks each
claim as measured or inferred.

## Depth ladder

Run D1 and D2 always. Run D3 **only** where they flagged something specific.

**D1, orientation (about 5 calls).** `CLAUDE.md`, `AGENTS.md`, `README`, any
roadmap or validation doc, and the filenames of decision records. This says what
the repository claims, what it admits is an assumption, and what was already
decided against. It finds no work on its own.

**D2, inventory (about 10 calls).** Directory layout, test inventory, and searches
for the things that usually go wrong:

- architecture guards, and modules that reach across a boundary the rules draw;
- `TODO`, `unverified`, `not run`, and assumption markers;
- generated files and whether anything checks them for drift;
- hot loops that redo setup work on every iteration;
- UI theming and accessibility checks, where there is a UI.

**D3, targeted reads (about 10 calls).** Two or three call chains chosen from D2
hits, read far enough to name the file and line and say what the fix is. Where
running the code is cheap, run it: that beats reading it.

## What to report

Per candidate: one-line claim, `file:line` evidence, category (architecture,
performance, UI, tests, docs, science, bug), rough effort, compute needed, and the
**dedupe check** (the issue titles and decision records searched, and why this is
not already filed or rejected).

Also report:

- what the repository can demonstrate today, validated versus assumed;
- the study or paper it could support, if any;
- anything it needs from the user (data, measurements, approvals).

## Common false positives

Work already in flight that looks like a gap, improvements already filed, checks
that already exist, designs a decision record rejected, and repeated CI re-run
issues that swamp a ranking unless clustered. Check a surprising number again
before it becomes a card.
