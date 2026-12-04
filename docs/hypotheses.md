# Hypotheses

Each hypothesis names one result, its strongest baseline, the outcome that decides it, and how it is checked (`proof`, `simulation`, `reanalysis_public`). None needs new surveys or new human coding. Status: `open`, `running`, `supported`, `rejected`.

| ID | Track | Hypothesis | Strongest baseline | Deciding outcome | Check | Novelty | Status |
|---|---|---|---|---|---|---|---|
| H1 | P | For survey-weighted category prevalence from LLM codes, a weighted PPI++ estimator is unbiased with valid CIs, and there is a closed-form rule (in n, N, per-category recall/precision, prevalence) for when it beats gold-only and naive in RMSE | Gold-only weighted mean; naive classify-and-count | Bias, RMSE, CI coverage by category | proof + simulation + reanalysis_public | partly_done (PPI known; survey-weighted rule new) | running: first BES test, `docs/results/H1_bes_results.md` |
| H2 | G/A | Graph-derived features predict which responses are miscoded better than model confidence plus the He & Schonlau (2022) features | He & Schonlau model-assisted error model; LLM self-reported confidence; repeated-LLM-coding disagreement | Out-of-sample log-loss / AUC for "code is wrong" on double-coded data | reanalysis_public | open | open |
| H3 | A | Active gold-coding with sampling probabilities from the H2 error model gives lower-variance prevalence estimates at fixed budget than confidence-only active inference | Zrnic & Candès (2024) active inference with model confidence; uniform sampling | Variance / CI width of prevalence at fixed review budget, coverage kept | simulation + reanalysis_public | open (depends on H2) | open |
| H4 | G | Graph diagnostics (C1 uncovered, C2 overlap, C3 heterogeneity, C6 rare themes) recover planted codebook faults (merged, dropped, randomly split codes) more often than embedding-cluster and LLM-only diagnostics | Embedding clustering (silhouette, BERTopic); LLM codebook critique | Recovery rate and false-alarm rate of planted faults | simulation on public coded data | open | open |
| H5 | P | Coding error matrices differ by respondent subgroup in existing coded data; the naive subgroup contrast is biased by (M1 - I) p1 - (M0 - I) p0; per-subgroup PPI removes it | Naive contrast; pooled-M correction | Bias of subgroup contrasts; test of M1 = M0 with multiplicity control | proof + reanalysis_public | partly_done (identity textbook; survey evidence new) | open |
| H6 | P | A correction estimated on one wave and applied to another errs by (M_old^-1 M_new - I) p; a small per-wave gold sample with PPI bounds this, with a closed-form minimum per-wave n | Transported matrix inversion; re-coding a full wave | Bias across waves; required n | proof + simulation | open | open |
| H7 | P | For multi-label codes, per-label PPI keeps label-wise validity, but co-occurrence estimates need a joint rectifier; give the estimator and its variance | Per-label naive; per-label PPI | Bias of co-occurrence rates | proof + simulation | open | open |
| H8 | G | A codebook built inductively from the question alone, under the survey-gap-graph governance rules (provisional terms, distinctness tests, logged merge/split, periodic review), recovers hidden human categories better than a one-shot LLM codebook and embedding clustering, with no worse stability across answer orders | One-shot LLM codebook (B1); embedding clustering + LLM names (B2) | Category recovery (F1 >= 0.5) and adjusted mutual information vs hidden BES codes at 50 and 12 categories; stability ARI | reanalysis_public | open | running: BES pilot (500 answers, `docs/results/H8_m2_pilot.md`); NHS run 1 over all 1,500 dev answers (`docs/results/H8_nhs_dev1500.md`), exploratory in-sample comparison with the human v6 framework (`docs/results/H8_nhs_dev1500_vs_v6.md`); plan in `docs/plan_inductive_codebook.md` |

## Already checked

- H1 on real data (BES, 81,549 answers, GPT-4 and four other LLMs): PPI with 500 gold codes cuts RMSE ~3x vs gold-only; naive inflates the W21-W23 rise in 'inflation' by 32 %; Wald CIs under-cover rare categories for every estimator; PPI++ worse than PPI at these n. `docs/results/H1_bes_results.md`.

- The exact identities behind H1 and H5 (bias = (M - I) p, spurious subgroup gap) and the unbiasedness of PPI: `sim/prevalence.py`. Findings in `docs/assessment.md` section 4.

## Splits and leakage (apply to every reanalysis)

Fix three disjoint splits per dataset before any run: codebook/feature development, prompt development, test. Graph features and prompts may only be built on the first two. Record the split seed and the primary outcome in `docs/results/<hyp>_plan.md` before running.
