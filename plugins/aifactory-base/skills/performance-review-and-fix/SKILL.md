---
name: performance-review-and-fix
description: Profile code to find bottlenecks and inefficiencies, then fix them in a measured, test-guarded loop to cut CPU/wall time, memory, I/O, and build, startup, or bundle cost. Use when the user says something is slow, uses too much memory, or asks to profile, benchmark, optimize, speed up, reduce memory or bundle size, or find bottlenecks, even if they never say "performance".
---

Find where a program really spends time and memory, fix the biggest costs one at a time, and prove each gain with numbers. Never optimize on a hunch: **measure first, change one thing, measure again**.

This skill runs autonomously once started. It stops on its own (see [Stop rules](#stop-rules)) and reports at the end.

## Rails

- **Tests must pass.** Run the project's test suite before and after every fix. A fix that breaks a test is reverted, never "fixed" by loosening or deleting the test.
- **Behavior stays the same.** Outputs, results, and public interfaces must not change. For numerical code, compare outputs within the project's existing tolerance and say so if you need a looser one.
- **Commit per fix, locally.** One small commit per accepted fix, on the current working branch. Never push, open a PR, or touch the default branch unless the user asks. Keep reports and benchmark output out of commits.
- **No safety net, no edits.** If the code you would change lacks tests that exercise it, write characterization tests first: pin the current outputs on representative inputs, confirm they pass on the untouched code, then optimize against them. Commit them separately, before any fix.
- **Readability counts.** Reject a fix whose gain is small and whose cost in complexity is large. Say so in the report.

## Process

### 1. Scope

Work out what to optimize without asking when you can. Read the README, build files, CI config, and any user-given goal (a target such as "p95 under 200 ms" or "peak RSS under 500 MB" becomes a stop rule). Pick the **workload**: the command, request mix, or input that represents the slowness the user cares about. If it can't be inferred, ask one short question, then proceed.

Decide which dimensions matter, from the symptom and the project: CPU/wall time, memory, I/O and network, and build, startup, or bundle size. Cover all that apply; skip the rest.

### 2. Baseline

Build in the mode that matters (release or optimized, with symbols or source maps) and run the test suite. Record the baseline for the workload: wall time, peak memory, and whatever else applies. Measure rigor should fit the workload: a millisecond microbenchmark needs many runs, warmup discarded, and median plus spread; a ten-minute end-to-end job may only afford a few runs. Learn the run-to-run noise first, and accept a gain only when it is clearly larger than that noise. Pin the environment (same machine, same inputs, quiet system) and note anything you can't control.

### 3. Profile

Use a real profiler for each dimension, not code reading alone. Pick tools from [references/profiling-tools.md](references/profiling-tools.md) by detecting the stack; install a missing profiler only if the environment allows it, otherwise fall back to timers, counters, and manual instrumentation. Prefer sampling profilers (low distortion) for CPU, heap or allocation profilers for memory, and traces or counters for I/O.

Rank findings by share of the total cost, using evidence, not intuition. Typical suspects once the profile points there: wrong algorithm or data structure, repeated work that could be hoisted or cached, allocation churn and copies, N+1 or chatty I/O, unbatched or synchronous calls, serialization overhead, needless startup work, and oversized dependencies.

### 4. Fix loop

Repeat, taking the top-ranked finding each round:

1. State the hypothesis: what is slow, why, and the expected gain.
2. Make the smallest change that tests it.
3. Run the tests. If they fail, revert and record the finding as rejected.
4. Re-measure the same workload the same way. Re-profile if the shape of the profile may have changed.
5. If the gain beats the noise and the change is worth its complexity, commit it with the before/after numbers in the message. Otherwise revert and record why.

Fix one thing per round so each gain is attributable and each commit reverts cleanly. A fix that trades one resource for another (memory for speed, say) is allowed only if the trade is stated and clearly favorable for the user's goal.

### Stop rules

Stop when any of these holds, and say which:

- A user-given target is met.
- Diminishing returns: the last one or two fixes each gained less than about 3%, or no remaining hotspot exceeds about 5% of runtime or memory.
- The remaining ideas cost too much complexity for their gain.
- A round cap of about 8 fixes, to keep the run bounded. Say if you hit it.

### 5. Report

Write a Markdown report with:

- **Summary**: workload, environment, and the headline before/after.
- **Results table**: each metric, baseline vs. final, with spread.
- **Fixes applied**: per fix, the finding, the change, the measured gain, and the commit.
- **Tried and rejected**: ideas that failed tests, didn't beat noise, or cost too much complexity.
- **Remaining opportunities**: ranked, with estimated size and what it would take.
- **Caveats**: noise, untested paths, assumptions.

Save it to the session scratchpad or a temp directory. If the task is tied to a GitHub issue, also post it there as a comment, ending with a footer such as `_Generated by Claude Code_` or `_Generated by Antigravity_`. Never commit the report unless the user explicitly asks or there is a strong reason, and then say why. Leave out secrets, private data, and anything confidential, since issue comments are public.

### 6. Follow-ups

File each remaining opportunity and each open question as its own short, actionable GitHub issue in the repository it belongs to, marked as agent-written. Include the evidence (the profile share and a rough size estimate) so someone can pick it up cold. Tell the user which issues you filed. If you can't reach the repository, say so and list the items in the report instead.

## Final message

End with a few lines: the headline numbers, how many fixes were committed, why the loop stopped, where the report is, and which issues were filed.
