---
name: html-presentation
description: Make a polished, narrated HTML slide presentation with recorded demo clips, presenter notes, a Play button that walks the slides, and an optional narrated MP4, styled by a design template the repository keeps, and publishable to GitHub Pages docs. Offers four story arcs (claim and proof, keynote reveal, answer first, live problem). Use when the user says /html-presentation, asks for a presentation, slide deck, talk, keynote or demo walkthrough in HTML or as a narrated video about their code, project or results. Not for PowerPoint files or audio-only episodes (use podcast).
argument-hint: "[topic, files or repository] [audience, length, goal]"
---

# HTML presentation

One source file (`deck.html`: slides plus presenter notes) becomes a web deck, a narrated Play
mode and an MP4. `<skill>` below is this skill's directory.

Request: `$ARGUMENTS`

## 1. Design template

Read `.claude/presentation/template.json` from the repository root. **If it is missing, run the
interview in [interview.md](references/interview.md) before anything else.** The look is the
user's choice: never write a template on your own. If no one can answer (an unattended session),
stop and say the interview is needed.

## 2. Brief and arc

Settle the audience, what they should **do** afterwards, the length and the sources. Take what the
request and the template give; ask only for what is missing and changes the talk.

Pick the arc with [arcs.md](references/arcs.md), which has one file per arc:

| The viewer should | Arc |
|---|---|
| believe a result (default) | [claim-and-proof](references/arc-claim-and-proof.md) |
| get excited | [reveal](references/arc-reveal.md) |
| decide something | [answer-first](references/arc-answer-first.md) |
| use the tool | [live-problem](references/arc-live-problem.md) |

## 3. Outline, then approval

Write the one sentence the audience should remember, then one headline per slide, following the
arc. Show the user the arc, why you chose it, and the headlines with a planned length. Build only
after they approve or edit it. (Unattended: proceed, and put the outline in your report.)

## 4. Write

Work in `presentations/<slug>/` at the repository root: `deck.html`, `media/`, and the demo step
scripts. Format and slide layouts: [authoring.md](references/authoring.md). Recording demos and
voicing notes: [media.md](references/media.md).

Every fact, number, chart and clip must come from the sources. No invented results, no mocked
screens presented as real. No secrets or private data in slides, notes or recordings.

### Detailed (minimally lossy) mode

When building a full walkthrough of a paper, report, or chapter without duplicating its text,
pronunciations, or figures, point `deck-meta` at the canonical source and optional `cast.yml`:

```json
{"mode": "detailed", "source": "../../papers/<slug>/paper/readout/paper.md", "cast": "../../papers/<slug>/paper/readout/cast.yml"}
```

- Bind slides with `data-source-section="2.1"` (comma-separated selectors allowed). `build.py` and
  `narrate.py` pull the cleaned prose directly at build time and print a coverage report (% of
  sections/words covered, unmapped sections, duplicate bindings), skipping `References`,
  `Bibliography`, `Works Cited`, `How to Cite`, and `Sources` by default (`skip_sections` overrides).
- Voice and `pronounce` merge in order: `template.json` defaults → `cast.yml` → `deck-meta`.
- Extra slides may either append `<aside class="notes">` bridge narration to a bound section (or
  stand alone), or use `data-visual-only="true" data-hold="8"` for a silent visual swap.
- Reference canonical repo figures directly with relative paths (`../../papers/<slug>/paper/figures/fig1.svg`);
  keep only new deck-only visuals inside `presentations/<slug>/media/`.
- For long readouts on CPU, run `narrate.py --slides 1-4` (etc.) in batches; `narration.json`
  checkpoints after each slide so timeouts or restarts never lose completed MP3s.
- When publishing to GitHub Pages, verify the built output path (`--out docs/public/presentations/<slug>`
  if `template.json` sets `publish.path` to `"presentations/"`), and push all generated
  `media/*.mp3` and `media/*.svg` files to `gh-pages` even if `.gitignore` excludes MP3s on `main`.
- Built-in player controls include a persistent playback speed selector (`0.75×`–`2×`,
  `preservesPitch = true`, saved in `localStorage` under `deck-speed`).
- `build.py` runs a static slide-markup check warning on any CSS class not defined in `deck.css`.

## 5. Build and check

```bash
uv run  <skill>/scripts/narrate.py presentations/<slug>
python3 <skill>/scripts/build.py   presentations/<slug>
node    <skill>/scripts/check_deck.cjs <output folder> --play --sheet /tmp/sheet.png
```

Fix every line the check prints, then **look at the contact sheet yourself**: a passing check does
not mean a slide reads well. `--play` runs in real time. A deck with light and dark themes is checked
in both and writes a second sheet, `sheet-light.png`; look at both.

In a repository with a VitePress docs site the deck takes the site's colours and light/dark setting,
with a theme button; the build prints which colours it used.

Video, when asked for:

```bash
node <skill>/scripts/export_video.cjs <output folder> presentations/<slug>/<slug>.mp4   # --theme light|dark
```

The video takes the theme the deck starts in, and is dark when the deck follows the system.

Needs `ffmpeg`, Node with Playwright and Chromium, and [uv](https://docs.astral.sh/uv/).

## 6. Deliver and publish

Give the user the deck and, if made, the MP4 and `.srt`. For a private page or a file to send,
build with `--single`. Publishing to the repository's Pages site: follow
[publishing.md](references/publishing.md). **A Pages site is usually public even when the
repository is private**, so never set `publish.public_ok` without the user saying yes. The one
standing exception is the presentation of a paper on that site: it is always published with the paper
and linked at its top ([the rule](../academic-paper/references/presentation.md)).

Report the arc, the length, what you could not verify, and that you cannot hear the narration:
name the words worth a listen.
