# Statistics for ML experiments

## Contents
- What varies
- Repeated splits of one dataset
- How many runs
- What to report
- Comparing methods
- Tuning and budgets
- Leakage

Functions named below are in `scripts/stats.py`.

## What varies

Name the source of randomness behind every interval. They answer different
questions and are not interchangeable:

| Varies | The interval answers |
|---|---|
| Test examples (one trained model) | How well is this model's score known? (`wilson_interval` for accuracy) |
| Seed only | How stable is training on this split? |
| Splits, order, init, augmentation, tuning | How would the method do if the study were rerun? |

A claim about a *method* needs the last kind. Randomise as many sources as you
can afford; a fixed seed does not remove variance, it hides it (Bouthillier et
al., 2021). Re-running only the final model with tuned settings reused is a
cheaper compromise; say that tuning variance is then left out.

## Repeated splits of one dataset

Ten random train/test splits of the same data are **not** ten independent runs:
they share examples. `t_interval`, `paired_difference` and `sign_flip_test`
assume independence, so their intervals are too narrow and their p-values too
small. Use `corrected_resampled_interval(differences, n_train, n_test)`, which
applies Nadeau and Bengio's correction (Machine Learning 52, 2003; formula taken
from the [correctR vignette](https://cran.r-project.org/web/packages/correctR/vignettes/correctR.html),
the paper itself was not opened), and say that you did. For a p-value use
`corrected_resampled_test`, then `holm` across comparisons. Runs that differ only in
seed on a fixed split do not need it, but then say the claim is about that split.

## How many runs

- Bouthillier et al. estimate about 29 paired runs to detect P(A>B) = 0.75 with
  5% false positive and false negative rates.
- Agarwal et al. (2021) note 3-10 runs is common in deep RL and often too few.
- With 10 or fewer, show every run, use a t-based interval, and word the
  conclusion as provisional. Percentile bootstrap intervals are too narrow there.
- If the interval is too wide to decide, add runs; do not call it "no effect".
- Never pick the best seed. Never report the best score seen during training as
  the test result.

## What to report

- Central value, spread or interval, and n, every time. State whether "±" means
  SD (spread of runs), SE or a 95% confidence interval (uncertainty of the mean).
- Prefer intervals on the effect (the difference) to two separate intervals.
  Overlapping intervals do not by themselves show "no difference".
- Across several tasks or datasets: per-task results, plus an aggregate robust
  to outliers such as the interquartile mean (`iqm`) with a bootstrap interval
  stratified by task (resample runs within each task).
- `probability_of_improvement` says how often a run of A beats a run of B.
- Report failed or diverged runs and how they were counted.

## Comparing methods

- **Pair** runs: same split and seed for A and B, then `paired_difference`.
- One dataset, two methods: interval on the paired difference; `sign_flip_test`
  if a p-value is wanted.
- Two methods over many datasets: Wilcoxon signed-ranks test. Several methods
  over many datasets: Friedman test with a post-hoc test, shown as a critical
  difference diagram (Demšar, 2006). Use `scipy.stats` for these.
- Many comparisons: adjust (`holm` for p-values, a Bonferroni level for
  intervals) or label results unadjusted, and say how many were made in total.
- Include the strong cheap baseline for the problem, not only the weakest one.
  "Use method B" is misleading if an untested simple method is likely better.
- Separate statistical from practical size. State the smallest difference that
  would matter, preferably before looking.

## Tuning and budgets

- Give each method the same search budget, or show the difference.
- Report trials, ranges, search method, selection criterion and chosen values
  (Dodge et al., 2019). Random search is easier to reproduce than manual tuning.
- If the ranking could depend on budget, plot best validation score against
  number of trials for each method.
- Select on validation data only.
- Say how ties on the validation score were broken. With small validation sets
  ties are common; check the conclusion does not depend on that choice, or on
  one validation split (cross-validation is steadier).

## Leakage

Kapoor and Narayanan's eight types. Check each:

1. No separate test set.
2. Preprocessing (scaling, imputation, resampling) fitted before the split.
3. Feature selection using test data.
4. Duplicates across train and test.
5. Illegitimate features (a proxy for the label, or unknown at prediction time).
6. Temporal leakage (training on data later than the test data).
7. Non-independent train and test (same patient, user, document, scene).
8. Test distribution does not match the population the claim is about.

For pretrained or LLM models, also ask whether the test data could have been in
training data, and say if that cannot be ruled out.

A suspiciously large gain is a bug until shown otherwise.
