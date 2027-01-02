---
name: white-paper
description: Brief, write, review, and open a pull request for practitioner white papers on a VitePress or docs site (docs/white-papers/). Use whenever the user wants long-form technical or thought-leadership writing for a docs site, such as a white paper, position paper, technical deep dive, survey, or lessons-learned write-up, or asks to turn notes, a project, a talk, or an idea into a paper, even if they never say "white paper". Also use it to review, tighten, fact-check, restructure, or publish an existing white paper. For empirical experiments with a frozen protocol or formal literature-synthesis papers targeting academic venues, use academic-paper instead.
---

# White Papers

A white paper convinces a specific, skeptical reader of one clear claim, using
evidence that reader accepts, in the author's own voice. Start from the host
repository's `CLAUDE.md` (and `docs/white-papers/_template.md` if present; else
[assets/template.md](assets/template.md)) for author name, citation format,
series layout, theme colors, and publishing commands.

## `white-paper` vs. `academic-paper`

| Use `white-paper` | Use [`academic-paper`](../academic-paper/SKILL.md) |
| --- | --- |
| Practitioner / thought-leadership essay, technical deep dive, position paper, problem–solution, lessons learned, or decision survey (typically 2,500–5,000 words) | Empirical research paper with frozen protocol, experiments, and simulated peer-review panel, or formal 4,000–6,000 word research-review synthesis |
| Published directly on a VitePress / docs site (`docs/white-papers/`) with numeric `[n]` citations | Built from Pandoc + BibTeX into standalone HTML (plus optional PDF / preprint submission) |
| Brief → draft → checker + independent review → readout → PR | Multi-round `wayfinder` map → research rounds → experiments/synthesis → QA panel |

## Ground rules

These protect the author's credibility.

- **Don't invent facts about the author or their results.** Employers, projects,
  metrics, dates, anecdotes, and opinions come from the user or files they point
  to. Where something is missing, leave a specific placeholder and ask:
  `[Result: p95 latency before and after caching, from load test]`.
- **Don't invent sources.** Cite only what the user gave you or what you opened
  and read in this session. Mark unverified works as
  `[Verify: Author, "Title", Venue Year]` so they get checked. Numbers without
  a source are placeholders, not facts.
- **Keep employers' confidential information out.** Leave out non-public details
  of current or past employers: internal system names, datasets, metrics,
  architecture, roadmaps, unreleased products, and colleagues' names.
  Generalize ("a high-traffic ranking service"), list anything borderline for
  the author to clear, and never imply an employer endorses the paper.
- **Voice and author rules.** Default to first person singular for a single
  author's experience and judgment (or `"we"` for team work, saying once who
  `"we"` is). Read the host repository's `CLAUDE.md` for exact author name,
  byline, citation format, pronoun rules, and house style (default: no em
  dashes, Title Case headings, en dashes only in ranges).

## Workflow

Start at the first step that isn't done yet, never skipping the brief. **The
brief is the only stop.** Once it is settled, carry the paper through outline,
writing, review, readout, and an open pull request in one go without pausing
for approval (unless the user explicitly asks for a checkpoint).

### 1. Brief

Gather what you already know from the conversation, issue, and linked files,
then settle the rest with the question tool (`AskUserQuestion` in Claude Code or
`ask_question` in Antigravity). If the thesis or scope is still loose, invoke
[`plan-through-questioning`](../plan-through-questioning/SKILL.md) until it
is concrete.

| | Question | Why it matters |
| --- | --- | --- |
| **Thesis** | What one sentence should the reader believe after reading? | Propose 2–3 arguable candidate theses if the user only has a topic. |
| **Reader** | Who is it for, what do they already know, and what will they decide or do differently? | Sets jargon, background depth, and what counts as evidence. |
| **Type** | Which kind of paper is it (see [Paper types](#paper-types))? | Shapes the middle sections. |
| **Evidence** | What measurements, incidents, comparisons, or code can be shared publicly? | Separates a white paper from an opinion post. |
| **Sources** | What prior work, docs, or posts should it cite or respond to? | Anchors Background and positions the argument. |

Also settle when relevant:

- **Length**, **co-authors** (only those the user names), and **series** (if
  the host repo groups papers in `docs/white-papers/<series>/`).
- **Preprint / DOI posting (optional):** if the author wants a timestamped DOI,
  compare fit dynamically from
  [`academic-paper/references/venues.md`](../academic-paper/references/venues.md)
  (endorsement, AI policy, DOI/license, moderation, current availability).
- **Companion presentation (optional):** ask whether to also build an
  [`html-presentation`](../html-presentation/SKILL.md) deck. Default to
  **skip** unless the user requests one or the host repo's `CLAUDE.md` requires
  it.

Record the brief in an HTML comment directly under the paper's frontmatter:

```md
<!--
Brief (authoring notes, not rendered)
Thesis:
Reader:
Type:
Evidence:
Companion deck: no (default) / yes
Open questions for author:
-->
```

If the user asks to skip questions ("just write it"), make reasonable choices,
state them in the brief comment and PR description, and leave specific
placeholders for evidence only the author can supply.

### 2. Outline

List each section with its heading, its point in one sentence, and the evidence
it rests on (or the gap). Put the outline in the PR description. Before writing:

- Read only the point sentences top to bottom: they should make the whole
  argument. Cut, merge, or move any section that doesn't advance the thesis.
- Pair every claim a skeptic would challenge with evidence or a placeholder.

### 3. Write

1. Work on a branch, never on the default branch. Copy the host repository's
   `docs/white-papers/_template.md` if present, otherwise
   [assets/template.md](assets/template.md), to `docs/white-papers/<slug>.md`
   (or `docs/white-papers/<series>/<slug>.md`). Delete template instructions
   from the frontmatter and insert the brief comment.
2. Register the paper right away where the host repository expects it:
   - Add it to the `papers:` frontmatter list in `docs/white-papers/index.md`
     (or the series' `index.md`) if present.
   - Add it to `docs/.vitepress/publications.ts` (or whatever nav/sidebar file
     `CLAUDE.md` specifies) if present.
3. Keep `Abstract`, `Introduction`, `Conclusion`, `References`, and
   `How to Cite`. Never add an Executive Summary (it repeats the Abstract).
4. Read [references/section-guide.md](references/section-guide.md) before
   writing. Write the body first, then the Abstract.
5. **Literature & preprint search:** search both broad scholarly indexes
   (`OpenAlex`, `Crossref`, `Semantic Scholar`) and topic-relevant open-access
   preprint platforms (`arXiv`, `Zenodo`, `OSF Preprints`, `HAL`,
   `Cryptology ePrint Archive`, `bioRxiv`/`medRxiv`, `ChemRxiv`, `engrXiv`,
   `TechRxiv`, `Preprints.org`, `SSRN`, `RePEc`/`MPRA`) following
   [`academic-paper/references/literature.md`](../academic-paper/references/literature.md).
   Open every source you cite, record its URL, mark preprints as preprints, and
   prefer the published version when one exists.
6. Argue in paragraphs (2,500–5,000 words unless the brief says otherwise). Add
   3 to 6 figures while writing (see [Figures](#figures)).

### 4. Review

1. **Mechanical check:** run from the repository root and fix every error:

   ```bash
   node <skill>/scripts/check-paper.mjs docs/white-papers/<slug>.md
   ```

   Pass `--base /<Base>/` if the VitePress `base` isn't auto-detected from
   `docs/.vitepress/config.*`, or `--no-readout` if the repo skips audio.
2. **Citation verification:** confirm every cited URL resolves and matches the
   claim. When entries have DOIs or preprint IDs (including DataCite/Zenodo,
   HAL, or IACR ePrint), you can also cross-check with
   [`academic-paper/scripts/check_citations.py`](../academic-paper/scripts/check_citations.py)
   against a temporary `.bib` extract.
3. **Visual QA gate:** inspect every figure in a real browser following
   [`academic-paper/references/visuals.md`](../academic-paper/references/visuals.md):
   desktop light mode, dark mode, enlarged lightbox, and `390px` mobile width
   (no clipped/overlapping labels, no sideways scroll, readable contrast).
4. **Independent reviewer (default):** dispatch **one fresh, read-only
   sub-agent** (who did not write the draft) to review the paper against
   [references/review-checklist.md](references/review-checklist.md) using the
   Skimmer, Skeptic, and Editor lenses—checking the argument, opening cited
   sources for consequential claims, and flagging **Blocking** vs.
   **Improvement** issues. Skip this only if the user opted out or asked for a
   quick review-only pass.
5. Apply fixes and turn anything only the author can supply into a specific
   placeholder.

When asked only to review an existing paper, run this step and report Blocking
findings first with suggested rewrites; edit only if requested.

### 5. Record the Readout

Every white paper gets a spoken readout by default—skip only when the user says
no (add `readout: false` to frontmatter) or the host repo opts out.

Record once text and figures are final and no placeholders remain (a draft PR
with open placeholders has no readout yet):

1. Use [`text-to-speech`](../text-to-speech/SKILL.md) with `--paper`.
2. Explain every figure and table in 2–3 sentences in
   `audio/notes/docs/white-papers/<slug>.yml`, claiming nothing they don't show:

   ```bash
   tts=<text-to-speech>/scripts/tts.py
   uv run $tts --paper pending docs/white-papers/<slug>.md
   uv run $tts --paper show    docs/white-papers/<slug>.md
   uv run $tts --paper render  docs/white-papers/<slug>.md
   ```

3. Place `<ReadoutPlayer src="/white-papers/<slug>/readout.mp3" />` on its own
   line directly under the title. Keep audio off `main` (publish to `gh-pages`
   under the path the host repo's publish script expects). Note length, size,
   and any words worth checking by ear in the PR description.

### 6. Companion Presentation (Optional)

Only if requested in the Brief or required by the host repo's `CLAUDE.md`,
build a narrated companion deck with
[`html-presentation`](../html-presentation/SKILL.md), publish it beside the
paper, and link it at the top.

### 7. Open the Pull Request

1. Fill in the meta date (`Month YYYY`), reading time reported by
   `check-paper.mjs`, and citation year.
2. Run `node <skill>/scripts/check-paper.mjs docs/white-papers/<slug>.md --publish`
   (must pass when no placeholders remain) and `npm run build` (fails on dead
   internal links). If the host site enables math rendering
   (`markdown: { math: true }`), check built HTML for stray `$` or MathJax
   error nodes.
3. Open the PR on the branch—as a **draft PR** while placeholders remain—with
   the thesis/reader/type, outline, grouped open placeholders, independent
   review summary, choices made without asking, weakest points, and checker/build
   results. Note optional preprint/DOI venues if the user expressed interest.
4. Once ready and merged, publish using the host repository's docs workflow
   (e.g., `scripts/publish-site.sh` or `gh-pages` build/push) and verify the
   live page (and readout player if recorded).

To revise a published paper, keep its slug (so links and citations stay intact),
add `Updated [Month YYYY]` to the meta block for substantive edits, and
re-record the readout whenever prose or figures change.

## Figures

Every paper gets 3 to 6 concept or data figures unless the author waives them.
Follow [`academic-paper/references/visuals.md`](../academic-paper/references/visuals.md)
for theme-aware inline SVG styling, caption-row zoom controls (keep controls
outside the SVG frame), and visual QA.

- **Only what the paper says.** Never invent data or trends; label schematics
  `"Schematic."` and calculations as arithmetic.
- Use the host repository's figure component and CSS if it has them (e.g.,
  `docs/.vitepress/theme/figures/<Name>.vue` wrapped in `<ResearchFigure>`).
  Otherwise copy or adapt `ResearchFigure.vue` and `figures.css` from
  `plugins/aifactory-base/skills/academic-paper/assets/`.
- Reference every figure by number in the paragraph it illustrates.

## Paper Types

| Type | Use when | The middle sections become |
| --- | --- | --- |
| Technical deep dive | Explaining how an approach or system works and when to use it | Background, Approach (one `###` per component), Results, Discussion |
| Problem–solution | Arguing that a specific approach fixes a costly problem | The Problem (quantify cost), Proposed Solution, Evidence |
| Position | Arguing for a view on industry practice | The Argument (one `###` per claim), Evidence, Objections (stated fairly, then answered) |
| Lessons learned | Distilling what building or running something taught | What We Built, What Happened (including failures), Lessons |
| Survey | Comparing options for a decision | Evaluation Criteria, Comparison (table + one `###` per option), Recommendations |

## Site Mechanics

- **Frontmatter:** `title` (matches H1), `description` (one sentence, ≤ ~160
  chars), and `outline: [2, 3]`. Optional `readout: false`.
- **Meta block:** `<div class="paper-meta">` with byline, date, reading time,
  and 2–4 `<span class="tag">Topic</span>` chips.
- **Abstract:** inside `::: info Abstract`.
- **Citations:** bracketed numbers `[1]` or `[2, 5]`, ordered by first
  appearance, matching the numbered `## References` list.
- **Math & diagrams:** check the host repository's `docs/.vitepress/config.*`
  for `markdown: { math: true }` or Mermaid plugins before using them (for
  example, `jlnerd/Portfolio` enables `markdown: { math: true }`). Draw concept
  diagrams as inline SVG [figures](#figures).
- **Links:** root-absolute site paths without the VitePress `base` prefix.
- **Series & drafts:** related papers may live in `docs/white-papers/<series>/`
  with their own `index.md` hub. Drafts under `drafts/` or files starting with
  `_` are excluded when configured in `srcExclude`.
