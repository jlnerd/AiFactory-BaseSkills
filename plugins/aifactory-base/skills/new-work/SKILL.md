---
name: new-work
description: Find the next work worth doing in a repository, or across a project's repositories (open issues, architecture, performance and UI improvements, and studies or papers the code could support), rank it, ask which to pursue, file an issue for each pick, and offer to start sessions on them. Remembers preferences in each repository. Use when the user says new-work, asks what to work on next or what is worth doing, or asks for new ideas or opportunities in their code. Not for working a known issue (use run-single-phase-issue or run-multi-phase-issue).
argument-hint: "[owner/repo ... | theme to focus on]"
---

# New work

A backlog alone does not say what is worth doing. This skill looks for work that
matters (issues worth finishing, improvements nobody has filed, and studies that
would turn a repository into a report or paper), ranks it, puts the choice to
the user, and starts what they pick.

It runs in five stages: **scan**, **judge**, **ask**, **act**, **remember**.
Nothing is filed and no session starts until the user has chosen.

## Rails

- **Read-only until the user chooses.** Stages 1 to 3 never file an issue, never
  push and never start a session. The only write before their answer is the
  report.
- **Every card carries evidence.** A `file:line`, a doc quote or an issue link,
  gathered in this run. Never propose work from memory of a repository.
- **Dedupe before asking**, against open issues *and* decision records
  (`docs/decisions/`, ADRs, gotchas in `CLAUDE.md` or `AGENTS.md`). A design the
  repository already rejected is a false positive, not an idea.
- **Say what is unverified.** Novelty is `unverified` unless a literature check
  ran in this session. State the compute each card needs.
- **Sensitive repositories** (marked so in their preferences, or plainly holding
  health, financial or other personal data) contribute counts and generic themes
  only: no issue text and no personal detail, in the report or anywhere else.
- **No paid compute.** Anything that needs a GPU or paid compute the user has not
  approved is a `needs you` item, never a card.

## Scope

Pick the repositories once, and say which in the report.

1. Repositories named in the request.
2. Otherwise, if you are working in one specific repository (the working
   directory is a clone of it, or it is the only one attached), that repository.
3. Otherwise, every repository in the project (the project's or session's
   configured repositories).

If none of these gives a repository, ask. Attach any the session lacks
(`add_repo` in Claude Code; `gh api` alone is enough for the issue scan), and
report one that stays unreadable as unscanned rather than skipping it silently.

## Preferences

Each repository keeps what the user wants from it in
`.claude/new-work/preferences.md`. Read the file in every repository in scope
before judging; start one from
[references/preferences.md](references/preferences.md). Preferences rank and
annotate; they never hide a card.

A preference belongs to the repository it is about. One that covers several
repositories is **copied into each of them**; there is no central file. If copies
of the same row differ, use the newest and bring the others up to date.

## 1. Scan

1. **Issue scan**, with the script beside this file (`SKILL` is this skill's
   folder):

   ```bash
   python3 "$SKILL/scripts/new_work.py" scan --repo owner/name [--repo ...] \
     [--sensitive owner/name] --out <scratch>/scan.json
   python3 "$SKILL/scripts/new_work.py" summary --scan <scratch>/scan.json
   ```

   It reads every open issue through `gh api` and flags: `needs_you:*` (billing,
   credentials, paid compute, another platform, the user's data, a decision, a
   manual step), `container` (map, QA, epic and decision tickets, which are not
   units of work), `blocked`, `assigned`, `in_progress:pr` and
   `in_progress:claim` (**finish the pull request; never restart the issue**),
   `partly_done` and `thin`. A runner's `Done`, `Partly done`, `Blocked`,
   `Update` or `Reopened` report is not a claim. Flags narrow what gets asked about; they never
   delete a candidate.
   `scan` exits non-zero when no repository could be read; `summary` lists
   every unread one under `not read`.
2. **Research each repository** following
   [references/repo-scan.md](references/repo-scan.md): in this context for one
   small repository, otherwise one sub-agent per repository, in parallel. A
   docs-only pass finds no architecture, performance or UI work, so it has to
   read code.
3. **Synthesize** every report in one context. Work that spans repositories is
   only visible here.

Skip the research for a repository whose HEAD matches `last_scanned` in its
preferences and whose open issues have not changed; say so in the report.

## 2. Judge

Score each candidate 1 to 5 and rank by the weighted sum:

| Dimension | Weight |
| --- | --- |
| Value to the repository's users or goals | ×3 |
| Strength of the evidence | ×3 |
| Confidence it is not already done or rejected | ×2 |
| Reuse across repositories | ×1 |
| Effort | −2 |
| Blocked on the user | −3 |

A goal or weighting stated in a repository's preferences replaces this default
for that repository (for example, "credibility first: validating a claim
outranks backlog").

**Cluster so one decision covers a family.** The scan clusters by wayfinder map,
follow-up source and CI re-runs; theme the rest by hand (verification debt, UI
polish, platform ports). A cluster is one card.

**Always suggest studies.** Alongside fixes and features, offer one to three
larger studies, experiment reports or papers the code could support. Each states
its question or hypothesis, what would become validated, and what data the user
must supply. If a repository honestly supports none, say so instead of inventing
one.

Aim for about 12 cards in all. Each states:

| Field | Content |
| --- | --- |
| What and why | One or two lines, in the user's terms |
| Evidence | `file:line`, doc quote or issue links, from this run |
| Scope | The issues or clusters it covers |
| Effort | Sessions, roughly |
| Compute | Feasible here, or needs hardware or approval |
| Runner | The skill that would do it |
| Risk | The main reason it could disappoint |
| History | What the preferences say about this theme, with the date |

## 3. Ask

Publish the report first, so the cards have a link behind them, then **interview
the user one card at a time**, in rank order. Each question is about exactly one
card and asks whether to pick it: ask, wait for the answer, then ask the next.
Never bundle cards into one question, offer ready-made sets, or use multi-select.

Use the question tool (`AskUserQuestion` in Claude Code, `ask_question` in
Antigravity, a decision card, or whatever the session offers). Say which card it
is ("Card 3 of 12"), what it is, the main trade-off and your recommendation, with
the report linked. The options are:

- **Pick it** (verdict `chose`)
- **Not now** (verdict `deferred`)
- **Decline** (verdict `declined`)

Ask about every card unless the user says to stop; cards not asked about get no
verdict. If they answer several at once, record those and carry on with the next
unanswered one. Without a question tool, still ask one card per message. A
declined theme is ranked down and annotated, never hidden.

File nothing and start nothing until the interview is over.

**Unattended runs** stop here: publish the report, notify the user, and wait.
File nothing and start nothing without an answer.

## 4. Act

For each card picked:

1. **File one issue** in the repository it belongs to. A cluster gets one
   umbrella issue listing its members. The body holds what, why, evidence, scope
   and acceptance criteria, so a session that sees only that repository can work
   it without asking. Label it `new-work` (create the label if missing) and mark
   it as agent-written.
2. **Pick the runner**: `run-single-phase-issue` for a small, well-scoped issue or
   cluster; `run-multi-phase-issue` for large or risky work; `wayfinder` for a
   study, which maps it and asks for its own go before any experiment or paper
   runs. Never start `academic-paper` or `experiment-report` directly from here.
3. **Ask before starting sessions.** Say how many would start, and that the
   `run-*` runners merge to the default branch without asking once CI is green
   and review is resolved. Offer to start all, start some, or leave the issues
   filed. Skip this question only if the repository's preferences say to start
   sessions without asking, and still state the count.
4. **Start them**, one per issue, with the prompt in
   [references/launch-prompt.md](references/launch-prompt.md). If the session has
   no way to start another, say so and list the runner to use for each issue.

Report the cards chosen and declined, the issues filed, the sessions started with
links, and anything pending.

## 5. Report and remember

**Report.** One self-contained private HTML page titled "New work: <project or
repository>" (reuse the same artifact every run; without an artifact tool, save
it outside the repository). Phone-friendly, light and dark: run date, scope,
per-repository counts, ranked cards with evidence, cluster contents, the
`needs you` and in-progress lists, unscanned repositories, and after stage 4 what
was chosen and started. Every number comes from this run.

**Preferences.** After the user answers, record in each repository concerned: one
row per decision (date, theme, verdict, their reason if given), any standing
preference they state, and `last_scanned`. Before writing to a **public**
repository (`gh api repos/{o}/{r} --jq .private`), warn that the file will be
public and ask; leave out anything personal they do not want published. Commit on
a branch and open a pull request, following the repository's own rules.

**First run.** If no repository in scope has a preferences file, offer once, after
the cards are answered, to run this scan weekly as a scheduled task that reports
and waits. Record the answer so it is not offered again.

## Stops

Stop and ask when a repository the task depends on cannot be read, when a card
would need paid compute or access the user has not granted, or when the same check
fails three times. Never answer a question on the user's behalf, and never work a
picked issue in this session: this skill scans, asks and delegates.
