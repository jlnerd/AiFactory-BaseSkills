---
name: academic-paper
description: Take a research idea to a submission-ready academic paper (NeurIPS, ICML, ICLR style, or a journal such as Nature or Science) by wrapping the wayfinder skill - a charted map, default research rounds, a frozen protocol, experiments with their own reports, the written paper, then simulated peer review and reproduction looped with fixes until it holds up. Ships the paper as one HTML page with a spoken readout of it at the top, exportable to PDF. Also covers research-review papers (a sourced literature or evidence synthesis with no experiments) through references/review-paper.md. Use when the user asks for an academic, conference or journal paper, or for research that reads like full academic papers. Runs for a long time and, like wayfinder, merges to the default branch without asking after the user's one go.
argument-hint: "[research idea | map issue number or URL] [owner/repo] [venue]"
disable-model-invocation: true
---

# Academic paper

This skill is [`wayfinder`](../wayfinder/SKILL.md) with a paper as the
destination. (If the destination or research question isn't clear yet, start with
[`refine-ideas`](../refine-ideas/SKILL.md).) **Read wayfinder's SKILL.md first and follow all of it**: the map,
ticket types, delegation, the go gate, one implement ticket at a time, and the QA
loop. This file only adds to it or, where it says so, replaces a step. Also use
[`experiment-report`](../experiment-report/SKILL.md) for every experiment and
[`text-to-speech`](../text-to-speech/SKILL.md) for the spoken version.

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

## Two kinds of paper

- **Empirical** (experiments, a frozen protocol, results): everything below.
- **Research review** (a literature or evidence synthesis that runs no
  experiments: history, policy, background research for a book or product, a
  state-of-the-field essay): the user asks for "full academic papers" or "more
  depth" on a topic. Follow [references/review-paper.md](references/review-paper.md)
  instead of sections 3 and 5. It keeps the rules above, the research rounds, the
  writing method and an independent review, drops the protocol and experiments,
  and writes into the host repository's own layout (often a docs site) rather
  than the folder below. **By default it uses a wayfinder map; always ask the
  user (`AskUserQuestion` in Claude Code or `ask_question` in Antigravity)
  before starting so they can opt out of the map and run directly as waves of
  agents (including fresh independent reviewers) under one brief.**

## The paper folder

```
papers/<slug>/
  claims.md          # every claim, its evidence and status
  protocol.md        # hypotheses, metrics, splits, baselines, budget; frozen
  literature/        # search-log.md, one note per key paper
  experiments/<id>-<name>/   # an experiment-report folder each
  results/*.json     # the numbers the paper uses
  paper/             # paper.md, refs.bib, figures/, readout/, paper.html (built)
  reviews/round-<n>/ # reviews, rebuttal.md, checker output
  tools/             # copies of the scripts the sessions run
```

**The deliverable is `paper/paper.html`:** one page, a readout of the paper at the
top. A PDF is an export on request.

## 1. Chart

Follow wayfinder's "Chart the map", with these changes. The first
`plan-through-questioning` round must settle:

- the research question, the contribution hoped for, and what would falsify it;
- the venue and deadline — **prompt the user to pick a preprint location (or
  a conference/journal or docs-only), recommending the best fit dynamically**
  based on domain, paper type (original research vs. review/survey), and
  endorsement status (do not default to arXiv blindly). Show a concise
  side-by-side comparison covering endorsement, AI policy, DOI/license,
  moderation, and current availability (starting from
  [references/venues.md](references/venues.md), which goes stale); **read the
  chosen venue's live instructions now**;
- where compute runs and its cost cap, which data may be used and its licence;
- who the authors are, and what the user already has (code, results, drafts);
- **the bar for done**: by default the exit bar in section 5.

**Where it lives.** Map issues, comments and merged files expose the work. Use a
private repository. If the target is public, say what would be exposed and do not
chart until the user accepts it.

The destination reads like: "A paper on <question>, written to <venue>'s
standards, as an HTML page that passes the exit bar." The full ticket layout, with blocking edges, is
in [references/map.md](references/map.md).

## 2. Research rounds (default, before the go)

Run at least three rounds of `research` tickets, each building on the last
([references/literature.md](references/literature.md)):

1. **Survey:** the field, the closest work, standard datasets, metrics, baselines.
2. **Attack the novelty:** agents told to find the paper that already did this.
3. **Method scrutiny:** how strong papers on this question are evaluated, what
   reviewers reject, which baselines and ablations are expected, statistics needed.

Search both broad scholarly indexes (OpenAlex, Crossref, Semantic Scholar) and
topic-relevant open-access preprint platforms (arXiv plus Zenodo, OSF Preprints,
HAL, Cryptology ePrint Archive, bioRxiv/medRxiv, ChemRxiv, TechRxiv, engrXiv,
Preprints.org, SSRN, or RePEc/MPRA as the topic warrants), recording every
platform searched—or skipped and why—in `literature/search-log.md`.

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
  after the runner's implement phase. Skip the report's audio here.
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
conclusion, abstract, title. The source is `paper/paper.md`; each result number is
a `{{res:...}}` token filled from `results/`, never typed. Empirical data plots
come from experiment-report's `figures.py`, light and dark, in `paper/figures/`.
**Every paper, research reviews included, has figures that explain its concepts** (at least 2,
usually 3 to 6), not only result plots; only the user can waive them.
For maps, schematic diagrams, cutaways and timelines, follow
[references/visuals.md](references/visuals.md) (inline SVG with theme CSS
variables, real vector coastlines via `scripts/project_map.py`, and controls
kept outside the SVG frame). Add the
venue's required statements: limitations, reproducibility, checklist, data and
code availability, and the AI-use disclosure. The venue sets the structure and
length; the output is HTML whatever the venue.

## 5. Peer review and QA loop

This replaces wayfinder's single `qa` sub-agent. You, the orchestrator, dispatch
the panel in [references/peer-review.md](references/peer-review.md), with fresh
agents every round: three reviewers, an area chair, a reproducer and an auditor
of citations and numbers. The reproducer and auditor also run:

```bash
python3 <skill>/scripts/build_paper.py paper/paper.md --results results
python3 <skill>/scripts/check_paper.py paper/paper.md --claims claims.md \
    --results results --word-limit <n> --anonymous   # flags as the venue needs
python3 <skill>/scripts/check_citations.py paper/paper.md paper/refs.bib \
    -o reviews/round-<n>/citations.json
python3 <experiment-report>/scripts/check_render.py paper/paper.html \
    --shots reviews/round-<n>/render     # then open the screenshots, the lightbox ones too
```

The page takes the repository docs site's colours and light/dark setting (else black or white,
following the system), scrolls wide tables and enlarges figures on a tap; `check_render.py` checks
these, so add no page-level workarounds for them.

Also complete the visual QA gate in [references/visuals.md](references/visuals.md)
(desktop light mode, dark mode, enlarged lightbox, and `390px` mobile width: no
overlapping labels, clipped titles, or low-contrast text).

Run `mkdir -p reviews/round-<n>` first. Post the reviews, the concern ledger and
the rebuttal as comments on the `qa` ticket; the first fix ticket of the round
quotes and commits them under `reviews/`.

Each accepted concern becomes an `implement` ticket (new experiments first, then
text), answered in `rebuttal.md`; a new `qa` round follows. **Exit bar, all of it:**

- the checkers pass, and every citation they could not check was verified by hand;
- the figures explain the paper's main concepts and pass the visual QA gate;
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

This replaces wayfinder's "Report and present" for the report and audio:
`paper.html` is the report. The `report` ticket is blocked by the last `qa` round;
run the readout ticket first, then `report`, which builds only the presentation
(as [wayfinder's report brief](../wayfinder/references/report.md) says; where it
goes is settled by "Presentation" below). Close the map after it.

- **Readout:** every paper gets a spoken version of its own text, unless the user says not to.
  A paper never gets a podcast unless the user asks for one, even if a ticket or another skill does.
  Follow [references/readout.md](references/readout.md): record the final paper with
  `text-to-speech`, explain each figure, table and equation, and put the player under the title.
- **Build** `paper.html` from a clean tree with `--link-audio` and run `check_render.py` on it
  again. The page plays `readout/paper.mp3` from beside it, so deliver the two together.
- **Presentation:** follow [references/presentation.md](references/presentation.md).
  A paper on the repository's Pages site always has its presentation published there
  with it, and links to it at the top.
- **PDF, only if asked:** `python3 <skill>/scripts/html_to_pdf.py paper/paper.html`.
  It is a reading copy. NeurIPS, ICML, ICLR and many journals require their own
  template, so before submitting to one, say so and offer a conversion ticket.
- Tell the user: the claims and their evidence, the final reviews, what is weak,
  what you could not verify (including the audio, which you cannot hear), and
  what only they can do: authorship, licences, disclosure, submission.

Simulated reviewers are not peer review. Never say the paper will be accepted.

## Dependencies

`pandoc` (citations and MathML), experiment-report's and text-to-speech's tools, and
Chromium with Playwright for the render check and PDF export. No LaTeX. The
checkers need Python and pandoc; `check_citations.py` also needs network access
to Crossref, DataCite, arXiv, HAL, IACR ePrint, and OpenAlex.
