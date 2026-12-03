---
name: wayfinder
description: Take an effort too big for one agent session from a loose idea to a verified result, as a shared map of prioritized tickets on GitHub. Charts a destination, resolves decision tickets (questioning, research, prototype, task), then runs implement tickets through run-multi-phase-issue, processes their follow-ups through run-single-phase-issue, and loops whole-map QA until it passes. Use only when the user asks for wayfinder, a map, or "wayfinding" an effort. Merges to the default branch without asking once the user gives one go at the hand-off from decisions to implementation.
argument-hint: "[loose idea | map issue number or URL] [owner/repo]"
disable-model-invocation: true
---

<!-- Adapted from the `wayfinder` skill in https://github.com/mattpocock/skills
     (MIT, Copyright (c) 2026 Matt Pocock). See ../../NOTICE.md. -->

A loose idea has arrived, too big for one session, and wrapped in fog: the way to the **destination** isn't visible yet. This skill charts the way as a **map** (one GitHub issue) with **tickets** as its child issues, then works the tickets in priority order until the destination is reached and verified.

Unlike upstream, this map **executes**: once the decisions are settled and one explicit human **go** is given at the hand-off to implementation, it implements, follows up, and runs QA until the whole map passes. Because that merges to the default branch without asking, never start it on an effort you would not want shipped unattended.

You are the **orchestrator**. The issue tracker is the durable state: a fresh session given the map number resumes where the last one stopped. Commands (GitHub REST only; `gh pr` and `gh issue` may be refused) are in [references/github-operations.md](references/github-operations.md).

## Ticket titles and types

Every issue on the map, the map included, is titled:

```
[wayfinder:{type}:{map number}:P{priority}] {title}
```

For example `[wayfinder:questioning:42:P1] Decide the auth model`. The map's own title uses its own number and `P0`: `[wayfinder:map:42:P0] Billing rewrite`. The number is only known after the map is created, so charting creates it then renames it. Parse with `^\[wayfinder:(map|questioning|research|prototype|task|implement|qa):(\d+):P([0-3])\] `. Each issue also carries the label `wayfinder:{type}` (and the map `wayfinder:go` once approved) so queries don't depend on title parsing; if label and title disagree, the title wins and you fix the label.

**Priority**: P0 blocks the destination or the critical path, P1 required, P2 should have, P3 nice to have. Work the frontier by priority, then lowest issue number.

| Type | Mode | What it is | Resolved by |
| --- | --- | --- | --- |
| `map` | n/a | The index issue: Destination, Notes, Decisions so far, Not yet specified, Out of scope. | Closed when `qa` passes. |
| `questioning` | HITL | A decision settled by conversation. The default decision ticket. | `plan-through-questioning` inline, asking with `AskUserQuestion`. |
| `prototype` | HITL | "How should it look or behave", which talk can't settle. A cheap rough artifact to react to. | Build it, link it from the ticket, then settle it with the user via `AskUserQuestion`. The choice among variants is the user's, never yours. |
| `research` | AFK | A fact outside the working directory that a decision waits on. | A fresh-context sub-agent that reads docs, APIs and local resources and posts findings. No code. |
| `task` | Either | Manual work that must happen before a decision can be made (provisioning access, moving data so its shape can be seen). Earns its place by unblocking a decision, never by delivering the destination. | You alone where you can; otherwise a precise checklist for the user. |
| `implement` | AFK | A slice of the build. Its body names its runner: `Runner: run-multi-phase-issue` (planned work) or `Runner: run-single-phase-issue` (follow-ups, small QA fixes). | The named skill, through to a merged pull request. |
| `qa` | AFK | Whole-map verification, run once after everything else is closed. | A fresh-context sub-agent that drives the real system. See "QA loop". |

HITL tickets only resolve through a live exchange: never answer your own questions or pick the winning prototype for the user. Refer to tickets by their **title** in narration and in the map's Decisions so far, never by a bare number; the link wraps the title.

## The map

The map is an **index**, not a store: a decision lives in exactly one place, its ticket. Body:

```markdown
## Destination
<what reaching the end looks like: one or two lines>

## Notes
<domain, skills to consult, standing preferences. Notes cannot grant or withdraw execution: only the go does.>

## Decisions so far
- [<closed ticket title>](link): <one-line gist>

## Not yet specified
<fog: in-scope questions you can't yet state sharply; graduates as the frontier advances>

## Out of scope
<work ruled beyond the destination, with why; never graduates>
```

Open tickets aren't listed: they are the map's open child issues (GitHub sub-issues). Blocking uses GitHub's native **blocked-by** relationship. The **frontier** is the open, unblocked (every blocker closed), unclaimed children, ordered by priority then number.

**Fog or ticket?** Ticket when you can state the question precisely now, even if you can't answer it yet. Fog when you can't. Out of scope is a scoping decision, not fog: close the ticket (if one exists) and leave one line saying why.

A ticket is **claimed** by assigning it to the user driving the map (fall back to a `**[wayfinder] Claimed**` comment if assignment is refused), before any work, so concurrent sessions skip it.

## Chart the map

Invoked with a loose idea. All questions to the user go through `AskUserQuestion` (see `plan-through-questioning` for the rules: rounds, 2-4 options, recommended first).

1. **Name the destination** by running `plan-through-questioning` on the idea. The destination fixes scope, so settle it first, and include what "verified" means for it.
2. **Map the frontier**: a second, breadth-first round across the whole space, surfacing open decisions and the first buildable slices. Look up facts yourself with a sub-agent instead of asking. **If no fog appears** (small enough for one session), don't make a map: ask how the user wants to proceed, suggesting `run-single-phase-issue` or `run-multi-phase-issue`.
3. **Create the map issue**, then rename its title with its own number (`P0`).
4. **Create the tickets you can specify now** as child issues, with type, priority and (for `implement`) its runner. Then wire blocking edges in a **second pass**, with real issue numbers: a placeholder `#<n>` auto-links to an unrelated issue.
5. **Create the one `qa` ticket (round 1)**, blocked by every other ticket. Whenever any ticket is later added, add it as a blocker of the open `qa` ticket too, so `qa` is always last.
6. **Fire the `research` tickets** now, in parallel, each in a fresh-context sub-agent. They capture findings in the ticket's resolution comment; no code, no branches.
7. **Report the map; don't ask for the go yet.** Show the destination, the ticket list with priorities, and the fog. Charting only creates the map, so there is nothing to approve yet: decision tickets (`questioning`, `research`, `prototype`, `task`) run without a go, and the `implement` tickets they produce don't exist until the decisions are made. The go is asked at the **hand-off to implementation** (see "Hand-off gate"). Don't add the `wayfinder:go` label while charting.

If charting does create `implement` tickets that are already unblocked (the build is specifiable now), take the hand-off gate immediately after step 6.

## Run the loop

Invoked with a map (number or URL). If a map exists, skip charting. Then repeat until the map closes:

1. **Load the map** (low resolution; fetch ticket bodies only as needed). Before the first `implement` or `qa` ticket runs, take the hand-off gate below.
2. **Take the first frontier ticket** (priority, then number). Claim it. Run strictly **one at a time**; the exception is `research`, which fans out in parallel.
3. **Resolve it by type**:
   - `questioning`: run `plan-through-questioning` inline on that ticket's question, then record the decision. `prototype`/`task`: as in the table.
   - `research`: a fresh-context sub-agent, started with a self-contained prompt (the question, the map's Destination, where to look), that returns findings only.
   - `implement`: invoke the skill the body names, with the ticket's issue number and repo, **from this session**. Both skills orchestrate their own sub-agents, and sub-agents can't spawn sub-agents, so don't wrap them in one. They plan, implement, open the PR, and merge on green CI and resolved review. Then **adopt follow-ups** (below).
   - `qa`: see "QA loop".
4. **Record the resolution**: a resolution comment (prefixed, short, links not logs), close the ticket (implement tickets close via their pull request; verify), and append one line to the map's **Decisions so far**.
5. **Clear fog**: graduate whatever the answer made specifiable into new tickets (create, then wire; remove it from Not yet specified so it lives in one place). Rule out of scope what turned out to be beyond the destination. Update or close tickets the decision invalidated. Add every new ticket as a blocker of `qa`.
6. **Never** write code yourself, and don't act on a decision outside a ticket. Decision tickets decide; `implement` tickets build.

When only the `qa` ticket remains open, first make sure **Not yet specified** is empty: graduate it, rule it out of scope, or settle it with a `questioning` ticket. Then run `qa`.

Post each comment with the header `**[wayfinder] <Stage>** · model: <your model id>` and the footer `_Generated by Claude Code_`. Never put secrets, personal contact details, unpublished drafts or confidential employer information in a comment: they are public.

### Hand-off gate

The go belongs to the moment decisions turn into building. When the frontier's first ticket is an `implement` or `qa` ticket and the map lacks `wayfinder:go`:

1. Show the user the destination and every open `implement` ticket (title, priority, runner, scope in one line), including follow-ups already adopted, and what each decision so far changed. Say plainly that after the go, `implement` tickets merge to the default branch without asking once CI is green and review is resolved.
2. Ask with `AskUserQuestion` whether to start executing. On yes, add the `wayfinder:go` label and post a `**[wayfinder] Go**` comment (who approved, in this session, and the ticket list shown). **No `implement` or `qa` ticket runs without `wayfinder:go`.** On no, keep resolving decision tickets or stop; never run an `implement` ticket.
3. If a later resolution changes the Destination or adds implement tickets that change the shape of the work, remove the label and take the gate again. An approved ticket list is the go; tickets adopted later (follow-ups of approved tickets, QA failures) don't need a new go.

### Adopt follow-ups

`run-multi-phase-issue` and `run-single-phase-issue` file each deferred item as an ordinary repo issue when they merge. After an `implement` ticket closes, find the issues filed in this repo since you claimed it that cite its merged pull request (not already prefixed, not pull requests). The cross-repo `[learnings]` issues in other repos are not adopted. For each in-scope follow-up:

1. Retitle it `[wayfinder:implement:{map}:P{n}] ...` with priority one lower than its parent ticket's (P3 stays P3), add the `wayfinder:implement` label, and add it as a child of the map and a blocker of `qa`.
2. Put `Runner: run-single-phase-issue` in the body, and process it in the loop like any other `implement` ticket. If the single-phase fit check rejects it, change the body to `Runner: run-multi-phase-issue`, note it on the ticket, and run that instead.

A follow-up that sits beyond the destination stays an open plain issue and gets one line in **Out of scope**. Follow-ups of follow-ups are adopted the same way. Follow-ups get no per-ticket QA: the whole-map `qa` covers them.

## QA loop

The `qa` ticket runs **once after every other ticket is closed** (follow-ups included), on the **whole map**, in a fresh-context sub-agent that cannot ask questions. Its brief:

- Derive the checks from the map's **Destination** and from each closed `implement` ticket's plan (its requirements and live-QA part) and merged pull request. There is no separate QA spec.
- Build and run the real system (app, CLI, service) on the default branch, and exercise every check end to end, including interactions between tickets. Record, per check, the command, the expected result and the actual result.
- Don't fix anything. Report each failure with a severity.

On the result, post a `QA round N` comment. If **everything passes**, close the `qa` ticket, add the final line to Decisions so far, close the map with a summary (what was built, how it was verified, tickets by outcome), and tell the user. If **anything fails**:

1. File each failure as a new `implement` ticket (priority from its severity, with the failing check, steps to reproduce and the expected result). `qa` chooses the runner per failure: `run-single-phase-issue` for a narrow fix, `run-multi-phase-issue` for a large or risky one. Add each as a child of the map.
2. Create a fresh `qa` ticket for round N+1, blocked by every other open ticket, and close the old one. The loop continues; there is **no round cap**.
3. **Stall guard**: if the same check fails in three consecutive QA rounds, stop the loop, post what has been tried, and ask the user with `AskUserQuestion` how to proceed.

## Stops

Stop and ask the user when a sub-agent or skill reports a blocker it can't resolve, when a ticket needs data or access you don't have, when a requirement is ambiguous, when the same check fails three times in a row anywhere, or at the stall guard. Post a comment saying what failed and what you need, tell the user in the conversation, and wait. Resuming is just re-invoking with the map number: the resume check reads the tracker, so a long run can safely be cleared or compacted between tickets.

Never skip, loosen or delete a test to get a ticket green, and never merge on a red or cancelled required check.
