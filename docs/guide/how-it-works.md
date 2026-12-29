# How it works

The size of the work decides where you start.

| You have | Start with | You end up with |
| --- | --- | --- |
| A loose idea or a design to test | [`plan-through-questioning`](../skills/plan-through-questioning) | Settled decisions |
| A task that needs a thorough plan | [`big-plan`](../skills/big-plan) | A plan for the whole development cycle |
| A small, well-scoped issue | [`run-single-phase-issue`](../skills/run-single-phase-issue) | A merged pull request |
| A large or risky issue | [`run-multi-phase-issue`](../skills/run-multi-phase-issue) | A merged pull request, one sub-agent per phase |
| An effort too big for one session | [`wayfinder`](../skills/wayfinder) | A map of tickets, worked until verified, and a report |
| A research question | [`academic-paper`](../skills/academic-paper) | A reviewed paper |

## One issue

```
plan ─▶ implement ─▶ simplify ─▶ pull request
     ─▶ CI and review ─▶ merge ─▶ follow-ups
```

[`run-single-phase-issue`](../skills/run-single-phase-issue) does this with one main agent and an Opus sub-agent for the plan. [`run-multi-phase-issue`](../skills/run-multi-phase-issue) adds performance, test, security, documentation and live QA phases, each with a fresh sub-agent and a progress comment on the issue.

## A large effort

[`wayfinder`](../skills/wayfinder) keeps the whole effort on GitHub, so no single session has to remember it.

1. It charts a destination and a map issue with prioritized tickets.
2. Decision tickets are settled with you. UI looks are chosen from rendered mockups first.
3. After your go, implement tickets run through the two issue skills.
4. A QA pass checks the whole map, and loops until it passes.
5. You get an HTML report with a spoken readout, and an HTML presentation.

## Keeping what was learned

After a merged pull request or a corrected session, [`integrate-learnings`](../skills/integrate-learnings) offers to fold the lessons into the repository's instructions. It never edits without your yes.
