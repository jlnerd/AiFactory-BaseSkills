# Install

## claude.ai and the Claude desktop app

This adds the plugin to your account, so you have it in chat, Cowork and Claude Code, including cloud sessions.

1. Open [Customize > Plugins](https://claude.ai/customize/plugins).
2. Select **Add > Add marketplace > Add from a repository** and enter `jlnerd/AiFactory-BaseSkills`.
3. Add the `aifactory-base` plugin from that marketplace.
4. Start a new session.

## Claude Code

Skip this if you added the plugin on claude.ai and Claude Code is signed in to the same account: it syncs on its own. A plugin installed this way stays on that machine.

In a session (2.1.275 or later):

```text
/plugin install aifactory-base --marketplace jlnerd/AiFactory-BaseSkills
```

From a shell or setup script (2.1.292 or later):

```bash
claude plugin install aifactory-base --marketplace jlnerd/AiFactory-BaseSkills
```

On older versions, add the marketplace and then install:

```text
/plugin marketplace add jlnerd/AiFactory-BaseSkills
/plugin install aifactory-base@aifactory-base
```

## Check that it worked

Skills are named after the plugin, for example `/aifactory-base:big-plan`. Type `/` to see them, or run `claude plugin list` in a shell.
`wayfinder` and `academic-paper` only start when you run them; Claude picks most others up on its own when a task matches.

## Requirements

- No setup or credentials are needed for most skills.
- `text-to-speech`, `audiobook` and `podcast` also need `ffmpeg` and `uv`.
- The skills that work on issues and pull requests need GitHub access to the repository they work in.

::: warning Some skills merge without asking
`run-single-phase-issue` and `run-multi-phase-issue` merge to the default branch once CI is green and review is resolved. `wayfinder` and `academic-paper` do the same after your one go. Don't start them on work you would not want shipped unattended.
:::
