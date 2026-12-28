# First-run interview

Run once per repository, when `.claude/presentation/template.json` is missing, or when the user
asks to change the design. Use `AskUserQuestion` in Claude Code or `ask_question` in Antigravity. Show, don't describe.

1. **Look at the repository first:** docs site theme, logo, UI colour tokens, what the project is.
2. **Make samples.** Write a three-slide `deck.html` about this repository (title, one evidence
   slide, one demo or screenshot slide) with real content, in a temporary folder inside the
   repository. Build it once per style, the default first:

   ```bash
   python3 <skill>/scripts/build.py <folder> --style black --single --out /tmp/sample-black
   ```

   Presets in `assets/styles/`: **black** (the default without a docs site: pitch black, Apple-keynote feel), `journal`
   (light, serif), `lab-bench` (dark, monospace headlines), `stage` (deep purple). Offer black, at
   least two others, and a variant matching the repository's own colours when it has them. Where
   there is a VitePress docs site, its colours are already the default: sample them with
   `--style docs`, and use another palette only if the user asks (and set `palette`). Show
   them as private pages or screenshots, and look at each one yourself first.
3. **Ask**, one round at a time:
   - which style, then what to change in it (colour, type, logo);
   - usual audience and default arc (see [arcs.md](arcs.md));
   - narrator voice: narrate one sample slide with two or three voices
     (`narrate.py --voice am_michael`), send the audio, let them choose by ear;
   - whether decks from this repository may be published publicly. Say plainly that a Pages site
     is public for most accounts, even from a private repository. Default: no.
4. **Write** `.claude/presentation/template.json`, starting from the chosen preset, and tell the
   user it is committed with the repository so every later deck matches. Delete the samples.

## Template fields

| Field | Meaning |
|---|---|
| `style` | name of the preset it started from |
| `colors` | `bg fg muted accent panel line`, hex; or `{"light": {…}, "dark": {…}}`, which adds a theme button. A docs site's colours override it |
| `palette` | `"template"` keeps `colors` even where there is a docs site; otherwise leave it out |
| `fonts` | `head` and `body`: `inter` (bundled), `sans`, `serif`, `mono` |
| `headline` | `gradient` or `solid` |
| `audience`, `arc` | starting points for the brief |
| `narration` | `engine` (`kokoro`, local; `openai`, `elevenlabs`, paid) and `voice` |
| `pronounce` | `{"written": "spoken"}` for names a voice mangles |
| `publish` | `public_ok` (only the user sets this) and `path` |
