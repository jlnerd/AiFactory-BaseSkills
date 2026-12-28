# Corpus compaction

Goal: bring the always-loaded instruction corpus under the token budget without losing any requirement.

## Steps

1. **Baseline.** Run `scripts/corpus_tokens.py` and keep its table as the "before".
2. **Rank.** Start with the largest files and the lines that carry the most prose per requirement.
3. **Shorten wording in place.** Cut filler, hedging, repeated rationale, and examples that restate the rule. Prefer imperative one-liners. Keep every requirement, number, command, and path exactly.
4. **Move detail out.** When a rule has long rationale, procedure, examples, or reference tables:
   - Repo-specific knowledge goes to `docs/<topic>.md`.
   - Procedure that belongs to a skill goes to that skill's `references/`.
   - The rule keeps the imperative plus one pointer line: `Details: docs/<topic>.md (read when <condition>).`
5. **Scope rules.** If a rule only matters for some files, add `paths:` frontmatter so it stops counting toward the always-loaded total.
6. **Stop** once under budget with some headroom. Do not compress further for its own sake: readability and clear conditions beat saved tokens.

Never edit user-level `~/.claude` or `~/.gemini/config` files. Never loosen or drop a requirement to save tokens.

## Coverage check

Before committing, dispatch a sub-agent with a fresh context (not a fork). Give it the original files (from `git show HEAD:<path>`) and the compacted files plus any new docs. Ask it to:

1. List every distinct requirement in the originals (commands, conventions, prohibitions, numbers, paths).
2. For each, say where it now lives: the same rule, a doc reached by a pointer, or nowhere.
3. Flag any pointer that does not say when to read it.

Restore anything listed as "nowhere" and fix unclear pointers, then re-check. Include the result in the report.

## Report table

| File | Before (est. tokens) | After (est. tokens) | What changed |
| --- | --- | --- | --- |

End with the total before and after, the budget, and the note that counts are estimates.
