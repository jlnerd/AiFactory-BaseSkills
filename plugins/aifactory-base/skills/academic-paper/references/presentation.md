# The paper's presentations on the site

**A paper on the repository's Pages site always has both a short summary presentation and a
detailed full-paper presentation published there too, linked at the top.** This is the user's
standing yes for those decks: don't ask again and don't keep them private. It covers that paper's
decks only. It does not make an unpublished paper public: until the paper goes on the site, keep
the decks private.

- Short summary deck: `presentations/<slug>/`
- Detailed readout-backed deck: `presentations/<slug>-full/` (using `html-presentation` detailed
  mode bound directly to `paper/readout/paper.md`, `paper/readout/cast.yml`, and `paper/figures/`
  so the transcript, pronunciations, and figures stay single-source)

Do this whenever a paper with presentations goes on the site, is already there without them, or
is published again after changes:

1. Reread the slides, notes and clips for secrets and personal or confidential data.
2. Build both decks into the site, then check them as `html-presentation` says:

   ```bash
   python3 <html-presentation>/scripts/build.py presentations/<slug> --paper
   python3 <html-presentation>/scripts/build.py presentations/<slug>-full --paper
   ```

   `--paper` writes under `docs/` without setting `publish.public_ok`, which would open
   every other deck in the repository too. Commit and list both decks as
   [publishing.md](../../html-presentation/references/publishing.md) says, and add them to
   the site's "Presentations, Papers, & Reports" menu, sidebar and home page where
   the site has that section.
3. Put the links at the top of the paper, under the title and below the readout player.
   Use the decks' paths on the site, base included for a page the site generator does not
   process. The wrapper keeps them out of the readout, so nothing is re-recorded:

   ```markdown
   <div class="paper-meta">

   [View the presentation](<base>presentations/<slug>/index.html){target="_blank"} · [Full-paper walkthrough](<base>presentations/<slug>-full/index.html){target="_blank"}

   </div>
   ```

4. Publish the paper and both decks together, then open the live paper and follow each link.
   Not done until the decks load.
