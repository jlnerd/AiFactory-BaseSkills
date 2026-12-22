---
name: academic-paper
description: Take a research idea to a submission-ready academic paper (NeurIPS, ICML, ICLR style, or a journal such as Nature or Science) by wrapping the wayfinder skill - a charted map, default research rounds, a frozen protocol, experiments with their own reports, the written paper, then simulated peer review and reproduction looped with fixes until it holds up. Ships the PDF with a companion page that has a podcast at the top. Use when the user asks for an academic, conference or journal paper. Runs for a long time and, like wayfinder, merges to the default branch without asking after the user's one go.
argument-hint: "[research idea | map issue number or URL] [owner/repo] [venue]"
disable-model-invocation: true
---

# Academic paper

This skill is [`wayfinder`](../wayfinder/SKILL.md) with a paper as the
destination. **Read wayfinder's SKILL.md first and follow all of it**: the map,
ticket types, delegation, the go gate, one implement ticket at a time, and the QA
loop. This file only adds to it or, where it says so, replaces a step. Also use
[`experiment-report`](../experiment-report/SKILL.md) for every experiment and
[`podcast`](../podcast/SKILL.md) for the episode.

Request: `$ARGUMENTS`

## Rules that outrank everything else

The loop below pushes until reviewers are satisfied. These stop that pressure
from producing a false paper ([references/integrity.md](references/integrity.md)):

- **Never invent** a result, number, citation, quote or baseline. A cited work
  has been opened and read far enough to support the sentence citing it.
- **Fix hypotheses, metrics, data splits and baselines before running**
  experiments. Anything changed later is recorded as post hoc and labelled so in
  the paper.
- **The test set answers the question once.** No tuning, model choice or claim
  wording is selected on it to get past a reviewer.
- **A negative or weaker result is a finished paper.** When the evidence does not
  support a claim, narrow or drop the claim. Never rerun until it does.
- **The authors are people.** The user decides the author list, submits the paper
  and answers for it. Never submit, post a preprint or contact anyone.
- Unpublished research is private. See "Where it lives".

## The paper folder

```
papers/<slug>/
  claims.md          # every claim, its evidence and status
  protocol.md        # hypotheses, metrics, splits, baselines, budget; frozen
  literature/        # search-log.md, one note per key paper
  experiments/<id>-<name>/   # an experiment-report folder each
  results/*.json     # the numbers the paper uses
  paper/             # main.tex, sections/, figures/, refs.bib, results.tex
  reviews/round-<n>/ # reviews, rebuttal.md, checker output
  page/              # companion page: page.md, podcast/
```

## 1. Chart

Follow wayfinder's "Chart the map", with these changes. The first
`plan-through-questioning` round must settle:

- the research question, the contribution hoped for, and what would falsify it;
- the venue and deadline; **read the venue's current instructions now** (start
  from [references/venues.md](references/venues.md), which goes stale);
- where compute runs and its cost cap, which data may be used and its licence;
- who the authors are, and what the user already has (code, results, drafts);
- **the bar for done**: by default the exit bar in section 5.

**Where it lives.** Map issues, comments and merged files expose the work. Use a
private repository. If the target is public, say what would be exposed and do not
chart until the user accepts it.

The destination reads like: "A <venue> submission on <question> that passes the
exit bar, with a companion page." The full ticket layout, with blocking edges, is
in [references/map.md](references/map.md).

## 2. Research rounds (default, before the go)

Run at least three rounds of `research` tickets, each building on the last
([references/literature.md](references/literature.md)):

1. **Survey:** the field, the closest work, standard datasets, metrics, baselines.
2. **Attack the novelty:** agents told to find the paper that already did this.
3. **Method scrutiny:** how strong papers on this question are evaluated, what
   reviewers reject, which baselines and ablations are expected, statistics needed.

**Before the go nothing is committed:** research sub-agents do not write files.
Notes, search log, draft claims and protocol go in ticket comments, and the
scaffold ticket quotes or links them and commits them verbatim.

Add rounds until one changes nothing in the plan. Then a `questioning` ticket
puts the findings to the user: proceed, narrow, pivot or stop, and the draft
claims and protocol (shapes: [assets/claims.md](assets/claims.md),
[assets/protocol.md](assets/protocol.md)). Only then ask for wayfinder's go.

## 3. Build and experiment

`implement` tickets, in order: scaffold and data checks; the method and baselines,
with tests; a pilot that never touches the test set; then freeze `protocol.md`;
main experiments; ablations and robustness checks.

- Implement sessions see only their own repository. Each ticket body names the
  skills and scripts it needs by their path in `jlnerd/AiFactory-BaseSkills`
  (read with `gh api`), and copies of the scripts go in `papers/<slug>/tools/`.
- Every experiment gets an `experiment-report` in `experiments/`. Its
  four-reviewer step needs sub-agents, which the runner's own sub-agents cannot
  start: the ticket says the **session itself** dispatches the four reviewers
  after the runner's implement phase. Skip the report's podcast here.
- At the freeze, post the commit SHA of `protocol.md` as a map comment. Log every
  test-set evaluation in `results/test-log.md`, appending only. After test results
  have been seen, a change to the method needs a fresh holdout or the user's
  explicit decision, stated in the paper.
- Jobs longer than a session, or needing hardware the session lacks, follow the
  procedure settled at charting: how to submit, where checkpoints live, the job
  handle kept on the ticket, how to resume. Data is fetched by a committed script
  that checks hashes.
- These repositories' rules may file learnings or follow-up issues elsewhere.
  Tell each session: nothing about the research leaves this repository.
- Each experiment writes the numbers the paper needs to `results/<name>.json`.
- Surprises go back to the map as new tickets. A result that undermines the
  question is a `questioning` ticket for the user, not a quiet change of question.

## 4. Write

`implement` tickets per [references/writing.md](references/writing.md), in the
order figures and tables, method, experiments, related work, introduction,
conclusion, abstract, title. Each result number comes from
`scripts/make_macros.py`, never from typing. Figures come from experiment-report's
`figures.py`; save the light version as PDF or PNG for print. Add the venue's
required statements: limitations, reproducibility, checklist, data and code
availability, and the AI-use disclosure.

## 5. Peer review and QA loop

This replaces wayfinder's single `qa` sub-agent. You, the orchestrator, dispatch
the panel in [references/peer-review.md](references/peer-review.md), with fresh
agents every round: three reviewers, an area chair, a reproducer and an auditor
of citations and numbers. The reproducer and auditor also run:

```bash
python3 <skill>/scripts/make_macros.py results/*.json -o paper/results.tex
(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex)
python3 <skill>/scripts/check_paper.py paper/main.tex --claims claims.md \
    --anonymous --pdf paper/main.pdf --page-limit <n>      # flags as the venue needs
python3 <skill>/scripts/check_citations.py paper/main.tex paper/refs.bib \
    -o reviews/round-<n>/citations.json
```

Run `mkdir -p reviews/round-<n>` first. Post the reviews, the concern ledger and
the rebuttal as comments on the `qa` ticket; the first fix ticket of the round
quotes and commits them under `reviews/`.

Each accepted concern becomes an `implement` ticket (new experiments first, then
text), answered in `rebuttal.md`; a new `qa` round follows. **Exit bar, all of it:**

- the checkers pass, and every citation they could not check was verified by hand;
- a clean checkout plus the data script reproduces the reported numbers within
  stated tolerance;
- no major concern in the ledger is open;
- every claim in the abstract, introduction and conclusion matches a `supported`
  row in `claims.md`. Dropping or rewording the main claim (C1) needs the user.

Report each reviewer's score. If any is below the venue's "accept", the user
decides whether to ship, do more or narrow; do not loop to raise a score.
**After three rounds, stop and ask the user** with the open concerns and options
(more work, a narrower claim, a stated limitation, stop), and again every round
after. Keep wayfinder's stall guard too. Only the user can lower the bar.

## 6. Ship

Wayfinder closes the map when QA passes. Here, first add and run the page
ticket, then close it.

- `paper/main.pdf`, built from a clean tree. For double-blind review it carries no
  names, repository links or podcast link.
- **The companion page**, podcast at the top: write `page/page.md` (title, player
  and link, abstract, the main figure, links to the PDF and reports), make the
  episode as [experiment-report's podcast settings](../experiment-report/references/podcast.md)
  describe, but 6 to 10 minutes and from the final paper. The renderer refuses
  files outside `page/`: copy **both** the light and dark versions of the figure
  there and use experiment-report's `<picture>` markup, and copy any report you
  link or leave the link out. A fresh agent checks the page and transcript against
  the final PDF. Render with
  experiment-report's `render_html.py` and `check_render.py`, and deliver it as
  that skill's "Delivering to a reader" says. Copy the PDF beside it so the link
  works.
- Tell the user: the claims and their evidence, the final reviews, what is weak,
  what you could not verify (including the audio, which you cannot hear), and
  what only they can do: authorship, licences, disclosure, submission.

Simulated reviewers are not peer review. Never say the paper will be accepted.

## Dependencies

`latexmk` and a TeX distribution, poppler (`pdftotext`), the venue's style file,
and experiment-report's and podcast's tools. The checkers need only Python;
`check_citations.py` needs network access to Crossref, arXiv and OpenAlex.
