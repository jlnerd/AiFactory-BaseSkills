# Third-party notices

## plan-through-questioning

The `plan-through-questioning` skill is adapted from the `grilling` and `grill-me`
skills in [mattpocock/skills](https://github.com/mattpocock/skills), used under the
MIT License. Changes: renamed, the two skills merged into one, the description
rewritten for implicit triggering, and a note added on questions that need a
prototype instead of a conversation.

The `wayfinder` skill is adapted from the `wayfinder` skill in
[mattpocock/skills](https://github.com/mattpocock/skills), under the same MIT License
(below). Changes: GitHub-only via `gh api`; ticket titles in the form
`[wayfinder:{type}:{map}:P{n}]`; grilling renamed to questioning and run with
`plan-through-questioning`; `implement` and `qa` ticket types added so the map executes
(implement via `run-multi-phase-issue`, follow-ups via `run-single-phase-issue`, a
whole-map QA loop); a human go gate before execution; a "UI design: mockups first" rule (UI looks are settled by choosing among rendered mockups); every ticket delegated to a sub-agent or a separate session; a closing `report` ticket (HTML report with a podcast, and an HTML presentation); and the tracker abstraction,
`domain-modeling` and local-markdown fallback removed.

```
MIT License

Copyright (c) 2026 Matt Pocock

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## podcast

The `podcast` skill adapts the pipeline design of
[Podcastfy](https://github.com/souzatharsis/podcastfy) (Copyright 2024 Tharsis T. P.
Souza, [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0)): two-host
dialogue roles, segmented long-form writing that carries earlier context forward, one
speech call per turn and stitching. No Podcastfy code is included. Changes: Claude writes
the script instead of an external LLM, hosts may not invent anecdotes, the script format
is plain text instead of XML tags, and the default speech engine is local.

It does not bundle any model. On first use it downloads the
[Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) weights (Apache-2.0) as packaged by
[kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) (MIT), whose `espeak-ng`
dependency is GPL-3.0.

## html-presentation

The `html-presentation` skill bundles the [Inter](https://github.com/rsms/inter) font
(Copyright 2016 The Inter Project Authors), packaged by Fontsource, under the SIL Open Font
License 1.1; the licence text is in
[skills/html-presentation/assets/fonts/OFL.txt](skills/html-presentation/assets/fonts/OFL.txt).
The fonts are unmodified.
