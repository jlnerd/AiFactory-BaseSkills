# Sources and standards

## Contents
- Reporting checklists
- Scholarship and documentation
- Statistics and validity
- Figures, theming and review
- Checklist coverage by section

All links were opened in December 2026 unless noted. Checklists change: use the
venue's current version.

## Reporting checklists

- **REFORMS.** Kapoor et al., "REFORMS: Consensus-based Recommendations for
  Machine-learning-based Science", Science Advances, 2024.
  [Project](https://reforms.cs.princeton.edu/), [arXiv](https://arxiv.org/abs/2308.07832).
  32 items in 8 modules: study goals, computational reproducibility, data
  quality, preprocessing, modeling, leakage, metrics and uncertainty,
  generalizability and limitations.
- **NeurIPS Paper Checklist.** [Guidelines](https://neurips.cc/public/guides/PaperChecklist)
  (2026 edition): claims, limitations, reproducibility, code and data access,
  experimental setting, statistical significance, compute, ethics, licences,
  declaration of LLM usage, and more. Error bars must say what varies, how they
  were computed and whether they are SD or SEM.
- **ML Reproducibility Checklist v2.0.** Pineau, 2020.
  [PDF](https://www.cs.mcgill.ca/~jpineau/ReproducibilityChecklist.pdf). Data
  splits and exclusions, dependencies, hyperparameter ranges and selection,
  number of runs, defined statistics with variation, runtime, infrastructure.

## Scholarship and documentation

- Lipton and Steinhardt, [Troubling Trends in Machine Learning Scholarship](https://arxiv.org/abs/1807.03341),
  2018: explanation mixed with speculation; unidentified sources of gains;
  decorative mathematics; misused language.
- Mitchell et al., [Model Cards for Model Reporting](https://arxiv.org/abs/1810.03993),
  FAT* 2019. Add these fields if the report releases a model.
- Gebru et al., [Datasheets for Datasets](https://arxiv.org/abs/1803.09010),
  CACM 2021. Use if the report introduces a dataset.

## Statistics and validity

- Bouthillier et al., [Accounting for Variance in Machine Learning Benchmarks](https://arxiv.org/abs/2103.03098), MLSys 2021.
- Agarwal et al., [Deep RL at the Edge of the Statistical Precipice](https://arxiv.org/abs/2108.13264), NeurIPS 2021.
- Demšar, [Statistical Comparisons of Classifiers over Multiple Data Sets](https://jmlr.org/papers/v7/demsar06a.html), JMLR 7, 2006.
- Nadeau and Bengio, Inference for the Generalization Error, Machine Learning 52,
  2003, via the [correctR vignette](https://cran.r-project.org/web/packages/correctR/vignettes/correctR.html)
  (paper not opened).
- Dodge et al., [Show Your Work](https://arxiv.org/abs/1909.03004), 2019.
- Kapoor and Narayanan, [Leakage and the Reproducibility Crisis in ML-based Science](https://arxiv.org/abs/2207.07048), 2022.

## Figures, theming and review

- Rougier, Droettboom and Bourne, [Ten Simple Rules for Better Figures](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1003833), PLOS Comp. Biol., 2014.
- GitHub Docs, [Quickstart for writing](https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/quickstart-for-writing-on-github): `<picture>` with `prefers-color-scheme`.
- Mermaid, [Theming](https://mermaid.js.org/config/theming.html).
- Li et al., [Unveiling the Merits and Defects of LLMs in Automatic Review Generation](https://arxiv.org/abs/2509.19326),
  2025 (abstract): LLM reviewers underperform at identifying weaknesses and at
  adjusting to paper quality. This is why review.md narrows each reviewer's job.

## Checklist coverage by section

| Report section | REFORMS | Also |
|---|---|---|
| Summary, Question | 1a-1c | NeurIPS claims |
| Data, leakage table | 3a-3g, 4a-4c, 6a-6c | Datasheets |
| Models, Training and tuning | 5a-5f | Dodge; Pineau hyperparameters |
| Evaluation protocol, Results | 7a-7c | Bouthillier, Agarwal, Demšar |
| Analysis | | Lipton and Steinhardt |
| Limitations | 8a-8b | NeurIPS limitations |
| Reproducibility | 2a-2e | NeurIPS compute; Pineau code |

Not covered by the template; add when they apply: ethics and societal impact,
safeguards for released models, human subjects and ethics-board approval,
licences of assets, and disclosure of LLM use.
