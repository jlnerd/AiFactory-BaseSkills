# Ticket layout

Titles and types as in wayfinder. P0 unless noted. `<-` means "blocked by".

| Ticket | Type | Blocked by |
| --- | --- | --- |
| Settle question, venue, compute, data, authors, done | questioning | |
| R1 survey (one ticket per sub-area, in parallel) | research | framing |
| R2 novelty attack | research | R1 |
| R3 evaluation standards and reviewer objections | research | R1 |
| Further rounds until one changes nothing | research | previous |
| Proceed, narrow, pivot or stop; approve claims and protocol | questioning | all research |
| Get data access, keys, compute (if needed) | task | framing |
| **go** | | all of the above |
| Scaffold paper folder, data loading and checks | implement | go |
| Method and baselines, with tests | implement | scaffold |
| Pilot (never the test set); freeze protocol | implement | method |
| One ticket per main experiment | implement | freeze |
| Ablations and robustness | implement (P1) | main |
| Figures, tables, result files | implement | experiments |
| Method and experiments sections | implement | figures |
| Related work | implement (P1) | research |
| Introduction, conclusion, abstract, title | implement | other sections |
| Peer review and QA, round 1 | qa | everything |
| Readout at the top of the paper | implement (P1) | qa passed |

The readout ([readout.md](readout.md)) is made after the last QA round, so it matches the final paper.
Add it when QA passes, run it and check the page; it needs no new QA round. Then
run wayfinder's `report` ticket for the presentation and close the map.

Each `implement` body names its folder, the claim ids it serves, the protocol
section it must follow (quoted), the skills and scripts it needs by repository
path (`writing.md`, `experiment-report`, `build_paper.py`), the compute cap and
what "done" means. Use
`run-single-phase-issue` for text edits and narrow fixes,
`run-multi-phase-issue` for method and experiment work.

Sessions are temporary. Commit code, configs, seeds, result JSON and reports; keep
datasets and checkpoints out of git and record how to get each one, with a hash.
