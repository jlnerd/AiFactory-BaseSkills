# Figures and tables

## Contents
- Using the script
- Which figure
- Rules
- Look before shipping

## Using the script

```python
# figures.py and stats.py are copied next to this script, so it reruns anywhere.
import sys
sys.dont_write_bytecode = True  # keep __pycache__ out of the report folder
from figures import save_themed, interval_plot, line_plot, picture_snippet

save_themed(
    "accuracy",
    interval_plot(names, means, lows, highs, xlabel="Test accuracy (higher is better)",
                  points=per_run_scores, colors=[0, 1, 2]),
    "figures",
    data=[{"method": n, "mean": m, "ci_low": l, "ci_high": h}
          for n, m, l, h in zip(names, means, lows, highs)],
)
print(picture_snippet("accuracy", "Test accuracy with 95% intervals for three models"))
```

For any other chart, write a `draw(ax, theme)` function and pass it to
`save_themed`. Take every colour from `theme`, so both versions stay right.

## Which figure

| Question | Figure |
|---|---|
| Which method is better? | `interval_plot` of each method, and of the paired difference with `reference=0` |
| How does it change with steps, data size, budget? | `line_plot` with interval bands |
| Across many tasks? | Small multiples, or a performance profile (fraction of runs above each score) |
| Where does it fail? | Confusion matrix or per-slice intervals |
| Are probabilities trustworthy? | Reliability diagram with the count per bin |
| Few exact values? | A table, not a chart |

## Rules

After Rougier, Droettboom and Bourne (2014):

- Decide the one message first; put it in the caption's first sentence.
- Do not mislead: bars start at zero (use dots if the range is narrow), one
  y-axis per plot, same scale across panels that are compared, no 3-D, no pie
  charts for comparisons.
- Do not trust defaults; remove decoration that carries no information.
- Label axes with quantity, unit and direction. State what a band or whisker is,
  and n, in the caption.
- Colour identifies a method and stays the same in every figure. It is never the
  only cue. No rainbow colormaps; for heatmaps use one hue, light to dark, and
  choose the ramp per theme so "near zero" recedes into the background.
- At most about 4 series on one axes; more go in small multiples.
- Coincident markers hide data. Stack or offset them (`interval_plot` does this
  for `points`) and count them against n.
- Draw the interval the conclusion rests on as the prominent one. Put a
  narrower, less valid one in a table, if anywhere.
- Every figure has a dark and a light version; dark is what viewers without theme
  support see. A figure not made with `figures.py` needs both versions too.
- The backgrounds are pitch black and white. Where the docs site's page colours
  differ, set them to its `bg` values before drawing:
  `python3 scripts/docs_theme.py <report folder>` prints them, then call
  `figures.use_surfaces(light="#ffffff", dark="#1b1b1f")`. The render check warns
  when a figure's background differs from the page's.
- Export vector (SVG) plus the data as CSV. Never hand-edit a figure or a number.
- A figure from someone else needs permission and attribution.

Tables: methods in rows, one unit per column, aligned decimals, uncertainty next
to each value, baseline first. Bold only if the caption says what bold means.

## Look before shipping

Run `scripts/check_render.py` and open the dark and light screenshot of every
figure, including hand-made ones. Check: no clipped or colliding text, legend
not over data, readable at half size (phone), dark version as legible as light,
and the plot shows what the caption says.
