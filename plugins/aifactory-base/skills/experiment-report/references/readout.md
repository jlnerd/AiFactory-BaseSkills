# The report's readout

Every report gets a spoken version, playable from the top, unless the user says
not to: the report's own words read by one narrator, not a conversation about it.
Make it with the plugin's `text-to-speech` skill
([../../text-to-speech/SKILL.md](../../text-to-speech/SKILL.md)).

A podcast is not the default and does not replace the readout on your own
judgment. Make one (with the `podcast` skill) only when the user asks for a
podcast or a conversation.

## Record it

- **When:** after review and every fix. If the report changes later, record again.
- **Voice:** the local engine. A cloud engine sends the text to that service:
  only if the user asks, never for confidential results without their say-so.

Run from the repository's root, with `--paper` so the byline, citation marks,
references and the player block are not read:

```bash
uv run <tts>/scripts/tts.py --audio <report dir>/readout --paper pending <report dir>/report.md
uv run <tts>/scripts/tts.py --audio <report dir>/readout --paper show <report dir>/report.md
uv run <tts>/scripts/tts.py --audio <report dir>/readout --paper render <report dir>/report.md
```

Write what `pending` asks for: two or three sentences for each figure, table,
equation and code block, giving the point. Claim nothing it does not show. Read
the `show` output once.

Copy the MP3 and transcript that `render` wrote under `readout/out/` to
`<report dir>/readout/report.mp3` and `report.txt`. When the report is committed,
commit them and the notes with it, or the link at the top is dead. Say how large
the MP3 is. When the report is published on a site, keep the recording off the
main branch and publish it with the site, as `text-to-speech` step 5 says.

## Put it at the top

Directly under the H1, before everything else, with the blank lines shown:

```markdown
<div class="readout">

<audio controls preload="metadata" src="readout/report.mp3"></audio>

🎧 [Listen to the {{minutes}}-minute readout](readout/report.mp3) · [transcript](readout/report.txt). Synthetic voice.

</div>
```

Use the real length the renderer printed. The HTML export inlines the audio and
plays it anywhere. In the Markdown file, viewers that remove `<audio>` still show
the link; do not promise a player on GitHub.

## When it cannot be made

It needs `uv`, `ffmpeg` and, on first run, a model download of about 350 MB from
GitHub releases. If it cannot run (and you cannot unblock it), put this under the
H1 instead and tell the user:

```markdown
**Readout:** not generated (<reason>).
```
