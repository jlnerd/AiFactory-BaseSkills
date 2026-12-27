# Visuals: Maps, Diagrams, Charts and Timelines

Every paper has figures that explain its concepts; a paper without them is not finished. Plan them during charting (empirical papers) or in the shared brief (research review papers), one for each main concept or claim that is easier to inspect spatially, structurally, quantitatively, or chronologically than in prose alone.

## When to add a visual

- **Regional or world map** — site distributions, trade or migration routes, resource belts, comparative cases across regions.
- **Schematic diagram / cutaway** — physical processes, furnace or apparatus cross-sections, mechanisms, pipelines, system architecture.
- **Quantitative chart** — rate comparisons, thresholds, distributions, error bars, sensitivity curves (empirical papers still generate data-driven plots with `experiment-report`'s `figures.py`).
- **Chronology / timeline** — long pre-contact or historical sequences, overlapping periods, elapsed intervals between contact and recorded practice.

Include at least 2 and usually 3 to 6 focused visuals; only the user can waive them. Number them strictly in reading order (`Figure 1`, `Figure 2`, ...) and cite each briefly in the prose (`(Figure 2)` or `Figure 1 maps...`).

## Evidence integrity rules for visuals

The rules in [integrity.md](integrity.md) apply to every line and pixel:

- **Source every number, date and location.** Never invent coordinates, sample counts, curves, or boundaries. If a region boundary is schematic (for example, an approximate ore belt), label it schematic/approximate in both the legend and caption.
- **Encode uncertainty visibly.** Distinguish settled evidence from debated or speculative routes, boundaries, or sites using line style (solid vs. dashed) and explicit legend entries matching the paper's evidence tags.
- **Cite basemaps, projections and data in captions.** For maps, state the coastline dataset (e.g., Natural Earth, public domain), the projection used, and whether site locations are approximate.
- **Prefer real simplified vector coastlines** over freehand blobs. Use `scripts/project_map.py` (pure Python 3 stdlib) to clip, simplify and project public-domain GeoJSON into compact inline SVG paths.

## Format and theming

- **Use inline SVG with CSS custom properties** for maps, schematic diagrams, and timelines so light and dark themes switch instantaneously without filter inversion or duplicate image files.
- **Keep controls outside the SVG frame.** Never float an `Enlarge` / zoom button over a corner of the SVG: it collides with map scale bars, titles, and mobile labels. Put the zoom trigger in the caption row (`assets/ResearchFigure.vue` shows the reference layout).
- **Standalone HTML (`paper.html`):** wrap each inline SVG in a semantic `<figure id="fig-...">` with `<figcaption><strong>Figure N. Title.</strong> Caption. Source.</figcaption>` and optional native `<dialog>` zoom.
- **VitePress doc sites:** copy `assets/ResearchFigure.vue` and `assets/figures.css` into the site's theme directory (outside any theme folder overwritten by sync scripts), register the components globally in `docs/.vitepress/theme/index.ts`, and store paper-specific SVGs under `docs/.vitepress/theme/figures/`.
- **Audio / narration scripts:** strip `<ResearchFigure ...>...</ResearchFigure>` (or `<figure>...</figure>` SVG markup) before generating spoken narration so captions, SVG labels, and component tags are never read aloud.

## Reusable assets in this skill

| File | Purpose |
| --- | --- |
| `scripts/project_map.py` | Pure Python 3 stdlib script that clips, Douglas-Peucker simplifies, and projects Natural Earth GeoJSON (Mercator regional or Natural Earth world) into compact SVG `<path d="...">` strings and projected `[x, y]` site points. |
| `assets/ResearchFigure.vue` | Accessible VitePress figure wrapper with caption-row `Enlarge` button, native `<dialog>` lightbox modal, Escape/backdrop dismissal, and focus return. |
| `assets/figures.css` | Theme-aware CSS custom properties (light and `.dark`) plus SVG halo label classes (`.fig-label`, `.fig-sub`, `.fig-water`, `.fig-region`). |

## Visual QA gate (required before shipping)

Open the rendered page in a real browser and inspect **every figure** in all four states:

1. **Desktop light mode (~1280px):** check coastlines, markers, legends, scale bars, and leader lines. No clipped text or colliding labels.
2. **Dark mode:** toggle the theme switch and confirm every fill, stroke, halo, and text label remains high-contrast (watch out for white text over pale accent bars in dark mode).
3. **Lightbox / enlarged view:** click `Enlarge`, verify full-size readability, and close with both the button and `Escape`.
4. **Mobile width (`390px`):** confirm zero horizontal page overflow, clean proportional scaling, and no UI chrome overlapping labels.

Fix every defect found, rebuild, and re-check before merging or publishing.
