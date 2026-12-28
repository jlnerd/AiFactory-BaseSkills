# Writing guide

## Contents
- Shape of the argument
- Section by section
- Claims and wording
- Markdown and theming

## Shape of the argument

A reader should get the answer from the title, Summary and Figure 1 alone.
Order: question, what was done, what happened, why it might be so, how far to
trust it. Put bulk (per-run tables, configs) in the appendix or `data/`.

Match length to stakes. A quick internal ablation can be two screens; keep every
template section, but a section may be two sentences. Do not pad.

## Section by section

| Section | Good | Common failure |
|---|---|---|
| Title | "Model B beats A on X by 2 points, within budget N" | "Experiment results" |
| Summary | Numbers with intervals, and the main caveat | Method narrative with no result |
| Question | A claim that could turn out false | "Explore model performance" |
| Data | Enough to rebuild the split | Dataset name only |
| Baselines | Tuned as hard as the proposed method | Defaults for the baseline, a sweep for yours |
| Protocol | What varies, what is fixed, n | "Averaged over several runs" |
| Results | Effect size first, then uncertainty | Bold the biggest number |
| Analysis | Ablation isolates the cause | Story fitted after the fact |
| Limitations | "Only one dataset, so no claim about others" | "More work is needed" |
| Reproducibility | Commands that run from a clean checkout | "Code available on request" |

## Claims and wording

These follow Lipton and Steinhardt's four trends (see standards.md).

- Separate explanation from speculation: "because" needs a test; otherwise write
  "one possible reason, not tested, is".
- Say where a gain comes from. If two things changed (model and tuning), either
  separate them with an ablation or say you cannot.
- Use mathematics only where it removes ambiguity. Define every symbol.
- Define terms once and keep them. No "understands" or "reasons" for a score.
- "Significant" only with a test or interval. "State of the art" only with a
  current, cited comparison under the same protocol.
- "No difference found" is not "equivalent": give the interval and what size of
  effect it still allows.
- Give units, direction ("higher is better") and denominators. Report more
  decimals only if the interval supports them.
- Active voice, past tense for what was done. One idea per paragraph.
- Cite only sources you have opened. Give a link.

## Markdown and theming

- One H1, numbered H2 sections, no skipped levels.
- The podcast player and link sit directly under the H1 (see podcast.md).
- Captions start `**Figure N.**` or `**Table N.**`; refer to each from the text.
  Table captions go above, figure captions below.
- Theme-aware figures use `<picture>` with a light `<source>`, a dark `<source>`
  and a dark `<img>` fallback (`figures.picture_snippet` writes it), so dark is
  what viewers without theme support see.
- The HTML export takes the docs site's colours and light/dark setting (else
  black or white, following the system), with a light/dark button; figures
  enlarge on a tap. On GitHub
  the page background follows the reader's GitHub theme; a Markdown file cannot
  change it.
- Plain Markdown text and tables follow the viewer's theme already. Do not
  hard-code colours.
- Pipeline diagrams may use a `mermaid` block. Do not set a `theme` in it: a
  fixed theme stops Mermaid following the reader's light or dark setting.
- Math in `$...$` renders on GitHub but not in `render_html.py`; keep it light
  if you export to HTML.
