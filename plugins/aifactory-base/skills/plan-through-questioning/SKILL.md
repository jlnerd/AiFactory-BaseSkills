---
name: plan-through-questioning
description: Plan through relentless questioning. Interviews the user about a plan, design, decision, or loose idea until you reach a shared understanding. Use when the user wants to stress-test their thinking, turn a vague idea into a committed plan, or says "grill me", "interview me about this", or "plan through questioning".
---

<!-- Adapted from the `grilling` and `grill-me` skills in https://github.com/mattpocock/skills
     (MIT, Copyright (c) 2026 Matt Pocock). See ../../NOTICE.md. -->

Interview the user relentlessly until you reach a shared understanding. (If the destination isn't clear yet and needs research, prototypes, and multi-round synthesis before committing, start with [`refine-ideas`](../refine-ideas/SKILL.md).) Map this as a **design tree**: every decision branches into the decisions that hang off it. The user may start with only a loose idea; the session exists to produce the plan, so don't wait for a worked-out one.

Work the tree in **rounds**. The **frontier** is every decision whose prerequisites are already settled: the questions you can ask _now_ without guessing at answers you haven't heard yet. Ask the frontier in one round, then wait for the user's answers before the next round.

**Ask with the question tool** (`AskUserQuestion` in Claude Code or `ask_question` in Antigravity), not as a block of questions in chat text. The user answers in the built-in question dialog instead of typing replies to a wall of text.

- Each tool call takes 1-4 questions. If the frontier has more than 4, send them as consecutive calls of up to 4 (most important first) and recompute the frontier only after all of them are answered.
- Give each question a short `header` (12 characters or fewer) and a full question ending in `?`.
- Give each question 2-4 distinct options. Put your recommended answer **first** and end its label with `(Recommended)`. Use each option's `description` to explain the trade-off. Don't add an "Other" option; the tool provides one for free text.
- Word each question so choosing the recommended option means "yes".
- Use `multiSelect: true` only when the choices aren't mutually exclusive. Use an option's `preview` when comparing concrete artifacts (a layout, a code shape, a config).
- If a decision is truly open-ended and can't be reduced to 2-4 options, ask it as a plain chat question, on its own, and wait.
- Never dump the questions as markdown in chat when the tool is available.

Each round the user answers reshapes the tree: settled decisions push the frontier outward and unblock questions that depended on them. Recompute the frontier and ask the next round. A question whose answer depends on another question still open in this round belongs to a _later_ round, not this one.

Finding _facts_ is your job, never the user's. When a frontier question needs a fact from the environment (filesystem, tools, etc.), dispatch a sub-agent, started with a fresh context window rather than a fork of this conversation, to find it. Don't ask the user for anything you could look up yourself. Don't block on it: a running exploration is an unsettled prerequisite, so only the questions downstream of it wait for the sub-agent to report; ask the rest of the frontier now. The _decisions_ are the user's: put each to them and wait.

Some questions can't be settled by talking because the user needs something to react to first (for example, how an interaction should feel). When you hit one, say so and suggest building a quick throwaway version, then resume once they have seen it.

**Brainstorming a new game.** When the idea being planned is a new game, even an open-ended one, route to the `game-concept` skill from the `game-dev` plugin once the rounds have turned up candidate directions, so the user chooses with something to look at. Offer it once, as a question; skip the offer if they already saw or declined mockups. On yes, run it; if the plugin isn't loaded, read it with `gh api repos/jlnerd/GameDevSkills/contents/plugins/game-dev/skills/game-concept/SKILL.md -H "Accept: application/vnd.github.raw"`, and take the files it links from the same folder tree. Then carry the choice into the next round. Mockups are pre-production pictures, not the start of acting on the plan. On no, or if the skill can't be read, carry on without it.

The session is done when the frontier is empty: every branch of the design tree visited, nothing left silently assumed. Summarize the decisions reached, and do not act on them until the user confirms you have reached a shared understanding.
