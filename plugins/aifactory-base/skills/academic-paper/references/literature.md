# Research rounds

## Contents
- Search so it can be repeated
- Read before citing
- Attack the novelty
- Outputs
- Services

## Search so it can be repeated

Borrow the discipline of a systematic review (PRISMA 2020 reports records found,
screened, excluded with reasons, and included). In `literature/search-log.md`
record every query, where it ran (arXiv, OpenAlex, Semantic Scholar, the venue's
proceedings, the web), the date, how many results were screened and what was
kept or dropped and why. Follow references backwards and citations forwards from
the closest papers. Include recent preprints and mark them as preprints.

## Read before citing

For each key paper write `literature/<key>.md`: claim, method, data, main numbers
with the table or page they come from, limitations, and how it differs from our
plan. Say when only the abstract could be read; do not cite it for details.

Take BibTeX from the publisher, DBLP, Crossref or arXiv, not from memory, then run
`check_citations.py` as entries are added, not at the end. A preprint that has
since been published is cited in its published form.

## Attack the novelty

Give agents the contribution sentence and ask them to defeat it: the same idea
under other names, older work in neighbouring fields, concurrent preprints,
theses, workshop papers. Each returns the closest matches and a verdict: done
already, partly done (say which part), or not found after these searches. "Not
found" is not "first": the paper says "to our knowledge" at most.

## Outputs

Each round ends with: what changed in the plan, open risks, the baselines and
datasets now required, and whether another round is needed.

## Services

`https://api.crossref.org/works/{doi}`,
`https://export.arxiv.org/api/query?id_list=<id>` (leave 3 seconds between calls:
[manual](https://info.arxiv.org/help/api/user-manual.html)) and
`https://api.openalex.org/works?search=<words>`. Cache results and back off on
HTTP 429. Do not put a personal email address in requests unless the user asks.
