# Section Guide

What each part of a white paper must do, then prose style. Read the parts you are about to write. The examples illustrate form only; never reuse their claims or numbers.

## Contents

- [Title and Description](#title-and-description)
- [Abstract](#abstract)
- [Introduction](#introduction)
- [Background](#background)
- [Approach](#approach)
- [Results](#results)
- [Discussion](#discussion)
- [Recommendations](#recommendations)
- [Conclusion](#conclusion)
- [References and How to Cite](#references-and-how-to-cite)
- [Prose Style](#prose-style)
- [Tells of Generic Writing](#tells-of-generic-writing)

## Title and Description

The title names the claim or the question, not just the topic, so a reader scanning the papers list knows what they would learn.

- Topic only: "Thoughts on Feature Stores"
- Claim: "Training–Serving Skew Is a Code Problem, Not a Data Problem"
- Question: "When Does Retrieval Beat Fine-Tuning?"

Keep it under about ten words. The frontmatter `description` is the finding in one sentence of at most about 160 characters; it appears on the papers card and in link previews.

## Abstract

150–250 words. Most readers stop here, so it must stand alone. Make five moves, one or two sentences each:

1. **Problem**: what is broken or unknown, in concrete terms.
2. **Stakes**: why it matters, and to whom.
3. **Approach**: what this paper does (measures, builds, compares, or argues).
4. **Result**: the main finding, with its number if there is one.
5. **Implication**: what the reader should do or believe differently.

No citations, no undefined acronyms, and no "this paper will discuss". Write it last.

The Abstract is the paper's only summary. Someone who reads only this should know the argument and the recommendation. Don't add an Executive Summary: it says the same things again, and the reader notices.

## Introduction

Open with the problem in concrete terms: a cost, a failure, or a decision the reader faces. Don't open with history ("Since the dawn of machine learning…") or a dictionary definition.

By the end of the second or third paragraph the reader should have:

- the problem and who has it,
- the thesis, stated plainly ("This paper argues that…" or "I'll show that…" is fine),
- the scope: what the paper covers and what it deliberately leaves out.

A one-sentence roadmap is optional; it helps in papers over about 3,000 words.

## Background

Only what the reader needs to follow the argument. Calibrate to the reader in the brief: experts need prior work positioned, not fundamentals explained.

- Define each term once, then use it consistently.
- Describe prior work fairly, including where it is right. A strawman makes the paper look weaker, not stronger.
- Cite as you go.
- If this section grows longer than the Approach, it is doing too much: cut, or link instead.

## Approach

The method, framework, or argument at the center of the paper. Give each component its own `###` with an informative heading ("Version the Transformation, Not Just the Data") rather than a label ("Component 2").

For each design choice, say why: which alternatives existed and why this one won. That reasoning is what readers can transfer to their own situation, and it is where first-hand experience shows.

Include enough detail that a practitioner could apply it: inputs, steps, the parameters that matter, and what they would change for a different setting. A diagram usually earns its place here.

## Results

Evidence that the approach works or that the argument holds.

- **Lead with the finding, then the number**: "Caching removed most of the tail: p99 fell from X to Y ms (Table 1)."
- **Give the setup** so the number means something: the data, baseline, metric, and how and for how long it was measured.
- **Show variance or uncertainty** where it exists: ranges, repeated runs, sample sizes.
- **Separate sources**: make clear which results are the author's own measurements and which are cited figures.
- **Include what didn't work**, or where the gains were small. Readers trust a paper that shows its misses.
- Use a table for multi-metric comparisons and a figure when the shape of the data is the point.

If the author hasn't supplied results yet, build the table with labeled placeholders so the structure is ready for real numbers.

## Discussion

This is where the paper earns trust. Cover:

- **Interpretation**: what the results mean, and what they don't.
- **Trade-offs**: what the approach costs in complexity, money, people, or latency.
- **When not to use it**: the conditions under which the conclusion flips.
- **Limitations and threats to validity**: a small sample, one system, one workload, confounders.
- **The strongest objection**, stated as its best advocate would put it, then answered or conceded.

## Recommendations

Numbered, imperative, and specific. Each recommendation says who should do what, follows from evidence earlier in the paper, and is ordered by impact or by sequence.

- Weak: "Consider improving monitoring."
- Strong: "Alert on the gap between training and serving feature distributions, not on each distribution alone. Start with the five most important features."

End with a "start here" step a reader could take this week.

## Conclusion

One or two paragraphs that restate the thesis in light of the evidence and name the open questions or next steps. No new evidence, and no "In conclusion".

## References and How to Cite

- A numbered list in order of first citation, in the form `1. Author(s). "Title." *Venue*, Year. [Link](https://…)`. For a web page, the venue is the site or organization.
- Every entry is cited in the text, and every citation has an entry.
- Prefer primary sources (the paper, the official documentation) over summaries of them. Mark preprints clearly as preprints, and cite the published version when one exists.
- How to Cite: use the host repository's author format and public URL (for example, `Last, F. (YYYY). *Title*. https://<site>/white-papers/<slug>`), where a paper in a series has the slug `<series>/<name>`.

## Prose Style

- **Lead with the point.** The first sentence of each paragraph states its claim and the rest supports it. A reader skimming first sentences should get the argument.
- **Be concrete.** Prefer a number, a named public tool, or a specific example to an abstraction. "Faster" becomes "p95 latency fell from 120 ms to 75 ms".
- **Compare to something.** "Improved accuracy" means nothing without a baseline.
- **Calibrate claims to evidence.** State well-supported findings plainly; hedge where evidence is thin, and say why. Hedging everything reads as unsure, and hedging nothing reads as overselling.
- **Define acronyms** on first use, unless defining them would patronize the reader (API, GPU).
- **One term per concept.** Don't alternate "feature store", "feature platform", and "feature service" for one thing; readers assume different words mean different things.
- **Active voice and specific verbs.** "The pipeline recomputes features nightly", not "Features are recomputed by the pipeline on a nightly basis".
- **Short paragraphs, varied sentences.** Three to five sentences per paragraph is a good default for reading on a screen.
- **Plain words.** Use, not utilize; help, not facilitate; because, not due to the fact that.
- **No em dashes** (default house style; defer to the host repository's `CLAUDE.md` if it specifies otherwise). Use a colon, a comma, parentheses, or two sentences.

## Tells of Generic Writing

These patterns make a paper read as filler, or as machine-written. Cut them on sight.

- Hype: revolutionary, game-changing, cutting-edge, seamless, best-in-class, unlock, supercharge, paradigm shift.
- Throat-clearing: "In today's fast-paced world", "It is important to note that", "It goes without saying".
- Inflated verbs: delve, leverage, harness, navigate (the complexities of), underscore.
- Hollow intensifiers: very, truly, incredibly, crucial, vital, pivotal.
- Reflexive triplets: three adjectives or three examples where one precise one would do.
- "Not just X, but Y" constructions, and rhetorical questions used as transitions.
- Sections that each end with a one-line summary of themselves.
- Bullet lists where the reasoning between the items is the point.
- Symmetry for its own sake: every section the same length, with the same number of subsections.

The checker flags some of these words. The structural patterns need a careful read.
