# {{Title: the finding or the question, not "Experiment 3"}}

<!-- The readout player and link go here, last (references/readout.md). -->

| Field | Value |
|---|---|
| Authors | {{names}} |
| Date | {{YYYY-MM-DD}} |
| Status | {{draft / reviewed / reviewed, fixes unconfirmed / final}} |
| Code | {{repository and commit SHA, or "not recorded" with file hashes}} |

## Summary

<!-- 5-8 sentences, written last: question; setup in one line; headline result
with effect size and interval; how sure; main caveat; decision or next step.
Expand every acronym and gloss any statistical term used here. -->
{{summary}}

## 1. Question and hypotheses

<!-- The claim under test, the population it is about, the primary metric, and
the result that would count against it. Say if fixed before or after the runs. -->
{{question}}

## 2. Data

<!-- Source and version, sampling, size, label definition, exclusions, missing
values, preprocessing, splits (how made, what is grouped), licence. -->
{{data}}

<!-- Refer to Table 1 in the text above. -->

**Table 1.** Leakage checks.

| Check | How it was ruled out |
|---|---|
| Preprocessing and feature selection fitted on training data only | {{evidence or "not checked"}} |
| No duplicate or related samples across splits | {{evidence}} |
| Every input is available at prediction time and is not a proxy for the label | {{evidence}} |
| Split respects time and groups; test set matches the claimed population | {{evidence}} |
| Test set not used for model selection or tuning | {{evidence}} |

## 3. Models and baselines

<!-- Each model: architecture or family, features, loss, size. Why these
baselines are the right ones. What differs between the arms, and only that? -->
{{models}}

## 4. Training and tuning

<!-- Search method, ranges, number of trials per method, selection criterion,
final values, stopping rule. Equal budgets, or say how they differ. -->
{{tuning}}

## 5. Evaluation protocol

<!-- Metrics and why; what varies between runs (seed, split, order); n; how
intervals and tests are computed; paired or not; multiple comparisons. -->
{{protocol}}

## 6. Results

<!-- Lead with the primary comparison. One paragraph per figure or table:
what to look at, what it shows, how much. No causes here. -->
{{results, referring to Figure 1, Table 2 and Table 3}}

<picture>
  <source media="(prefers-color-scheme: light)" srcset="figures/{{name}}-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="figures/{{name}}-dark.svg">
  <img alt="{{What is plotted and the pattern a reader should see}}" src="figures/{{name}}-dark.svg">
</picture>

**Figure 1.** {{Takeaway sentence. Then: what the marks and intervals are, n, metric and direction.}} Data: [CSV](figures/{{name}}.csv).

**Table 2.** {{Primary results. Mean and 95% confidence interval over n runs, the
interval method named (corrected for repeated splits). Compare methods with
Table 3, not by whether these intervals overlap.}}

| Method | {{metric}} | 95% CI | n | Trials | Compute per run, incl. tuning |
|---|---|---|---|---|---|
| {{baseline}} | | | | | |
| {{proposed}} | | | | | |

<!-- The comparison the conclusion rests on. Add inference cost or model size
if they bear on the decision, or say they were not measured. -->

**Table 3.** {{Primary comparison: paired difference from the baseline, with the interval method named.}}

| Comparison | Difference | 95% CI | p (adjusted, or "unadjusted") | Runs won / tied / lost |
|---|---|---|---|---|
| {{proposed minus baseline}} | | | | |

<!-- Analyses added after seeing results (including reviewer probes) go here,
under "### Exploratory checks", labelled, and never as the headline. -->

## 7. Analysis

<!-- Why it might have happened. Mark each explanation as tested (by which
ablation) or as a hypothesis. Error analysis: where does it fail? -->
{{analysis}}

## 8. Limitations and threats to validity

<!-- Specific to this study: each limitation, which claim it weakens, and what
would settle it. Include where you do not expect the result to hold. -->
{{limitations}}

## 9. Reproducibility

<!-- Commit, data version or hash, environment with versions, hardware, total
and per-run compute, seeds, and the exact commands from a clean checkout. -->

```bash
{{commands}}
```

{{environment, hardware, compute, and anything that cannot be reproduced}}

## 10. Conclusion and next steps

<!-- The answer to section 1, no stronger than the evidence, and the decision. -->
{{conclusion}}

## Appendix

<!-- Per-run results, full configs, deviations from the plan, failed runs, and a
short note on the review: who reviewed (sub-agents), what changed, what is open. -->
{{appendix}}
