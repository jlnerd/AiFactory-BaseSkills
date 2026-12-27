# Launch prompt for a work session

One session per approved issue. Use the repository as the source, name the issue
in the title, tag it `new-work`, and let it inherit permissions.

The new session sees none of this conversation, so inline every fact it needs.

## Template

> Run the `aifactory-base` plugin's `<runner>` skill on issue
> `<owner>/<repo>#<n>`, filed by a `new-work` scan on `<date>`. If the plugin is
> not loaded, read the skill with
> `gh api repos/jlnerd/AiFactory-BaseSkills/contents/plugins/aifactory-base/skills/<runner>/SKILL.md -H "Accept: application/vnd.github.raw"`.
>
> Follow the repository's own instructions (`CLAUDE.md`, `AGENTS.md`,
> `.claude/rules/`). The user is not watching: decide what has a reasonable
> default and record it on the issue. If truly blocked, post a `**Blocked**`
> comment saying what you tried and your recommended answer, and carry on with
> whatever does not depend on it. Never loosen or delete a test to get green, and
> never work around a denied merge.
>
> `<the card's what, why, evidence, scope and acceptance criteria, in full>`

For a cluster, add the member issues with their titles, that they are one batch,
and that each closes as its part lands.

For a `wayfinder` study, say to chart the map from the destination below,
interview the user, and **ask for their go before any implement or QA ticket
runs**. That session may ask questions.

## After launching

Do not poll in a tight loop. Check status occasionally, then report the sessions
started and any that failed to start.
