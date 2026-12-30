---
name: audiobook
description: Turn long text into a narrated audiobook, one chapter at a time, with one narrator, optional character voices that stay the same throughout, a player at the top of each page, and an optional single file of the whole book. Use when the user wants a book, chapter or long document read aloud word for word. For a two-host conversation about a document, use podcast.
argument-hint: "[cast | chapter number or file | combine]"
---

# Audiobook

The book form of [`text-to-speech`](../text-to-speech/SKILL.md): it reads the text as written, one
chapter at a time, and adds a fixed cast, a title page and a whole-book file. Speech, voices and the
page converter come from that skill: local Kokoro voices by default, cloud voices only when the user
asks. `scripts/audiobook.py` runs it. `<skill>` is this skill's directory. Run commands from the repository's
root. If the text or audio files live elsewhere, pass `--chapters <folder>` and `--audio <folder>`
before the command.

Request: `$ARGUMENTS`

```
chapters/NN-slug.md         # the text (any Markdown)
audio/cast.yml              # voices and pronunciations
audio/scripts/NN-slug.md    # narration script for one chapter
audio/out/                  # recordings; keep this out of git on the main branch
```

## Cast: choose the voices once

**Recording never waits for this.** If a chapter is due and there is no `audio/cast.yml`, write a provisional one (a narrator and a distinct voice for each speaking character, marked as provisional in a comment), record, and tell the user which voices were used and that any can be changed. Changing one marks only the chapters that use it as out of date.

1. Suggest three narrators and render the same short passage of the user's text with each, then let
   them listen and choose:

   ```bash
   uv run <skill>/scripts/audiobook.py audition passage.md --voices bf_emma,am_puck,bm_george
   ```

2. If there are speaking characters, give each main one a voice of its own and render a short scene
   with all of them together. Change any two that are hard to tell apart.
3. **Compare each character with the narrator**, saying the same line, and have the user listen. A
   different voice name isn't enough: two Kokoro voices that start with the same two letters share
   accent and sex, and listeners take them for one. Pick another, unless the user has heard both and
   wants it. `status` warns about these pairs.
4. Save the choices in `audio/cast.yml`:

   ```yaml
   engine: kokoro
   model: kokoro-v1.0
   narrator: { voice: bf_emma, speed: 1.0 }
   characters:
     Mara: { voice: af_heart, speed: 1.05, aliases: [Captain Voss] }
   minor: narrator
   pronounce: { Voss: voss }
   ```

The cast file is the **only** place voices are set. The script never picks a voice by itself: a
speaker who isn't listed stops the recording, and two characters can't share a voice. Never imitate
a real person's voice.

## A chapter

1. **Draft the narration script** from the chapter:

   ```bash
   uv run <skill>/scripts/audiobook.py draft chapters/01-door.md
   ```

   The words come from the chapter. `References`, `Bibliography`, `Works Cited`, `How to Cite` and
   `Sources` sections are skipped by default; pass `--references summary` to highlight them in one
   or two sentences via `audio/notes/`, or `--references read` only if asked. When the chapter has
   dialogue, figures, tables or a summarized references section, the command first lists the notes
   it needs in `audio/notes/01-door.yml`; write them as
   [text-to-speech](../text-to-speech/SKILL.md) step 2 says, then run it again. Use the book's own
   notes on names. The result is `audio/scripts/01-door.md`:

   ```
   ---
   title: The Door
   source: chapters/01-door.md
   ---
   Narrator: Mara stopped at the door.
   Mara: Who is there?
   Narrator: she said.
   ```

2. **Read the script over.** Fix anything that doesn't work aloud in the chapter or the notes and
   draft again. Scripts written by hand before `draft` existed stay valid; don't redraft them
   unless the chapter changed.
3. **Check**, then have a fresh sub-agent compare the labels and words with the chapter:

   ```bash
   uv run <skill>/scripts/audiobook.py check  audio/scripts/01-door.md
   uv run <skill>/scripts/audiobook.py render audio/scripts/01-door.md
   ```

   `check` reports how much of the chapter's wording the script keeps, and warns below 90%. Figures
   and tables lower it honestly; dropped sentences don't.
4. **Put the player at the top of the page**, above the text, with the transcript beside it. Say that
   the voices are synthetic. This is the default, not an extra: a published chapter without a playing
   player is unfinished. Open the page and check.
5. Tell the user the length, and which names are worth checking by ear, since you can't hear it.

Recordings are 64 kbps mono at natural speed, with one loudness target for every chapter. Rendering
locally takes about half the finished length. Unchanged lines are reused while `audio/out/.clips`
exists. In a new cloud session it is gone, so the chapter is voiced again.

`audiobook.py status` lists every chapter that is missing or out of date. A chapter is out of date
when its text, its script, or a voice or pronunciation **it uses** has changed.

## Keep every published chapter in the same voices

`audio/out/` is empty in a new session, so plain `status` can't see what listeners hear. Before and
after publishing, check the published recordings themselves (each `.mp3` with its `.json`):

```bash
uv run <skill>/scripts/audiobook.py status --recordings <published audio folder>
```

**Don't publish while any chapter or the title page shows a changed cast.** A changed voice means
re-recording every chapter that uses it, in the same publish. Put a new chapter's recording into the
folder first, then run the check.

## The title page

A book's title page is read aloud too, with a player on it like a chapter's. Its text is `back-cover.md`, beside the audio folder: the title, "by <author>" and the back cover. Write `audio/scripts/back-cover.md` with that file as its `source`, narrator only, and render it. `status` lists it first, and `combine` opens the book with it. Re-record it whenever the text changes.

## Combine: one file for the whole book

Only when the user asks:

```bash
uv run <skill>/scripts/audiobook.py combine --format m4b --cover cover.jpg
```

It joins the chapters without voicing them again and adds chapter markers, title, author and cover.
Title and author come from a `book.yml` beside the audio folder, or `--title` and `--author`. If any chapter is missing or out
of date, it stops and lists them. MP3 is available with `--format mp3`.

Keep the file off the website, because of its size, and attach it to a GitHub release or send it. On
a private repository only people with access can download a release, so say so.

## Limits to tell the user

- Local voices are consistent but not expressive. Characters sound distinct, not acted.
- Cloud voices may be more expressive. They cost money, receive the full text, and may vary between
  takes. Ask before using one.
- Some stores restrict or label synthetic narration. Check the store's current rules before saying
  it can be sold there.
