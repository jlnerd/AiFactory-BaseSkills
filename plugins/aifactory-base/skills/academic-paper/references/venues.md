# Venues: a snapshot to start from

Read on 2026-12-22. **Re-read the venue's current instructions at charting** and
write the limits you find into `protocol.md`. The 2026 cycles below have closed.

The venue guides content, structure and length. The skill ships HTML; a venue's
required template matters only when the user submits (convert then). For a page
limit, set `--word-limit` from it (roughly 600 words a page with figures is a
working estimate, not a rule of any venue).

| Venue | Body limit at submission | Review | Template |
| --- | --- | --- | --- |
| [NeurIPS 2026](https://neurips.cc/Conferences/2026/MainTrackHandbook) | 9 pages with figures and tables; references, appendices and the mandatory checklist extra | double-blind | [zip](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip) |
| [ICML 2026](https://icml.cc/Conferences/2026/AuthorInstructions) | 8 pages; references and appendices extra | double-blind | [zip](https://media.icml.cc/Conferences/ICML2026/Styles/icml2026.zip) |
| [ICLR 2026](https://iclr.cc/Conferences/2026/AuthorGuide) | 9 pages; references extra | double-blind | [zip](https://github.com/ICLR/Master-Template/raw/master/iclr2026.zip) |

- NeurIPS order: paper, references, appendices, checklist. Code and data go in a
  separate anonymized zip. Hallucinated citations breach its code of conduct.
- NeurIPS and ICLR require describing LLM or agent use where it is a significant
  part of the method, ideation or writing; neither allows an AI author. With this
  skill it is significant: disclose it.
- [Reviewer guidelines](https://neurips.cc/Conferences/2026/ReviewerGuidelines)
  judge quality, clarity, significance and originality. The page did not list the
  score scales; take them from the venue's current form.

## Journals (weakly sourced: their pages could not be opened)

- **Nature:** search summaries of the
  [formatting guide](https://www.nature.com/nature/authors/gta) give a summary
  paragraph of about 200 words ("Here we show ...") and about 2,500 words for six
  pages with four display items; Methods, data and code availability separate.
- **Science:** no limits retrieved. A search summary says AAAS permits disclosed
  AI-assisted text, bars AI authorship and restricts AI-generated images.

Have the user confirm a journal's limits and AI policy before writing. Journals
also want a cover letter and data deposition; ask what the user will provide.

## arXiv (read 2026-12-30)

One of the default preprint candidates during charting alongside the servers below
(re-read live pages at charting, since policies evolve).

- **Formats:** `(La)TeX` preferred over `PDF` or `HTML` (default TeX Live 2025:
  `biblatex 3.20`, `Biber 2.20`, `.bbl` format 3.3 only; use
  `\includegraphics[alt={...}]{...}` for LaTeXML HTML). Metadata abstract cap:
  **1,920 characters, ASCII only**. Images >34 MP warn (from Feb 2026).
- **Reviews & categories:** Check category-specific policies before
  cross-listing. Effective Oct 31, 2025, arXiv **CS** (including `cs.IT`)
  requires review/survey and position papers to have completed peer review at a
  journal or conference (`blog.arxiv.org/2025/10/31/...`). `q-bio` (`q-bio.MN`,
  `q-bio.OT`, `q-bio.CB`) has no blanket ban as of 2026-12-30, though original
  synthesis is required and arXiv warns other categories may tighten similarly.
- **Endorsement:** Effective Jan 21, 2026
  (`blog.arxiv.org/2026/01/21/...`), institutional email alone no longer
  qualifies new authors. Unaffiliated authors can list `"Independent"` /
  `Independent Researcher` and need a personal 6-character endorsement code from
  an established endorser in the target domain.
- **Generative AI policy:** (`info.arxiv.org/help/moderation/index.html`,
  `prep.html`) Authors must report significant use of text-to-text generative AI
  consistent with methodology standards; AI tools cannot be authors, and human
  authors take full responsibility for all contents. Surface any conflict with a
  repository's no-AI-callouts rule during the questioning round.
- **Licenses:** `CC BY 4.0`, `CC BY-SA 4.0`, `CC BY-NC-SA 4.0`,
  `CC BY-NC-ND 4.0`, `arXiv.org non-exclusive 1.0`, or `CC0` (metadata is `CC0 1.0`).

## Preprint servers (snapshot read 2027-01-02)

When charting an empirical or research-review paper, **recommend the best-fit
preprint server dynamically** based on domain, paper type (original research vs.
review/survey), and whether the author has an arXiv endorsement—do not assume
arXiv automatically. Present the top candidates side by side with the trade-offs
below so the user chooses explicitly (or chooses a conference/journal or
docs-only). Re-read the chosen server's live submission and AI policies before
drafting; policies shift quickly.

### Broad STEM, CS & Engineering (no personal endorsement required)

| Server | Scope & host | ID / DOI & versioning | Screening & endorsement | AI policy & key notes |
| --- | --- | --- | --- | --- |
| [TechRxiv](https://www.techrxiv.org/) | CS, AI, robotics, EE, engineering (IEEE) | Crossref DOI (`10.36227/techrxiv.*`, versioned `/v1`); free | Moderator screening (plagiarism, scope, ethics); no endorsement | **Status (2027-01-02):** homepage notice says *submissions temporarily closed* for a platform transition (existing DOIs still resolve). Rejects content created by AI—check current policy before recommending. |
| [Zenodo](https://zenodo.org/) | All STEM & multidisciplinary; papers, datasets, code, weights (CERN / OpenAIRE) | DataCite DOI (`10.5281/zenodo.*`), versioned with concept DOI; free | Open deposit (curation against unsuitable content); no endorsement | **GenAI policy (2026-12-17):** allows disclosed AI-assisted work, code, figures, and verified literature summaries; bans prompt-only papers, AI-generated surveys without original human analysis, and AI authorship. Integrates with **public** GitHub repos (no DOI pre-reservation via GitHub integration). |
| [OSF Preprints](https://osf.io/preprints/) | Multidisciplinary & community-hosted servers (Center for Open Science) | Crossref DOI for preprints (project/registration DOIs use DataCite); versioned (`_vX`); free | Pre-moderation by community server; no endorsement | Pairs manuscripts with OSF projects, data, code, and preregistrations. Each community server sets its own AI and moderation rules—check the target server (see SocArXiv below). |
| [Preprints.org](https://www.preprints.org/) | Multidisciplinary (MDPI) | Crossref DOI (`10.20944/preprints*`; new DOI per version); CC BY 4.0; free | Editorial screening checklist (COPE-aligned); no endorsement | Supports public/private commenting. Permanent once posted (withdrawal only for misconduct or serious errors). Requires AI-use disclosure and human accountability. |
| [engrXiv](https://engrxiv.org/) | Engineering (independent OPS/PKP platform, Open Engineering) | Automatic DOI on submission; links to published DOI; free | Moderator screening before posting; no endorsement | No longer hosted on OSF. Permanent once posted (rare withdrawals). Explicit [AI policy](https://engrxiv.org/ai-policy) (adapted from SocArXiv): allows disclosed copy-editing/translation/pre-writing/analysis; bans verbatim LLM text, papers strictly about AI with limited engineering tie, and superficial synthesis/systemic reviews. |

### Specialty & Regional Archives

| Server | Scope & host | ID / DOI & versioning | Screening & endorsement | Key notes |
| --- | --- | --- | --- | --- |
| [Cryptology ePrint Archive](https://eprint.iacr.org/) | Cryptography & security (IACR) | Permanent `YYYY/NNNN` ID & URL (`eprint.iacr.org/YYYY/NNNN`); revised in place | Minimal scope/policy check; no endorsement | Community standard for crypto/security; links to subsequent published venues on the record page. |
| [HAL](https://hal.science/) | Multidisciplinary open archive (CNRS, France; widely used in Europe for CS, math, physics) | Persistent `hal-...` ID; links external DOIs, arXiv, ORCID, ROR | Moderation/validation before posting; no endorsement | Heavily indexed by Google Scholar; open JSON/XML-TEI/BibTeX search API. Accepts preprints, postprints, and theses. |
| [SSRN](https://www.ssrn.com/) | Social sciences, economics, quant finance, law, plus CS/AI working papers (Elsevier) | Crossref DOI (`10.2139/ssrn.*`); free | Basic screening; no endorsement | Broad reach in economics/finance/policy; proprietary (Elsevier). Internal API blocks automated requests (HTTP 403)—search via OpenAlex, Crossref, or the web. |
| [bioRxiv](https://www.biorxiv.org/) & [medRxiv](https://www.medrxiv.org/) | Life sciences & clinical/health sciences (nonprofit **openRxiv**) | Single DOI across versions (`10.64898` prefix from Dec 2025; earlier `10.1101` DOIs stay valid) | Pre-screening (incl. harm/clinical checks on medRxiv); no endorsement | Standard biology/health preprint servers. Public REST API (`api.biorxiv.org`); medRxiv papers carry a "not peer-reviewed / do not guide clinical practice" caution. |
| [ChemRxiv](https://chemrxiv.org/) | Chemistry & chemical biology (ACS, CCS, CSJ, GDCh, RSC) | Crossref DOI (`10.26434/chemrxiv.*`, versioned); CC BY 4.0 / CC BY-NC 4.0 / CC BY-NC-ND 4.0 | Moderator screening; no endorsement | English only. No clinical-practice content, standalone datasets, or already-accepted manuscripts. Auto-links published journal DOIs via Crossref. |
| [EarthArXiv](https://eartharxiv.org/) | Earth & planetary science (California Digital Library) | Automatic DOI; free | Volunteer moderator screening (~1 week typical); no endorsement | Independent of OSF; accepts preprints and postprints (with journal DOI). |
| [PsyArXiv](https://www.psyarxiv.org/) & [SocArXiv](https://osf.io/preprints/socarxiv) | Psychology (`10.31234` prefix) & social sciences (OSF-hosted) | DOI per server; free | Pre-moderation; no endorsement | SocArXiv enforces a strict AI policy and applies extra scrutiny to unaffiliated submissions; PsyArXiv has migrated/streamlined workflows while keeping its `10.31234` DOI prefix. |
| [Research Square](https://www.researchsquare.com/) | Multidisciplinary (commercial, Springer Nature affiliated) | Crossref DOI (`10.21203/rs.3.*`) | Screening checklist with badges; no endorsement | Integrated with Springer Nature *In Review* workflow; also accepts direct preprints. |
| [RePEc](https://ideas.repec.org/) / [MPRA](https://mpra.ub.uni-muenchen.de/) | Economics & finance working papers (decentralized index / LMU Munich) | RePEc handles & MPRA paper IDs (some with DOIs) | Archivist/moderator checks | RePEc indexes institutional working papers; MPRA accepts individual academic economics deposits without institutional affiliation. |

### Caution on unmoderated archives

Avoid recommending **unmoderated or minimal-gatekeeping archives** (such as
viXra) as a publication venue or treating records from them as credible
evidence: they lack basic scope/plagiarism screening, are poorly indexed, and can
harm a paper's reception. Always verify an unfamiliar preprint server's
moderation, DOI registration (Crossref or DataCite), and indexing before
recommending it—and check the target journal's preprint policy before posting
if a later journal submission is planned.
