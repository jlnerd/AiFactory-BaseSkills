# Review Checklist

Use this after drafting, for the fresh independent reviewer pass, and whenever you're asked to review an existing paper. Read the paper three times, each time with one lens, because it is hard to judge the argument and the commas at once:

1. **Skimmer** (two minutes): title, abstract, headings, figure captions, and recommendations. Do these alone carry the argument?
2. **Skeptic** (the reader in the brief, reading slowly): for every claim, ask "says who?", "compared to what?", and "how was that measured?"
3. **Editor**: sentences and site conventions.

Label each finding **Blocking** (wrong, unsupported, or unsafe to publish) or **Improvement**, and report Blocking findings first.

## Argument

- [ ] The thesis is explicit in the abstract and in the first few paragraphs of the Introduction, in compatible wording.
- [ ] Each section's point advances the thesis; nothing is there only because the template had a slot for it.
- [ ] The Recommendations follow from evidence in the paper, not from general good practice.
- [ ] The strongest objection is stated fairly and addressed.
- [ ] The Conclusion claims no more than the Results showed.

## Reader Fit

- [ ] Jargon and background match the reader in the brief.
- [ ] The Introduction makes the problem concrete for that reader within the first screen.
- [ ] The reader knows what to do differently after reading.

## Evidence and Accuracy (Blocking)

- [ ] Every quantitative claim has a source: a citation, or a measurement the author supplied, with its setup stated.
- [ ] Nothing about the author, their employers, or their results was invented; gaps are specific placeholders.
- [ ] Literature and preprint searches covered broad indexes plus topic-relevant open-access preprint platforms per [`academic-paper/references/literature.md`](../../academic-paper/references/literature.md).
- [ ] Every cited source was provided by the user or opened and read in this session; anything else is marked `[Verify: …]`. Preprints are labelled as preprints, and published versions are preferred when available.
- [ ] Numbers agree everywhere they appear: abstract, body, tables, and figures.
- [ ] Units, baselines, and comparison conditions are stated.
- [ ] Claims are scoped to the evidence: one system or one workload doesn't support "in general".

## Confidentiality (Blocking)

- [ ] No non-public details of current or past employers: internal names, datasets, metrics, architecture, roadmaps, unreleased products, or colleagues.
- [ ] Anything borderline is listed for the author to clear.
- [ ] Nothing implies that an employer endorses the paper.

## Structure and Skimmability

- [ ] The abstract is 150–250 words and stands alone.
- [ ] There is no Executive Summary; the abstract is the only summary.
- [ ] Headings are in Title Case and informative where that helps. The page outline shows H2 and H3 only, so deeper headings are rare.
- [ ] Every figure and table has a caption that states its takeaway and is referred to by number in the text.
- [ ] No section is a wall of text or a wall of bullets.

## Prose

- [ ] Topic sentences carry the argument.
- [ ] Terminology is consistent, and acronyms are defined.
- [ ] No hype, throat-clearing, or other tells listed in the section guide.
- [ ] No em dashes (unless the host repository's style allows them); en dashes only in ranges.
- [ ] Voice and pronoun conventions match the brief and the host repository's `CLAUDE.md`.

## Site Conventions & Delivery

- [ ] The frontmatter `title` matches the H1, and the `description` is one sentence of at most about 160 characters.
- [ ] The meta block has the byline, date, reading time, and two to four tag chips.
- [ ] Citations are `[n]` and match the References list; How to Cite uses the right author format, base URL, and slug (including the series folder, if any).
- [ ] 3 to 6 figures, each drawn only from what the paper says, referred to by number, and verified against the visual QA gate in [`academic-paper/references/visuals.md`](../../academic-paper/references/visuals.md) (desktop light, dark, lightbox, and `390px` mobile width). Any image has alt text and a root-absolute path.
- [ ] Internal links are root-absolute, without the site's base prefix (for example `/Portfolio/`).
- [ ] If the site enables math rendering (`markdown: { math: true }`), built HTML contains no stray `$` delimiters or MathJax error nodes.
- [ ] The readout matches the paper as it now reads (unless opted out with `readout: false` or `--no-readout`), and its figure and table explanations claim nothing they don't show.
- [ ] If requested in the Brief (or required by `CLAUDE.md`), the companion `html-presentation` deck is built and linked from the top of the page.
- [ ] `check-paper.mjs` passes (with `--publish` before merging), and `npm run build` succeeds.
