# Publishing to GitHub Pages

## Before anything

- A Pages site is **public** unless the organization is on GitHub Enterprise Cloud and has set the
  site private, even when the repository is private.
- Presenter notes, captions and clips are all readable by anyone who opens the deck. Reread them
  for secrets, personal data and unpublished material.
- Publish only when the user says yes. Record it as `publish.public_ok: true` in the template.
  `build.py` refuses to write under `docs/` without it.
- **A published paper's presentation needs no further yes:** it is always published with the
  paper and linked at its top. Build it with `--paper` and follow
  [the paper presentation rule](../../academic-paper/references/presentation.md).

## Where it goes

| Site | `publish.path` | Served at |
|---|---|---|
| VitePress (or a site with a `public/` folder) | `docs/public/presentations` | `<base>presentations/<slug>/index.html` |
| Pages from the `/docs` folder | `docs/presentations` | `presentations/<slug>/` (add `docs/.nojekyll`) |
| No Pages site | ask before enabling one or adding a workflow | |

A deck with two themes: open it in light and in dark, and beside the docs home page, before
publishing.

In VitePress, link it as `[Title](/presentations/<slug>/index.html){target="_blank"}` so the
router does not treat it as a page, and add the link to the sidebar or nav if the repository
keeps those by hand. Run the docs build.

Commit `presentations/<slug>/` sources and the built folder. Add `presentations/.gitignore` with:

```
*/narration/
*/dist/
*/*.mp4
*/*.srt
```

## Size

A site may be at most 1 GB, with a soft limit of 100 GB of traffic a month, and Git LFS does not
work with Pages, so every clip stays in git history. The check fails a clip over 10 MB or a deck
over 25 MB. Full narrated videos are not committed: hand them to the user.

Sources: [Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits),
[Pages visibility](https://docs.github.com/en/enterprise-cloud@latest/pages/getting-started-with-github-pages/changing-the-visibility-of-your-github-pages-site),
[Git LFS](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-git-large-file-storage).
