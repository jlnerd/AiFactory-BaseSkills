# Writing deck.html

```html
<script type="application/json" id="deck-meta">
{"title": "…", "arc": "claim-and-proof", "pronounce": {"VCSEL": "vixel"}}
</script>

<section class="t-title" data-title="The headline, for reference">
  <p class="kicker">Project</p>
  <h1>The headline</h1>
  <p class="lede at" data-at="1">Appears with the second sentence of the notes.</p>
  <aside class="notes">First sentence. Second sentence.</aside>
</section>
```

- One `<section>` per slide, never nested. The stage is 1280×720.
- **Notes are the narration and the captions.** Required on every slide. Write them to be heard:
  short sentences, symbols and units spelled out, no URLs.
- `class="at" data-at="N"` reveals an element when sentence N (from 0) starts.
- `data-hold="4"` adds silent seconds after a slide, for a pause to think.
- Media goes in `media/` and is referenced as `media/name.ext`.
- Demo clip: `<figure class="clip"><video data-clip="media/x.mp4" data-from="1" muted playsinline
  preload="auto"></video><figcaption>What was recorded</figcaption></figure>`. It starts with
  sentence `data-from`. `clip full` is as large as the slide leaves room for (up to 1080×608, smaller
  under a long headline or a `track`); `clip wide` is 1120×320 and suits a terminal.
- Draw charts as inline SVG from real data, using `var(--fg)`, `var(--muted)`, `var(--accent)`.
  Never hard-code colours: the deck may be shown light or dark.
- An image that needs its own light and dark versions is a pair, `<img class="light" …>` then
  `<img class="dark" …>`; only the one for the theme shows.

## Layout classes

| Class | Use |
|---|---|
| `t-title`, `t-close` | centred opening and closing slides |
| `kicker`, `lede`, `src`, `read` | eyebrow, subtitle, source line, the chart's takeaway |
| `h1.xl`, `num-big` | a product name, one huge number |
| `vs` (`win`), `trio` (`left`), `split` | comparison, three cards, two columns |
| `road` | the parts of the talk |
| `track` (`cur`, `done`) | progress along the top (answer-first, live-problem) |
| `table` (`nums`, `tr.hot`), `chips`, `call`, `pre` | data, tags, a callout, one command |
| `count` | countdown bar for a guess |
| `ph` | placeholder box in the examples; replace it before delivering |

- **Use only classes defined above** (do not invent classes like `card`, `cols`, `fig-wrap`, `kpis`,
  `sub`, or `meta`). `build.py` checks slide markup against `deck.css` and warns on unknown classes.
- Before binding any external SVG figure, read its `aria-label` or title to confirm it matches the
  slide section, and place the `<img>` directly inside `<section>` (not inside an unstyled wrapper).
  `build.py` automatically inlines local theme-aware SVGs (`var(--` / `.dark `) so they follow light
  and dark mode live.
- Include tables referenced in narration using `<div data-source-table="2"></div>` (pulls directly
  from `deck-meta.source` with optional `data-table-rows="1-8"` and `data-table-cols="0,1,2,3"`).
  `build.py` warns if narration references `Table N` or `Figure N` without a matching table/figure
  on that slide or an adjacent `data-visual-only="true"` slide.

Complete decks to read: [references/examples/](examples/).
