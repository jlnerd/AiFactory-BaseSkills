# Research rounds

## Contents
- Search so it can be repeated
- Read before citing
- Attack the novelty
- Outputs
- Services

## Search so it can be repeated

Borrow the discipline of a systematic review (PRISMA 2020 reports records found,
screened, excluded with reasons, and included). Search **both**:

1. **Broad scholarly indexes** (`OpenAlex`, `Crossref`, `Semantic Scholar`, and
   the target venue's proceedings), which aggregate most DOI-bearing preprints
   (including `TechRxiv`, `Preprints.org`, `ChemRxiv`, `SSRN`, `Research Square`,
   `EarthArXiv`, and `OSF Preprints`).
2. **Direct searches on topic-relevant open-access preprint platforms**—at a
   minimum `arXiv` and whichever specialty or no-endorsement servers fit the
   topic (`Zenodo`, `OSF Preprints`, `HAL`, `Cryptology ePrint Archive`,
   `bioRxiv`/`medRxiv`, `ChemRxiv`, `engrXiv`, `TechRxiv`, `Preprints.org`,
   `SSRN`, `RePEc`/`MPRA`)—because aggregators lag on new postings and omit
   some non-DOI archives (such as IACR ePrint).

In `literature/search-log.md` record every query, where it ran, the date, how
many results were screened, what was kept or dropped and why, **and every
preprint platform searched or explicitly skipped with a one-line reason**.
Follow references backwards and citations forwards from the closest papers.
Include recent preprints, mark them as preprints, and treat unmoderated archives
(e.g., `viXra`) as unverified leads only—never as sole evidence for a claim.

## Read before citing

For each key paper write `literature/<key>.md`: claim, method, data, main numbers
with the table or page they come from, limitations, and how it differs from our
plan. Say when only the abstract could be read; do not cite it for details.

Take BibTeX from the publisher, DBLP, Crossref, DataCite, HAL (`wt=bibtex`),
IACR ePrint, or arXiv—not from memory—then run `check_citations.py` as entries
are added, not at the end. Include the `doi` when the preprint has one (or
`eprint`/`url` for arXiv, HAL, and IACR ePrint). A preprint that has since been
published is cited in its published form.

## Attack the novelty

Give agents the contribution sentence and ask them to defeat it: the same idea
under other names, older work in neighbouring fields, concurrent preprints
across both arXiv and the relevant open-access preprint servers above, theses,
and workshop papers. Each returns the closest matches and a verdict: done
already, partly done (say which part), or not found after these searches. "Not
found" is not "first": the paper says "to our knowledge" at most.

## Outputs

Each round ends with: what changed in the plan, open risks, the baselines and
datasets now required, and whether another round is needed.

## Services

Verified public endpoints (cache results, back off on HTTP 429, and do not put
a personal email address in requests unless the user asks):

- **Crossref:** `https://api.crossref.org/works/{doi}` (covers `TechRxiv`
  versioned DOIs like `10.36227/.../v1`, `Preprints.org`, `ChemRxiv`, `SSRN`,
  `OSF Preprints`, and most journals).
- **DataCite:** `https://api.datacite.org/dois/{doi}` (covers `Zenodo`
  `10.5281/zenodo.*`, OSF project/registration DOIs, and other DataCite
  repositories).
- **OpenAlex:** `https://api.openalex.org/works?search=<words>` (broad
  aggregator across journals and DOI-bearing preprints).
- **arXiv:** `https://export.arxiv.org/api/query?id_list=<id>` or
  `search_query=all:<words>` (leave **3 seconds** between calls:
  [manual](https://info.arxiv.org/help/api/user-manual.html)).
- **Zenodo:** `https://zenodo.org/api/records?q=<words>&size=<n>` (REST API for
  preprints, datasets, code, and software releases; OAI-PMH also available).
- **OSF Preprints:**
  `https://api.osf.io/v2/preprints/?filter[title]=<words>&page[size]=<n>`
  (filter by `filter[provider]=socarxiv` etc. for OSF-hosted servers).
- **HAL:**
  `https://api.archives-ouvertes.fr/search/?q=<words>&wt=json&fl=halId_s,title_s,authFullName_s,producedDateY_i,doiId_s`
  (change `wt=bibtex` to export BibTeX directly; lookup by ID with
  `q=halId_s:hal-...`).
- **bioRxiv / medRxiv (openRxiv):**
  `https://api.biorxiv.org/details/<server>/<YYYY-MM-DD>/<YYYY-MM-DD>/<cursor>`
  (date-range browsing with optional `?category=<cat>`, or single-DOI lookup
  `.../details/<server>/<doi>/na/json`; no keyword search endpoint—pair with
  OpenAlex/web).
- **Web-search-only / restricted APIs:** `Cryptology ePrint Archive`
  (`https://eprint.iacr.org/search.html`; single-record HTML pages at
  `https://eprint.iacr.org/<YYYY>/<NNNN>` carry `citation_*` meta tags),
  `SSRN` (internal API returns HTTP 403—search via OpenAlex, Crossref, or web),
  `TechRxiv`, `Preprints.org`, `engrXiv`, `ChemRxiv`, `EarthArXiv`,
  `Research Square`, and `RePEc`/`MPRA` (query via web search `site:<domain>`
  and Crossref/OpenAlex).

