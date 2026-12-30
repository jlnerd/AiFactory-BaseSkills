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

Default recommended target venue in questioning rounds (re-read live pages at
charting, since policies evolve).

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

