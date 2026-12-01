---
name: plan-through-questioning
description: Plan through relentless questioning. Interviews the user about a plan, design, decision, or loose idea until you reach a shared understanding. Use when the user wants to stress-test their thinking, turn a vague idea into a committed plan, or says "grill me", "interview me about this", or "plan through questioning".
---

<!-- Adapted from the `grilling` and `grill-me` skills in https://github.com/mattpocock/skills
     (MIT, Copyright (c) 2026 Matt Pocock). See ../../NOTICE.md. -->

Interview the user relentlessly until you reach a shared understanding. Map this as a **design tree**: every decision branches into the decisions that hang off it. The user may start with only a loose idea; the session exists to produce the plan, so don't wait for a worked-out one.

Work the tree in **rounds**. The **frontier** is every decision whose prerequisites are already settled: the questions you can ask _now_ without guessing at answers you haven't heard yet. Ask the whole frontier in one round: number each question and give your recommended answer. Then wait for the user's answers before the next round.

Format a round like so:

```
❓ **Q1** - **<question title>**: <question body, might be multiple paragraphs, including multiple choices>

➡️ <your recommended answer>

---

❓ **Q2** - **<question title>**: <question body, might be multiple paragraphs, including multiple choices>

➡️ <your recommended answer>
```

Word each question so "yes" accepts your recommended answer.

Each round the user answers reshapes the tree: settled decisions push the frontier outward and unblock questions that depended on them. Recompute the frontier and ask the next round. A question whose answer depends on another question still open in this round belongs to a _later_ round, not this one.

Finding _facts_ is your job, never the user's. When a frontier question needs a fact from the environment (filesystem, tools, etc.), dispatch a sub-agent, started with a fresh context window rather than a fork of this conversation, to find it. Don't ask the user for anything you could look up yourself. Don't block on it: a running exploration is an unsettled prerequisite, so only the questions downstream of it wait for the sub-agent to report; ask the rest of the frontier now. The _decisions_ are the user's: put each to them and wait.

Some questions can't be settled by talking because the user needs something to react to first (for example, how an interaction should feel). When you hit one, say so and suggest building a quick throwaway version, then resume once they have seen it.

The session is done when the frontier is empty: every branch of the design tree visited, nothing left silently assumed. Summarize the decisions reached, and do not act on them until the user confirms you have reached a shared understanding.
