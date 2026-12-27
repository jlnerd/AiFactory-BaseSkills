# Install

In Claude Code (2.1.275 or later):

```
/plugin install aifactory-base --marketplace jlnerd/AiFactory-BaseSkills
```

On older versions, add the marketplace first and then install the plugin:

```
/plugin marketplace add jlnerd/AiFactory-BaseSkills
/plugin install aifactory-base@aifactory-base
```

Skills are named after the plugin, for example `/aifactory-base:big-plan`. Claude also picks most of them up on its own when a task matches. `wayfinder` and `academic-paper` only start when you run them.

## Requirements

- No setup or credentials are needed for most skills.
- `text-to-speech`, `audiobook` and `podcast` also need `ffmpeg` and `uv`.
- The skills that work on issues and pull requests need GitHub access to the repository they work in.

::: warning Some skills merge without asking
`run-single-phase-issue` and `run-multi-phase-issue` merge to the default branch once CI is green and review is resolved. `wayfinder` and `academic-paper` do the same after your one go. Don't start them on work you would not want shipped unattended.
:::
