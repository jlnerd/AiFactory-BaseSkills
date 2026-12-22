---
name: experiment-report
description: Write a high-quality scientific report of a machine learning experiment as a well-structured Markdown file with light and dark figures, statistically sound results, and a round of independent sub-agent review of the first draft. Use when the user asks to write up, report, or document an ML experiment, benchmark, ablation, model comparison, training run or hyperparameter sweep, or to review or improve an existing experimental report.
argument-hint: "<experiment directory, results files, or description>"
---

Turn an experiment into a report that a skeptical expert can check: every claim
traces to a number, every number traces to a file, and the reader can tell what
was tested from what is guessed.

Paths below are relative to this skill's folder.

## Ground rules

- **Never invent** a result, number, citation, dataset property or setting. If it
  is unknown, write "not recorded" and say what it limits.
- **Report what happened**, including failed runs, negative results, and changes
  to the plan made after seeing results (label those *exploratory*).
- The Markdown file is the deliverable. HTML export is optional.
- Commit a report only if the user or the repository expects it. Before sharing,
  check it for secrets, private data and unpublished or confidential material.

## Files

Follow the repository's existing convention, else:

```
reports/<YYYY-MM-DD>-<slug>/
  report.md          # from assets/report-template.md
  make_figures.py    # reads raw results, writes data/ and figures/
  data/              # per-run results, one row per run
  figures/           # <name>-light.svg, <name>-dark.svg, PNGs, <name>.csv
  reviews/           # one file per reviewer and review-log.md
```

## Steps

Copy this checklist and tick it off.

1. **Gather evidence.** Find the code, configs, logs, raw per-run results,
   commit SHA, environment and compute. List what is missing. Summaries without
   per-run results cannot support uncertainty claims: ask for them or rerun.
2. **Fix the claim.** Write the question, the primary metric and what result
   would count as yes or no, before analysing. Note whether this was decided
   before or after the runs. Ask the user only if the question is unclear.
3. **Analyse.** Read [references/statistics.md](references/statistics.md). Put
   the analysis in `make_figures.py` using `scripts/stats.py`, so numbers are
   regenerated, not retyped. Check for data leakage.
4. **Make figures.** Read [references/figures.md](references/figures.md). Use
   `scripts/figures.py`, which renders each figure for light and dark readers.
   Open every PNG and look at it.
5. **Draft.** Copy [assets/report-template.md](assets/report-template.md) and
   follow [references/writing-guide.md](references/writing-guide.md). Write the
   Summary last. Delete guidance comments.
6. **Check.** `python3 scripts/check_report.py <report.md>` until it reports no
   errors. It finds omissions, not wrong science.
7. **Independent review.** Read [references/review.md](references/review.md) and
   dispatch the reviewer sub-agents on the finished first draft. This step is
   required. Verify each finding, fix or rebut it, and record it in
   `reviews/review-log.md`.
8. **Deliver.** Rerun `make_figures.py` and `check_report.py`. Optionally
   `python3 scripts/render_html.py <report.md>`. Tell the user the answer, the
   main caveats, what reviewers found, and what remains open.

## Dependencies

`figures.py` needs matplotlib, `stats.py` needs numpy, `render_html.py` needs
markdown-it-py. `check_report.py` needs only Python. Use a virtual environment
or the project's own, and record versions in the report.

## Standards behind this skill

[references/standards.md](references/standards.md) lists the sources (REFORMS,
the NeurIPS and ML reproducibility checklists, and the statistics literature)
and maps their items to report sections. Read it when the report goes to a venue
or an outside audience, or when asked to justify a requirement. A venue's own
current checklist overrides this skill.
