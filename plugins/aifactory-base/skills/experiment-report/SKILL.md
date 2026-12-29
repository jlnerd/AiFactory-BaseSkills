---
name: experiment-report
description: Write a high-quality scientific report of a machine learning experiment as a well-structured Markdown file with light and dark figures, statistically sound results, a round of independent sub-agent review of the first draft, and by default a spoken readout of the report playable from the top. Use when the user asks to write up, report, or document an ML experiment, benchmark, ablation, model comparison, training run or hyperparameter sweep, or to review or improve an existing experimental report.
argument-hint: "<experiment directory, results files, or description>"
---

Turn an experiment into a report that a skeptical expert can check: every claim
traces to a number, every number traces to a file, and the reader can tell what
was tested from what is guessed. Figures come in dark and light. The HTML export
takes the colours and light/dark setting of the repository's VitePress docs site;
without one it is black or white, following the system.

Paths below are relative to this skill's folder.

## Ground rules

- **Never invent** a result, number, citation, dataset property or setting. If it
  is unknown, write "not recorded" and say what it limits.
- **Report what happened**, including failed runs, negative results, and changes
  to the plan made after seeing results (label those *exploratory*).
- The Markdown file is the deliverable. HTML export is optional.
- **Never deliver a figure you have not seen rendered in both light and dark
  mode.** Recheck after every change to a figure or to figure markup.
- Commit a report only if the user or the repository expects it. Before sharing,
  check it for secrets, private data and unpublished or confidential material.

## Files

Follow the repository's existing convention, else:

```
reports/<YYYY-MM-DD>-<slug>/
  report.md          # from assets/report-template.md
  make_figures.py    # reads data/, writes derived CSVs and figures/
  figures.py         # copied from this skill's scripts/
  stats.py           # copied from this skill's scripts/
  data/              # copy of the raw per-run results (never edited) and derived CSVs
  figures/           # <name>-light.svg, <name>-dark.svg, PNGs, <name>.csv
  reviews/           # one file per reviewer and review-log.md
  readout/           # notes, report.mp3 and report.txt (transcript)
```

## Steps

Copy this checklist and tick it off.

1. **Fix the claim.** Before opening any results, write the question, the
   primary metric and the smallest difference that would change the decision.
   If you have already seen results, or the runs are finished and no threshold
   was recorded, label yours *post hoc*. Ask the user for the threshold; if you
   cannot, do not treat your own guess as theirs: report the effect size and
   give a conditional recommendation ("switch if X matters to you").
2. **Gather evidence.** Find the code, configs, logs, raw per-run results,
   commit SHA, environment and compute. List what is missing; with no commit,
   record file hashes. Summaries without per-run results cannot support
   uncertainty claims: ask for them or rerun.
3. **Analyse.** Read [references/statistics.md](references/statistics.md). Copy
   `scripts/stats.py` and `scripts/figures.py` into the report folder, so it
   reruns without this skill. Put the analysis in `make_figures.py`, so numbers
   are regenerated, not retyped. Check for data leakage.
4. **Make figures.** Read [references/figures.md](references/figures.md). Use
   `figures.py`, which renders each figure for light and dark readers. Open
   every PNG, look at it, and count that every data point is visible.
5. **Draft.** Copy [assets/report-template.md](assets/report-template.md) and
   follow [references/writing-guide.md](references/writing-guide.md). Write the
   Summary last. Delete guidance comments.
6. **Check.** Run both, until neither reports an error:
   - `python3 scripts/check_report.py <report.md>` finds omissions, not wrong
     science.
   - `python3 scripts/check_render.py <report.md>` loads the report in a browser
     in **dark and light mode** and saves screenshots to `reviews/render/`. Open
     every `figure-N-dark.png` and `figure-N-light.png` and both page shots, and
     look for clipped or colliding text, faint marks and missing data.
   This step is required. If it exits 2 (no browser), install one or say in the
   report and to the user that rendering was **not checked**; never imply it was.
7. **Independent review.** Read [references/review.md](references/review.md) and
   dispatch the reviewer sub-agents on the finished first draft. This step is
   required. Verify each finding, fix or rebut it, and record it in
   `reviews/review-log.md`.
8. **Record the readout** (default; skip only if the user says so). Once the
   report is final, follow [references/readout.md](references/readout.md): the
   report's own words read aloud with the `text-to-speech` skill, with its player
   and link directly under the title. Make a podcast only when the user asks for
   one.
9. **Deliver.** Rerun `make_figures.py`, then `check_report.py --final` and
   `check_render.py` (both modes again, since review fixes change figures; it
   also checks the audio loads). Optionally
   `python3 scripts/render_html.py <report.md>` (figures and audio are inlined;
   links to data files stay relative, so keep the HTML in the report folder).
   Deliver it as below, and tell the user the answer, the main caveats,
   what reviewers found, and what remains open. You cannot hear the audio: say so.

**Delivering to a reader.** An HTML file sent as an attachment can show as raw
source, for example in a phone app's file viewer. Where an Artifact or other page
hosting tool exists, publish a private page instead: render with `--link-audio`
to a scratch folder as `index.html`, and publish it together with
`readout/report.mp3` at that same relative path. Ask first if the results are
confidential. With no such tool, send the file and say to open it in a browser.

## Dependencies

`figures.py` needs matplotlib, `stats.py` needs numpy, `render_html.py` needs
markdown-it-py, `check_render.py` needs playwright (with Chromium) and
markdown-it-py. `check_report.py` needs only Python. The readout needs `uv`
and `ffmpeg` (see the text-to-speech skill). Use a virtual environment
or the project's own, and record versions in the report.

## Standards behind this skill

[references/standards.md](references/standards.md) lists the sources (REFORMS,
the NeurIPS and ML reproducibility checklists, and the statistics literature)
and maps their items to report sections. Read it when the report goes to a venue
or an outside audience, or when asked to justify a requirement. A venue's own
current checklist overrides this skill.
