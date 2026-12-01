# Plan template for big-plan

Write the plan in Markdown with these parts, in this order. Every part must appear. If a part does not apply to the task, keep its heading and write `N/A: <one-line reason>`.

Open with a title, a one-paragraph summary, and the list of sources the plan was built from.

## 1. Requirements and scope
Goals, non-goals, users or consumers, constraints, and success criteria. Number each requirement (R1, R2, ...) so later parts can refer to them.

## 2. Architecture and design
Components and how they interact, data and interface changes, alternatives considered with the reason for the choice, and the files or modules affected (real paths from the repository).

## 3. Implementation
Phases in dependency order, with tasks inside each phase. Every task states: goal, files or modules touched, acceptance criteria, dependencies (task ids), and whether it can run in parallel with others. Tasks should be small enough for a single agent to pick up.

## 4. Simplify pass
A step that runs after implementation: invoke the `simplify` skill on the changed code to remove duplication, dead code, and needless complexity. List what it should look at and the exit condition (tests still green, no behavior change).

## 5. Performance review and fix
A step that runs after the simplify pass: identify likely performance bottlenecks in the changed code (hot paths, algorithmic complexity, I/O, memory, startup cost), say how to measure each (benchmark, profiler, timing command, with a baseline), fix the ones that matter, and re-measure. State the target and the stopping point so this doesn't become open-ended tuning.

## 6. Test strategy
What gets tested and how: unit, integration, fixtures, edge cases, regression targets, coverage expectations, and which requirements each test covers.

## 7. Security
Threat surface, input handling, secrets, permissions, dependency risk, and any compliance concerns, with the concrete checks to run.

## 8. Documentation
What docs, READMEs, changelogs, or in-code comments must change, and who or what consumes them.

## 9. QA and verification
Run the real system live, not only the test suite: launch the actual app, CLI, or service and exercise the changed behavior end to end. Map every requirement (R1, R2, ...) to a concrete live check (command, scenario, or manual step) with its expected result, and give a definition of done.

**Loop rule:** if any live check fails, return to Part 3 (Implementation), fix the cause, then re-run Parts 4 to 9 as far as the change warrants, and repeat until every check passes. State this loop explicitly in the plan, and name a point at which the agent must stop and ask the user instead of looping forever (for example, the same check failing three times in a row).

## 10. Risks, assumptions, and open questions
Known risks with mitigations, assumptions the plan relies on, and questions only the user can answer.
