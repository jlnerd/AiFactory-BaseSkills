# Research review papers

For a paper that synthesises sources and runs no experiments. Worked out on a
15-paper history research series (about 6,000 words each), where the first
version had been terse bullet notes. Everything in `integrity.md` applies; this
file replaces the protocol, experiment and results-reproduction steps.

## Contents
- When to use it
- The brief
- Paper shape
- Running a batch
- Independent review
- Applying corrections safely
- Cross-paper consistency
- Delivery
- What went wrong and the fix

## When to use it

The user wants depth: "full academic papers", "reads too terse", background
research for a book, product or decision. Split the material into papers that
each ask one question. A good paper title names the question and the period, not
the topic. A single paper is 4,000 to 6,000 words; past about 7,000, split it.

By default, run a research-review paper through a **wayfinder map** (GitHub
tickets, delegation, and go gate). Always ask the user first
(`AskUserQuestion` in Claude Code or `ask_question` in Antigravity) so they can
opt out of the map and run directly under one brief with writer and independent
reviewer sub-agents. During the opening questioning round, **prompt the user to pick a preprint
location (or another venue or docs-only review), recommending the best fit
dynamically** based on domain, paper type (survey/synthesis vs. empirical), and
endorsement status, and highlighting the differences in a concise comparison
table (endorsement, AI policy, DOI/license, moderation, current availability)
from [venues.md](venues.md).

## The brief

Write one shared brief file before launching anyone, and point every writer at
it. It carries: the question and scope of that paper; the structure below; the
evidence rules; where earlier notes and saved downloads live; the output paths;
and a final-message limit (about 250 words). Rules to put in it:

- Search both broad scholarly indexes (OpenAlex, Crossref, Semantic Scholar) and
  topic-relevant open-access preprint platforms per
  [literature.md](literature.md); record every platform searched or skipped in
  the search log.
- Every factual claim has a source the writer opened. Each reference says how
  much was read: full text, abstract only, extract, second-hand, or not opened.
- Never invent a source, quote or number. Quote only from text on screen.
- Say where scholars disagree and name them. Mark inference as inference.
- Do not drop a hedge to make a sentence cleaner. Do not call a finding settled
  when the source calls it open.
- Look for the people the topic is about and for scholars from those communities,
  and confirm each affiliation from an opened page. Say plainly when none is found.
- Write for the web: the fetch budget is shared across agents. Give a fallback
  (curl through the shell) and tell writers to say what they could not open.
- Each writer also produces `<slug>.additions.md`: new claims beyond the old notes
  with their sources, and every correction to older material. This is the
  reviewer's audit list.

## Paper shape

`# Title`; `**Abstract.**` (150 to 250 words: the question, the method of
reading, the findings, the limit); `## 1. Introduction` in the order of
`writing.md` (the problem, why it matters, what is known, the gap, what this
paper does and finds); numbered argued sections; one section on where scholars
disagree; `## Limits of the evidence`; `## Conclusion`; `## References` with a
read-status for each. Third person, no tags in the prose, tables only where they
carry dates or numbers. For chronological papers, organise the body by period
and put a short table of key dates with how firmly each is fixed.

- Add 2 to 6 focused visuals (maps, schematic diagrams, comparison charts,
  timelines) whenever spatial, structural, quantitative, or chronological claims
  warrant them. Follow [visuals.md](visuals.md) for inline SVG theming,
  sourced vector coastlines (`scripts/project_map.py`), caption-row zoom
  controls, and evidence-tier line styles.

## Running a batch

- Run writers in waves of up to eight, one paper each, in parallel, on the
  strongest model. Give each its own work folder for downloads.
- Writers write to a scratch folder, not the repository. You integrate.
- Expect a writer to be stopped by a safety check or by the fetch budget. Do not
  retry blocked content in different words; note it, narrow the scope or report
  it to the user. Never silently skip a paper.
- Writers that stop early should still leave the additions file.

## Independent review

After each wave, start fresh reviewers who did not write the papers, two to four
papers each, and give them the papers and additions files, not your opinion.
Each reviewer:

1. opens the sources behind the 12 to 15 most consequential claims per paper
   (numbers, dates, quotations, named positions), checking first those marked
   extract, abstract-only or second-hand;
2. looks for dropped hedges, misattributed positions, quotations not in the
   source, and references listed but not cited;
3. settles listed cross-paper questions;
4. checks every figure against the visual QA gate in [visuals.md](visuals.md)
   (desktop light mode, dark mode, lightbox, and `390px` mobile width);
5. writes `review-X.md`, never editing the papers: each problem as file, the exact
   old sentence copied verbatim, the replacement, and the evidence, with
   "confirmed errors" separated from "could not verify".

Reviewers on this series found about 50 confirmed errors in 15 papers, almost all
dropped hedges or wrong-table numbers; none of the testable quotations was
invented. Treat that as the expected shape, not a reason to skip review.

## Applying corrections safely

Apply old/new replacements by script, counting that the old text occurs exactly
once, and report the ones that do not match. Rules learned the hard way:

- **Back up every paper before any bulk edit.** A one-line script that opened a
  file for writing before reading it erased four finished drafts. Write with
  read-then-write in two statements, or write to a temp file and move it.
- Check the size of every file after a bulk edit (`wc -c`) before going on.
- Keep a copy of the final set outside the working folders.

## Cross-paper consistency

Papers written in parallel will state the same fact differently. Before
integration, list the shared facts the reviewers settled (a date, a number, a
reading of one source) and make every paper use the settled wording. Earlier
verdicts in a fact-check log may be reversed by the new reading; correct the log
and mark the old entry superseded rather than leaving two answers.

## Delivery

- Put papers where the host repository keeps its pages, update its indexes, README
  and layout rules, run its build and link check, open the pull request, merge,
  publish, and open the live page.
- **Check math rendering in the built HTML** before publishing: on VitePress
  sites, install `markdown-it-mathjax3` and set `markdown: { math: true }` in
  `.vitepress/config.mts`. Scan rendered body text (excluding `<script>`,
  `<style>`, `<mjx-container>`, and `<code>`) for stray `$` characters or
  MathJax error nodes (`mjx-merror` / `data-mjx-error`), and inspect at least
  one math-heavy prose section in light, dark, and `390px` mobile views.
- Old addresses that disappear get redirect pages to the paper that now holds
  their text. Tell any other project thread that links to them.
- Add a log section to the fact-check file: what was reviewed, how many errors,
  what was reversed, what is still unverified, and what was not written.
- A paper that has a presentation publishes it too and links to it at the top
  ([presentation.md](presentation.md)).
- Record each paper's readout ([readout.md](readout.md)). A figure is explained in the notes, never
  read as SVG labels. Long papers take about half their running time to record; say how long it
  will be, record in batches, and publish the text first.
- Say plainly in the report what was read only as an abstract and what no source
  could be found for.

## What went wrong and the fix

| Problem | Fix |
|---|---|
| Terse notes first, a paper rewrite later | Start from this shape; ask the user about depth at the first question round |
| A writer stopped by a safety check after research | Keep the downloads, narrow or report; do not retry the same content |
| Shared fetch budget exhausted | Tell writers to use curl, and mark unopened sources |
| Fact checks contradicting each other | A settlement table, and mark old verdicts superseded |
| Bulk edit erased drafts | Back up first; read before write; check sizes |
| Overlaid zoom button clipped map scale bars and mobile titles | Put `Enlarge` in the caption row outside the SVG frame (`assets/ResearchFigure.vue`) |
| Dense map/timeline labels collided at `390px` | Inspect desktop, dark mode, lightbox, and `390px` mobile before shipping ([visuals.md](visuals.md)) |
| Inline `$...$` LaTeX rendered literally on a VitePress site | Enable `markdown-it-mathjax3` + `markdown: { math: true }`, scan built HTML outside `<mjx-container>` for stray `$` / error nodes, and inspect rendered prose |
