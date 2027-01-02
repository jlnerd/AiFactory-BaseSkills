---
name: wayfinder
description: Take an effort too big for one agent session from a loose idea to a verified result, as a shared map of prioritized tickets on GitHub. Charts a destination, resolves decision tickets (questioning, research, prototype, task), then runs implement tickets through run-multi-phase-issue, processes their follow-ups through run-single-phase-issue, loops whole-map QA until it passes, and always finishes with an HTML report (an experiment report when warranted) with a spoken readout, plus a narrated HTML presentation. Every ticket is delegated: sub-agents for decisions and QA (questions relayed to the user), a separate top-level session per implement ticket. Use only when the user asks for wayfinder, a map, or "wayfinding" an effort. Merges to the default branch without asking after the user's one go.
argument-hint: "[loose idea | map issue number or URL] [owner/repo]"
disable-model-invocation: true
---

<!-- Adapted from the `wayfinder` skill in https://github.com/mattpocock/skills
     (MIT, Copyright (c) 2026 Matt Pocock). See ../../NOTICE.md. -->

A loose idea has arrived, too big for one session, and wrapped in fog: the way to the **destination** isn't visible yet. (If the destination itself isn't clear yet, start with [`refine-ideas`](../refine-ideas/SKILL.md).) This skill charts the way as a **map** (one GitHub issue) with **tickets** as its child issues, then works the tickets in priority order until the destination is reached, verified, and reported: the last thing every map produces is an HTML report with a spoken readout and an HTML presentation (see "Report and present").

Unlike upstream, this map **executes**: after charting and one explicit human **go**, it implements, follows up, and runs QA until the whole map passes. Because that merges to the default branch without asking, never start it on an effort you would not want shipped unattended.

You are the **orchestrator**, and you never work a ticket yourself: **every ticket is delegated** to a fresh context (see "Delegation"). You claim, dispatch, relay questions, record results and keep the map. The issue tracker is the durable state: a fresh session given the map number resumes where the last one stopped. Commands (GitHub REST only; `gh pr` and `gh issue` may be refused) are in [references/github-operations.md](references/github-operations.md).

## Ticket titles and types

Every issue on the map, the map included, is titled:

```
[wayfinder:{type}:{map number}:P{priority}] {title}
```

For example `[wayfinder:questioning:42:P1] Decide the auth model`. The map's own title uses its own number and `P0`: `[wayfinder:map:42:P0] Billing rewrite`. The number is only known after the map is created, so charting creates it then renames it. Parse with `^\[wayfinder:(map|questioning|research|prototype|task|implement|qa|report):(\d+):P([0-3])\] `. Each issue also carries the label `wayfinder:{type}` (and the map `wayfinder:go` once approved) so queries don't depend on title parsing; if label and title disagree, the title wins and you fix the label.

**Priority**: P0 blocks the destination or the critical path, P1 required, P2 should have, P3 nice to have. Work the frontier by priority, then lowest issue number.

| Type | Mode | What it is | Resolved by |
| --- | --- | --- | --- |
| `map` | n/a | The index issue: Destination, Notes, Decisions so far, Not yet specified, Out of scope. | Closed when `report` is delivered. |
| `questioning` | HITL | A decision settled by conversation. The default decision ticket. | A relayed sub-agent running `plan-through-questioning`; you put its rounds to the user (`AskUserQuestion` in Claude Code or `ask_question` in Antigravity). |
| `prototype` | HITL | "How should it look or behave", which talk can't settle. A cheap rough artifact to react to. For anything a person will see, it is a set of **rendered mockups** (see "UI design: mockups first"). | A relayed sub-agent builds it and links it from the ticket; the user settles it through relayed `AskUserQuestion` / `ask_question` rounds. The choice among variants is the user's, never an agent's. |
| `research` | AFK | A fact outside the working directory that a decision waits on. | A sub-agent that reads docs, APIs and local resources and returns findings. No code. |
| `task` | Either | Manual work that must happen before a decision can be made (provisioning access, moving data so its shape can be seen). Earns its place by unblocking a decision, never by delivering the destination. | A sub-agent where an agent can do it; otherwise a precise checklist relayed to the user. |
| `implement` | AFK | A slice of the build. Its body names its runner: `Runner: run-multi-phase-issue` (planned work) or `Runner: run-single-phase-issue` (follow-ups, small QA fixes). | A **separate top-level session** that runs the named skill through to a merged pull request. |
| `qa` | AFK | Whole-map verification, run once after everything else is closed. | A sub-agent that drives the real system. See "QA loop". |
| `report` | AFK | The final step: the HTML report with its readout, and the HTML presentation. One per map, blocked by `qa`. | A sub-agent; you dispatch any reviewers and deliver the files. See "Report and present". |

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

## UI design: mockups first

Words are a poor way to choose how an interface should look, so **no UI is built from a described layout**. Whenever the destination or a ticket involves a screen, window, page, dashboard or any other visual interface, how it looks is settled with a `prototype` ticket that produces **mockups for the user to choose from**, never with a `questioning` ticket alone.

- **Ticket**: at charting, create a `prototype` ticket (P0 or P1) titled for the UI, e.g. `[wayfinder:prototype:42:P1] Choose the dashboard design`. Every `implement` ticket that builds that UI is blocked by it. If fog about a UI only clears later, graduate it into such a ticket then. A `questioning` ticket may still settle what the UI must do (content, flows, constraints) and should come first when those are unknown.
- **Variants**: the sub-agent produces **at least three** mockups that differ in structure (layout, density, navigation), not just in colour, plus any variant the user's own words or an existing design call for. Each states, in one line, the idea behind it and its main trade-off.
- **Render them**: a mockup is a rendered, viewable thing, not a description: a self-contained HTML page (inline CSS, no network), each variant on its own page or tab, using realistic content rather than lorem ipsum, at desktop width and at phone width where the product is used on a phone. Publish them where the user can open them, as a private Artifact when that tool is available, otherwise as files with screenshots (headless Playwright works in most environments) sent to the user, and link them from the ticket. Look at every mockup yourself before showing it: broken or empty renders don't count. Mockups use no real data and no secrets. Give them the same typography, colour and spacing care the finished UI will need, so the choice is about the design and not about polish.
- **Choose**: put the choice to the user (`AskUserQuestion` in Claude Code or `ask_question` in Antigravity), one option per variant (recommended first, with the trade-off in its description, and a `preview` where the client shows one), with the links beside it. Follow with a round on what to mix, change or drop in the winner. The choice is the user's alone: never pick for them, and never skip the step because a variant looks obviously best.
- **Record**: the resolution comment names the chosen variant, the requested changes, and links the final mockup; the map's Decisions so far gets one line. The `implement` tickets it unblocks cite that mockup as the target, and the `qa` checks compare the built UI against it (screenshot beside mockup).
- **Revise**: if the user rejects every variant, run another round with their feedback instead of building something close. A later change to the look of a built UI is a new `prototype` ticket, not an edit to an `implement` ticket.

## Delegation

Each ticket runs in a fresh context that sees none of this conversation, so every prompt is self-contained. It gives the ticket (title, body, relevant comments and links), the map's Destination and Notes, the repo and its rules, the comment header to use, and the rails: no secrets or confidential material in comments, never skip, loosen or delete a test, and reply with a short summary only. Sub-agents can't spawn sub-agents, and they can't ask the user questions. That decides the three patterns:

- **Plain sub-agent** (`research`, AFK `task`, `qa`, `report`): dispatch it with the `Agent` tool in Claude Code or `invoke_subagent` (`Model: "inherit"`, `TypeName: "research"` for read-only or `"self"` for execution) in Antigravity, read its summary, and record the result.
- **Relayed sub-agent** (`questioning`, `prototype`, HITL `task`): the sub-agent owns the ticket. For a UI `prototype` it renders the mockups itself and returns the links with the round of questions. It holds the design tree, finds facts itself, and ends each turn by returning the next round of questions in `AskUserQuestion` / `ask_question` shape (1-4 questions, 2-4 options each, the recommended option first). You put that round to the user (`AskUserQuestion` in Claude Code or `ask_question` in Antigravity), unchanged, and send the answers back (`SendMessage` in Claude Code or `send_message` in Antigravity) to the same agent id, so its context carries over. Repeat until it returns a final decision summary. Then confirm the summary with the user and record it. Never answer a round yourself. If the agent can no longer be resumed, start a new one with the ticket's comments so far and carry on.
- **Top-level session** (`implement`): `run-multi-phase-issue` and `run-single-phase-issue` dispatch their own sub-agents, so a sub-agent can't run them. Start a new session with `mcp__claude-code-remote__create_session`: the repo as `source_url`, `outcome_branch` set to `wayfinder-{map}-{n}`, a title that names the ticket, and no `permission_mode`, so it inherits this session's. Its prompt says: run the `aifactory-base` plugin's `<runner>` skill on issue `{o}/{r}#{n}`, as part of wayfinder map #{map}, and it must also say:
  - **Never ask the user.** The session follows the repo's autonomy rule (`.claude/rules/autonomy.md`, indexed in `AGENTS.md`): decide, record the choice in a ticket comment, and ask only when truly blocked. It never uses `AskUserQuestion` / `ask_question`; a blocker is posted on the ticket as a `**Blocked**` comment with what it tried and a recommended answer, and the session keeps working on whatever doesn't depend on it.
  - **Skills by `gh api`.** A session can read only its own repo, and attaching another repo may be denied. If the plugin isn't loaded, read the skill with `gh api repos/jlnerd/AiFactory-BaseSkills/contents/plugins/aifactory-base/skills/<runner>/SKILL.md` (base64-decode `content`) and follow it.
  - **Denied merge**: if the merge call is denied, post a `**Blocked** · merge` comment on the ticket and stop; never work around the denial.
  - **Inlined context.** Everything the session needs from outside its own repo goes in the prompt (and the ticket body): the repo or layout to mirror, and the decisions from closed tickets, quoted rather than linked.

  Don't wait in a tight loop: check `get_session` (`status_bucket`) and the ticket's issue thread every few minutes, or schedule the check with `send_later`. The ticket is done when its pull request has merged and the runner's `Done` comment is posted. If the session's `status_bucket` is `blocked` or `failed`, post `**[wayfinder] Blocked**` on the ticket. Tell the user which session needs them, with its link, and wait. Where `create_session` isn't available (including Antigravity), start the same prompt as a headless `claude -p` process in the background, if this machine has the CLI. Otherwise stop and tell the user that implement tickets can't be delegated here.

Charting itself (naming the destination and the first breadth-first round) is setup rather than a ticket, so it stays in this session.

## Chart the map

Invoked with a loose idea. All questions to the user go through the question tool (`AskUserQuestion` in Claude Code or `ask_question` in Antigravity; see `plan-through-questioning` for the rules: rounds, 2-4 options, recommended first).

1. **Name the destination** by running `plan-through-questioning` on the idea. The destination fixes scope, so settle it first, and include what "verified" means for it.
   - **A new game (optional).** When the idea is a new game, offer concept mockups once the rounds have turned up candidate directions: ask (`AskUserQuestion` in Claude Code or `ask_question` in Antigravity) whether to see them before settling the destination. On yes, run the `game-concept` skill from the `game-dev` plugin, in this session like the rest of charting; if the plugin isn't loaded, read it with `gh api repos/jlnerd/GameDevSkills/contents/plugins/game-dev/skills/game-concept/SKILL.md -H "Accept: application/vnd.github.raw"`, and take the files it links from the same folder tree. Push its files to a branch, not the default branch (nothing merges before the go), and link the mockups and the choice in the map's Notes. On no, or if the skill can't be read, carry on without it.
2. **Map the frontier**: a second, breadth-first round across the whole space, surfacing open decisions and the first buildable slices. Look up facts yourself with a sub-agent instead of asking. **If no fog appears** (small enough for one session), don't make a map: ask how the user wants to proceed, suggesting `run-single-phase-issue` or `run-multi-phase-issue`.
3. **Create the map issue**, then rename its title with its own number (`P0`).
4. **Create the tickets you can specify now** as child issues, with type, priority and (for `implement`) its runner. Write each `implement` ticket's body so a session that sees only its own repo can do it without asking: the **layout to mirror** (the file tree or repo to follow, with the paths), the relevant decisions from closed tickets quoted in full, acceptance criteria, and any chosen mockup. Questions belong in a `questioning` ticket, never in an implement session: if a decision is missing, make that ticket first and block the `implement` ticket on it. If the destination has a UI, include its `prototype` ticket (see "UI design: mockups first") and block the UI's `implement` tickets on it. Then wire blocking edges in a **second pass**, with real issue numbers: a placeholder `#<n>` auto-links to an unrelated issue.
5. **Create the one `qa` ticket (round 1)**, blocked by every other ticket. Whenever any ticket is later added, add it as a blocker of the open `qa` ticket too, so nothing but `report` comes after `qa`.
   Then **create the one `report` ticket**, `Report and present the result` (P1), blocked by `qa`. If the repository has no `.claude/presentation/template.json`, also create a `prototype` ticket, `Choose the presentation design`, now, while the user is here: a relayed sub-agent runs `html-presentation`'s first-run interview, and its resolution comment quotes the chosen `template.json` in full (the `report` ticket writes the file, so nothing is committed before the go). It blocks `report`.
6. **Fire the `research` tickets** now, in parallel, each in a fresh-context sub-agent. They capture findings in the ticket's resolution comment; no code, no branches.
7. **Ask for the go.** Show the destination, the ticket list with priorities, and the fog, and ask (`AskUserQuestion` in Claude Code or `ask_question` in Antigravity) whether to start executing. On yes, add the `wayfinder:go` label to the map and post a `**[wayfinder] Go**` comment (who approved, in this session, and the ticket list). **No `implement`, `qa` or `report` ticket runs without `wayfinder:go`.** If a later resolution changes the Destination, remove the label and ask again. Without a go, only decision tickets run.

## Run the loop

Invoked with a map (number or URL). If a map exists, skip charting. Then repeat until the map closes:

1. **Load the map** (low resolution; fetch ticket bodies only as needed) and confirm `wayfinder:go` before any `implement`, `qa` or `report`.
2. **Take the first frontier ticket** (priority, then number). Claim it. Run strictly **one at a time**; the exception is `research`, which fans out in parallel.
3. **Delegate it by type** (see "Delegation"):
   - `questioning`, `prototype`, HITL `task`: a relayed sub-agent; you relay its rounds to the user.
   - `research`, AFK `task`: a plain sub-agent.
   - `implement`: a top-level session running the runner the body names; wait for its merged pull request, then **adopt follow-ups** (below).
   - `qa`: a plain sub-agent; see "QA loop".
   - `report`: see "Report and present".
4. **Record the resolution**: a resolution comment (prefixed, short, links not logs), close the ticket (implement tickets close via their pull request; verify), and append one line to the map's **Decisions so far**.
5. **Clear fog**: graduate whatever the answer made specifiable into new tickets (create, then wire; remove it from Not yet specified so it lives in one place). Rule out of scope what turned out to be beyond the destination. Update or close tickets the decision invalidated. Add every new ticket (except `report`) as a blocker of `qa`.
6. **Never** work a ticket yourself (no code, no research, no answering questions), and don't act on a decision outside a ticket. Decision tickets decide; `implement` tickets build.

When only the `qa` and `report` tickets remain open, first make sure **Not yet specified** is empty: graduate it, rule it out of scope, or settle it with a `questioning` ticket. Then run `qa`.

Post each comment with the header `**[wayfinder] <Stage>** · model: <your model id>`. Never put secrets, personal contact details, unpublished drafts or confidential employer information in a comment: they are public.

### Adopt follow-ups

`run-multi-phase-issue` and `run-single-phase-issue` file each deferred item as an ordinary repo issue when they merge. After an `implement` ticket closes, find the issues filed in this repo since you claimed it that cite its merged pull request (not already prefixed, not pull requests). The cross-repo `[learnings]` issues in other repos are not adopted. For each in-scope follow-up:

1. Retitle it `[wayfinder:implement:{map}:P{n}] ...` with priority one lower than its parent ticket's (P3 stays P3), add the `wayfinder:implement` label, and add it as a child of the map and a blocker of `qa`.
2. Put `Runner: run-single-phase-issue` in the body, and process it in the loop like any other `implement` ticket. If its session reports that the single-phase fit check rejected it (a `Blocked` comment recommending `run-multi-phase-issue`), change the body to `Runner: run-multi-phase-issue`, note it on the ticket, and start a new session with that runner.

A follow-up that sits beyond the destination stays an open plain issue and gets one line in **Out of scope**. Follow-ups of follow-ups are adopted the same way. Follow-ups get no per-ticket QA: the whole-map `qa` covers them.

## QA loop

The `qa` ticket runs **once after every other ticket is closed** (follow-ups included), on the **whole map**, in a fresh-context sub-agent that cannot ask questions. Its brief:

- Derive the checks from the map's **Destination** and from each closed `implement` ticket's plan (its requirements and live-QA part) and merged pull request. There is no separate QA spec.
- Build and run the real system (app, CLI, service) on the default branch, and exercise every check end to end, including interactions between tickets. Record, per check, the command, the expected result and the actual result.
- Don't fix anything. Report each failure with a severity.

On the result, post a `QA round N` comment. If **everything passes**, close the `qa` ticket, add its line to Decisions so far, and go on to "Report and present". The map stays open. If **anything fails**:

1. File each failure as a new `implement` ticket (priority from its severity, with the failing check, steps to reproduce and the expected result). `qa` chooses the runner per failure: `run-single-phase-issue` for a narrow fix, `run-multi-phase-issue` for a large or risky one. Add each as a child of the map.
2. Create a fresh `qa` ticket for round N+1, blocked by every other open ticket except `report`, block `report` on it, and close the old one. The loop continues; there is **no round cap**.
3. **Stall guard**: if the same check fails in three consecutive QA rounds, stop the loop, post what has been tried, and ask the user (`AskUserQuestion` in Claude Code or `ask_question` in Antigravity) how to proceed.

## Report and present

The last step of **every** map, run after `qa` passes. It also runs when the user ends the effort early (at the stall guard or any stop): then the report and deck say what was not finished and what failed. A map without a `report` ticket (charted by an older version) gets one now.

1. Claim the `report` ticket and dispatch a plain sub-agent with [references/report.md](references/report.md) quoted or linked by path, the map and every closed ticket, the merged pull requests and the QA comments. It makes, in this order:
   - **The report**, always HTML. Use [`experiment-report`](../experiment-report/SKILL.md) when the effort ran experiments, benchmarks, ablations or model comparisons, or its conclusion rests on measured results; otherwise the plain report in `references/report.md`.
   - **The readout**, always: the final report's own words read aloud with [`text-to-speech`](../text-to-speech/SKILL.md), playable at the top of it. Make a podcast only when the user asks for one.
   - **The presentation**, always, made with [`html-presentation`](../html-presentation/SKILL.md) from the same sources.
2. **Review.** Sub-agents can't spawn sub-agents, so you dispatch the reviewers: `experiment-report`'s four for an experiment report, one fact-checker for a plain report. Send the findings to the same sub-agent with `SendMessage`; the readout is recorded after the fixes.
3. **Deliver** the report and the deck as `references/report.md` says: private by default, never published to a public site without the user's explicit yes. One standing exception: a paper on the Pages site always has its deck published with it and linked at its top ([the rule](../academic-paper/references/presentation.md)).
4. Post a resolution comment (links, report type and why, what could not be verified), close the ticket, add the final line to Decisions so far, close the map with a summary (what was built, how it was verified, tickets by outcome), and tell the user.

The ticket is not done, and the map not closed, until the report, its readout and the deck all exist and have been delivered. If one can't be made, deliver the others, post `**[wayfinder] Blocked**` saying which and why, and ask the user.

## Stops

Stop and ask the user when a sub-agent or skill reports a blocker it can't resolve, when a ticket needs data or access you don't have, when a requirement is ambiguous, when the same check fails three times in a row anywhere, or at the stall guard. Post a comment saying what failed and what you need, tell the user in the conversation, and wait. Resuming is just re-invoking with the map number: the state lives on the tracker, so a long run can safely be cleared or compacted between tickets. On resume, a claimed `implement` ticket whose session is still running is waited on, not restarted: find its session with `list_sessions` by its title.

Never skip, loosen or delete a test to get a ticket green, and never merge on a red or cancelled required check.
