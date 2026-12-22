# The report's podcast

Every report gets a short two-host episode, playable from the top, unless the
user says not to. Make it with the plugin's `podcast` skill
([../../podcast/SKILL.md](../../podcast/SKILL.md)): follow its steps, with these
settings.

## Contents
- Settings
- What the hosts cover
- Put it at the top
- When it cannot be made

## Settings

- **When:** after review and every fix. Audio made from a draft repeats the
  draft's mistakes. If the report changes later, redo the episode.
- **Source:** the final report only. No new claims, numbers or explanations.
- **Length:** 2 to 5 minutes, unless asked otherwise. Do not pad a small study.
- **Where:** `<report dir>/podcast/episode.md` (not `podcasts/`), rendered with
  `uv run <podcast skill>/scripts/podcast.py render <report dir>/podcast/episode.md`.
- **Voice:** the local engine. A cloud engine sends the script to that service:
  only if the user asks, never for confidential results without their say-so.
- **Committing:** this replaces the podcast skill's "not committed" default. When
  the report is committed, commit `episode.md`, `episode.mp3` and the transcript
  with it, or the link at the top is dead. Say how large the MP3 is. The `.turns`
  cache ignores itself.

## What the hosts cover

The question, the answer with its uncertainty, the two or three caveats that
could change the decision, and what to do next. Say what was tested only
afterwards. Round numbers for the ear, but never round a result into a stronger
one ("no clear difference" is not "no difference"). Reread the script line by
line against the report before rendering.

## Put it at the top

Directly under the H1, before everything else:

```markdown
<audio controls preload="metadata" src="podcast/episode.mp3"></audio>

🎧 [Listen to the {{minutes}}-minute podcast](podcast/episode.mp3) · [transcript](podcast/episode.transcript.md). AI-generated voices.
```

Use the real length the renderer printed. The HTML export inlines the audio and
plays it anywhere. In the Markdown file, viewers that remove `<audio>` still show
the link; do not promise a player on GitHub.

## When it cannot be made

`podcast.py` needs `uv`, `ffmpeg` and, on first run, a model download of about
350 MB from GitHub releases. If it cannot run (and you cannot unblock it), put
this under the H1 instead and tell the user:

```markdown
**Podcast:** not generated (<reason>).
```
