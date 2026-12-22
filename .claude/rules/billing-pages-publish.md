<!-- Synced from jlnerd/Portfolio:.claude/rules/billing-pages-publish.md by the rule-sync skill. Edit it there: the next sync overwrites changes made here. -->

# Publish GitHub Pages From a Branch When CI Is Blocked by Billing

This rule applies in every one of John's repositories that has a GitHub Pages site. When GitHub Actions can't run because of the account's billing, the deploy workflow never starts and merged pages don't go live. John has asked agents to publish them anyway: build the site in the session and push it to the `gh-pages` branch, which Pages serves directly. GitHub's own "pages build and deployment" run still works during a billing block.

This rule is John's standing permission to push the built site to `gh-pages`. It permits nothing else: no force-push, and no other branch.

## When to Publish

After a change that affects the site lands on `main`, publish if either is true:

- the deploy workflow's run failed and its annotation says it is a billing block (see `billing-admin-merge.md`), or
- the repository already has a `gh-pages` branch (`git ls-remote --heads origin gh-pages`) and its latest "pages build and deployment" run succeeded, which means Pages is being served from it.

A deploy that started and failed a step is a real failure: fix it instead. Never create a Pages site for a repository that has none, and never publish anything the deploy workflow would not publish.

## How to Publish

1. Build from a clean checkout of `origin/main` with full history (`git fetch --unshallow` in a shallow clone, or "Last updated" dates come out wrong).
2. Run the same steps as the repository's deploy workflow (`.github/workflows/deploy.yml` or `docs.yml`), including generated parts such as API references, with the site base `/<Repo>/`. If a step can't run in the session, don't publish a site with pieces missing: say what failed.
3. Check out `gh-pages` in a separate folder (create it as an orphan branch if it doesn't exist), replace its contents with the built output, add an empty `.nojekyll`, commit as `Publish site built from main <sha>` and push normally. If the push is rejected, fetch and redo the commit on the new tip.
4. Verify: wait for the "pages build and deployment" run to succeed, then request a page that changed and check the new content is there. A successful push is not proof.

## One-Time Switch by John

Pages serves `gh-pages` only after John sets **Settings > Pages > Source** to **Deploy from a branch**, `gh-pages`, `/ (root)`. Agents can't read or change that setting. If no "pages build and deployment" run follows the push, the switch hasn't been made: give John `https://github.com/jlnerd/<Repo>/settings/pages`, say the pages are pushed but not live, and don't claim otherwise.

## When Billing Is Fixed

A repository switched to the branch stays on it, so keep publishing this way after each change until John sets the source back to **GitHub Actions**. If you see Actions jobs starting again, tell him once that he can switch back.
