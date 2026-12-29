# The paper's readout

Every paper, research reviews included, gets a spoken version: its own words read by one
narrator, not a conversation about it: never a podcast unless the user asks for one. It is made with
[`text-to-speech`](../../text-to-speech/SKILL.md). Make it after the last QA round, so it matches
the final paper, and redo it whenever the paper changes.

1. Write the Markdown to read, with result values and figure numbers filled in:

   ```bash
   python3 <skill>/scripts/build_paper.py paper/paper.md --results results \
       --narration paper/readout/paper.md --link-audio
   ```

   A review with no `results/` passes an empty folder.
2. Ask what needs your words, then write the notes: two or three sentences for each figure, table,
   equation and code block, giving the point. Open the figure before describing it, round numbers,
   and claim nothing it does not show.

   ```bash
   uv run <tts>/scripts/tts.py --audio paper/readout --paper pending paper/readout/paper.md
   uv run <tts>/scripts/tts.py --audio paper/readout --paper show paper/readout/paper.md
   uv run <tts>/scripts/tts.py --audio paper/readout --paper render paper/readout/paper.md
   ```

   Read the `show` output once: citations, the reference list and the byline should be gone, and
   any math should sound right. A fresh agent checks the notes against the paper.
3. Copy the MP3 and transcript from `paper/readout/out/` to `paper/readout/paper.mp3` and
   `paper.txt`. A paper has no published site, so commit them beside it, with the notes, and say
   how large the MP3 is (about half a megabyte a minute). When the paper is published on a site,
   keep the recording off the main branch and publish it with the site instead, as
   `text-to-speech` step 5 says.
4. Put the player directly under the title of `paper.md`, with a blank line after the opening tag
   and before the closing one. The wrapper keeps it out of the readout and the PDF:

   ```markdown
   <div class="readout">

   <audio controls preload="metadata" src="readout/paper.mp3"></audio>

   Listen to the {{minutes}}-minute readout · [transcript](readout/paper.txt). Synthetic voice.

   </div>
   ```

If it cannot be made (no `uv`, `ffmpeg` or model download, and you cannot unblock it), put
`**Readout:** not generated (<reason>).` there instead and tell the user.
