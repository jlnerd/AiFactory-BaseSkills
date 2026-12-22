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
- Figures are vector where possible, readable in greyscale and at print size.
- Result numbers come from `results.tex` macros, so text and tables cannot drift:

```latex
\input{results}
Accuracy rose to \resMainAccuracy{} from \resMainBaseline{}.
```

A result file `results/main.json` defines them:

```json
{"accuracy": {"value": 0.9783, "format": "{:.1%}"},
 "baseline": {"value": 0.97, "format": "{:.1%}"}}
```
