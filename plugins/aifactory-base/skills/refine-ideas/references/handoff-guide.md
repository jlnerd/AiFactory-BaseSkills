# Downstream handoff guide

After the user marks a `synthesis` round **Satisfied**, recommend the best-fit downstream skill(s) from `aifactory-base` (ranked, with a one-line rationale each). Let the user select one or **multiple sequential deliverables** (`multiSelect: true`), plus **"Done for now (archive dossier only)"** and **"Keep refining (reopen loop)"**.

## When each skill fits

| Downstream skill | Best fit when the refined dossier describes... | Key inputs to pass from `handoff.md` |
| --- | --- | --- |
| [`wayfinder`](../../wayfinder/SKILL.md) | A multi-session software, product, or system effort that needs prioritized GitHub tickets, implementation, whole-map QA, report, and deck. | Refined destination + "verified" definition, target repo, quoted key decisions, chosen UI mockup link, non-goals, remaining fog. |
| [`academic-paper`](../../academic-paper/SKILL.md) | An empirical research paper (hypotheses, frozen protocol, experiments, peer review loop) or a sourced research-review paper. | Research question, falsifiable claims, empirical vs. review classification, prior art findings, venue/preprint preference, data/compute limits. |
| [`white-paper`](../../white-paper/SKILL.md) | A practitioner white paper on a VitePress/docs site (`docs/white-papers/`) with inline SVG figures, literature checks, and readout. | Thesis, audience, outline, evidence table, non-goals, target docs repo/section, optional companion deck flag. |
| [`experiment-report`](../../experiment-report/SKILL.md) | A standalone benchmark, ablation, or empirical experiment write-up (without a full submission-ready paper). | Hypothesis, metrics, datasets/splits, comparison baselines, figure ideas, existing results/logs if any. |
| [`html-presentation`](../../html-presentation/SKILL.md) | A narrated slide deck, talk, pitch, or walkthrough with demo clips and presenter notes. | Audience, duration, story arc, headline outline, key figures/demos, target design template status. |
| [`big-plan`](../../big-plan/SKILL.md) | A single complex engineering task that needs a full SDLC plan written out before implementation (no code changes yet). | Problem statement, constraints, chosen architecture/trade-offs, acceptance criteria, target issue if one exists. |
| [`run-multi-phase-issue`](../../run-multi-phase-issue/SKILL.md) | A well-scoped feature or change ready to execute end-to-end as a GitHub issue with one phase per sub-agent. | Crisp issue body (scope, decisions quoted, acceptance criteria, non-goals); offer to file the issue first if none exists. |
| [`run-single-phase-issue`](../../run-single-phase-issue/SKILL.md) | A small, low-risk, tightly scoped change executable in one pass. | Tight scope, exact file/area pointers, tests expected; note fallback to `run-multi-phase-issue` if larger than expected. |
| [`podcast`](../../podcast/SKILL.md) | A two-host audio overview exploring or explaining the refined ideas/dossier. | Path to `handoff.md` (or `index.html`), target audience, length/tone preference, local vs. cloud voice choice. |
| [`audiobook`](../../audiobook/SKILL.md) | A long-form document or manuscript to narrate word-for-word as chapters. | Source markdown/document path, narrator/cast preferences, output format (per-chapter, M4B/MP3). |

## Multi-deliverable sequencing examples

When ideas span more than one artifact, propose an explicit order:

- **Research + talk**: `academic-paper` (or `experiment-report`) → `html-presentation`
- **Architecture + build**: `big-plan` → `run-multi-phase-issue` (or `wayfinder` for multi-session builds)
- **Public write-up + audio**: `white-paper` → `podcast` (or `html-presentation`)

## Handing off cleanly

1. **Inline brief**: Quote the settled decisions, constraints, non-goals, and key citations directly from `handoff.md` so the downstream skill never relies on reading every closed refinement ticket.
2. **Same session vs. fresh session**: Ask once whether to start right now in this session (recommended) or output a ready-to-paste prompt for a fresh session (useful for long runners such as `wayfinder` and `academic-paper`).
3. **Fresh-session prompt template**:

```text
Run the `<skill-name>` skill using the refined brief below (from refine-ideas board <board-link-or-path>, synthesis round <N>).

Goal / destination:
<one crisp paragraph>

Key decisions (settled):
- <decision>: <rationale>

Evidence & references:
- <finding + source URL or file:line>

Scope & non-goals:
- In: ...
- Out: ...

Open risks / unverified items:
- ...

Full dossier: <path-or-link to handoff.md>
```

4. **Preserve downstream gates**: Never bypass `wayfinder`'s or `academic-paper`'s explicit human `go` gate or integrity rules when handing off from `refine-ideas`. A satisfied refinement dossier approves clarity of direction — not unattended execution or merges.
5. **Close the board**: Remove `refine-ideas:ready`, post a closing handoff comment naming the selected skill(s) (and linking the downstream map, issue, or artifact once created, or noting the fresh-session prompt delivered), and close the board.
