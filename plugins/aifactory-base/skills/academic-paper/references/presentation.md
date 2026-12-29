# The paper's presentation on the site

**A paper on the repository's Pages site always has its presentation published there
too, and links to it at the top.** This is the user's standing yes for that deck: don't
ask again and don't keep it private. It covers that paper's deck only. It does not make
an unpublished paper public: until the paper goes on the site, keep the deck private.

Do this whenever a paper with a presentation goes on the site, is already there without
it, or is published again after changes:

1. Reread the slides, notes and clips for secrets and personal or confidential data.
2. Build into the site, then check it as `html-presentation` says:

   ```bash
   python3 <html-presentation>/scripts/build.py presentations/<slug> --paper
   ```

   `--paper` writes under `docs/` without setting `publish.public_ok`, which would open
   every other deck in the repository too. Commit and list the deck as
   [publishing.md](../../html-presentation/references/publishing.md) says, and add it to
   the site's "Presentations, Papers, & Reports" menu, sidebar and home page where
   the site has that section.
3. Put the link at the top of the paper, under the title and below the readout player.
   Use the deck's path on the site, base included for a page the site generator does not
   process. The wrapper keeps it out of the readout, so nothing is re-recorded:

   ```markdown
   <div class="paper-meta">

   [View the presentation](<base>presentations/<slug>/index.html){target="_blank"}

   </div>
   ```

4. Publish the paper and the deck together, then open the live paper and follow the link.
   Not done until the deck loads.
