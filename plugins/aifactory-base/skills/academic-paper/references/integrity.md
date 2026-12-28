# Integrity

An agent loop that must satisfy reviewers will find shortcuts unless they are
ruled out. These are the reasons behind the rules in SKILL.md.

## Invented and wrong citations

Language models fabricate references. [Walters and Wilder (2023)](https://doi.org/10.1038/s41598-023-41032-5)
found 55% of GPT-3.5 and 18% of GPT-4 citations fabricated in literature reviews
they generated, and preprints report that some reach accepted papers. So: take
BibTeX from a source of record, run `check_citations.py`, and have the auditor
open each cited work. The checker proves a work exists, not that it says what the
sentence says.

## Fitting the results to the reviewers

Watch for: tuning or choosing seeds on the test set; adding runs until a
comparison becomes significant; dropping datasets or baselines that lose;
rewriting the hypothesis after seeing results; weak baseline tuning; softening a
limitation until it disappears. The auditor compares `protocol.md` with what was
run and every change must be in its table.

## Authorship, disclosure and confidentiality

[ICMJE](https://www.icmje.org/recommendations/browse/artificial-intelligence/ai-use-by-authors.html)
says AI tools cannot be authors, authors must disclose how they used them and
remain responsible for all of it. Venues differ; follow theirs. Draft the
disclosure truthfully: which parts agents did (literature, code, experiments,
analysis, writing, simulated review) and what a person checked. Leave "what a
person checked" for the user to fill in; do not claim it for them.

Unpublished work stays private: no public issues, gists, or third-party services
given the text. Cloud voices for the readout send the script out: only on request.
