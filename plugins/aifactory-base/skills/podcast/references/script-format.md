# Script format

One plain-text file. The renderer refuses anything it would otherwise read aloud by mistake.

```
---
title: How the render farm works
speakers: Alex=af_heart, Sam=am_michael
pronounce: VCSEL=vixel, nginx=engine x
---
<!-- Comments are ignored. -->

## Why it exists
Alex: Picture a queue of ten thousand frames and one very tired workstation.
Sam: I have been that workstation.

## How a job flows
Alex: So a job gets split before anything renders.
```

- `speakers` is required: `Name=voice` pairs. Leave off `=voice` for the engine's default.
  One name makes a narrated episode, three or four make a panel.
- `## Heading` starts a chapter. Chapters appear in podcast players and the transcript.
- Every other line is one turn, `Name: words`, on a single line.
- `pronounce` respells words for the voice only; the transcript keeps the original. Matching is
  whole-word and case-sensitive.
- Not allowed in a turn: URLs, Markdown, `[stage directions]`, XML or SSML tags.

## Voices

Kokoro (local, default): the first letter is the language, the second the gender. `af_heart` is
American female, `am_michael` American male, `bf_emma` and `bm_george` British. `e` Spanish, `f`
French, `h` Hindi, `i` Italian, `p` Brazilian Portuguese. Both hosts should share a language.
`uv run podcast.py voices` lists all of them.

OpenAI takes voice names (`nova`, `onyx`). ElevenLabs takes voice IDs, not names.
