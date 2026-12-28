# Claim and proof (default)

Each slide makes one full-sentence claim, and a picture or demo proves it. Most convincing and
easiest to skim; slowest and least dramatic. For technical talks, design reviews and results.

| # | Slide | Layout |
|---|---|---|
| 1 | The takeaway as a sentence, and the parts of the talk | `t-title`, `road` |
| 2 | The terms the audience needs | figure |
| 3… | One claim each: finding, fix, demo, validation | headline + figure or clip, `read` |
| n-1 | What to trust and what not | `split` |
| n | One command or action | `t-close`, `pre` |

Headlines are sentences with a verb and, where possible, the number ("One contact takes 77% of
the loss"), never topic labels ("Results"). The body is evidence, not bullets.

Example outline: tool shows which layer costs light → what a VCSEL is → one contact takes 77% →
a swap cuts gain needed → try it yourself (demo) → mirrors trade off as published → all
benchmarks inside tolerance, one 26% low → trust optics, not current → find your costly layer.

Complete example: [examples/claim-and-proof.html](examples/claim-and-proof.html). Copy its structure, never its numbers.
