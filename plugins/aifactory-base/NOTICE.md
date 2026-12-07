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
whole-map QA loop); a human go gate before execution; a "UI design: mockups first" rule (UI looks are settled by choosing among rendered mockups); every ticket delegated to a sub-agent or a separate session; and the tracker abstraction,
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
