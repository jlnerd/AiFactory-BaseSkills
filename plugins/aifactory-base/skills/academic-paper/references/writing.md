# Writing the paper

## Contents
- Before the text
- Introduction
- Sections
- Sentences, figures and tables

## Before the text

State the paper's one idea in two sentences. If you cannot, go back to the map.
Everything either supports a claim in `claims.md` or goes.

## Introduction

Answer, in order (after [Jennifer Widom](https://cs.stanford.edu/people/widom/paper-writing.html)):
what is the problem; why it matters; why it is hard and where the obvious
approach fails; how this differs from earlier work; what we did and found,
including limits. End with a short contribution list, each item pointing to the
section that backs it. The contribution should be clear early, by page 3 at the
latest.

## Sections

- **Abstract:** context, gap, contribution, one or two concrete results with
  their uncertainty ([Lipton's heuristics](https://www.approximatelycorrect.com/2018/01/29/heuristics-technical-scientific-writing-machine-learning-perspective/)).
- **Related work:** organised by idea, not one paper per sentence; say fairly what
  each does and how this differs.
- **Method:** enough to reimplement; notation defined once; why each choice.
- **Experiments:** open with the questions they answer. For each: setup, result,
  what it shows and does not. Equal tuning for baselines, variation across seeds,
  ablations for every claimed ingredient.
- **Limitations:** real ones, including what reviewers found.
- **Nature or Science style:** result-first and for non-specialists, methods at
  the end.

## Sentences, figures and tables

- Short sentences; no vacuous intensifiers; mark opinion as opinion; no "novel"
  or "state of the art" that a table does not show.
- Each caption states the takeaway and what the error bars are.
- Figures are SVG, readable in greyscale and at print size.
- Result numbers are tokens, so text and tables cannot drift.

## The source format

Pandoc Markdown, built by `build_paper.py`:

- `# Title`, then the readout block ([readout.md](readout.md)), authors, `## Abstract`, numbered sections,
  `## References` followed by `::: {#refs}` and `:::`, then any appendix.
- Citations `[@key]` from `refs.bib`; math `$x$` and `$$...$$`.
- A result is `{{res:main.accuracy}}`, from `results/main.json`:
  `{"accuracy": {"value": 0.9783, "format": "{:.1%}"}}`.
- A figure or table is defined by `{{def:fig:name}}` in its caption and referred
  to as `Figure {{fig:name}}` (`tab`, `eq` likewise). Numbers are filled in order.
- Figures use experiment-report's `<picture>` markup, so they follow the theme:

```markdown
<picture>
  <source media="(prefers-color-scheme: light)" srcset="figures/gain-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="figures/gain-dark.svg">
  <img alt="Accuracy gain of each method with its interval" src="figures/gain-dark.svg">
</picture>

**Figure {{def:fig:gain}}.** What the figure shows, and what the bars are.
```
