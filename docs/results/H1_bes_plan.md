# Plan: H1 first real-data test on BES "most important issue" (written before running)

Date: 2026-12-03

## Data

Mellon et al. (2024) replication package, Harvard Dataverse doi:10.7910/DVN/8H0WTT, CC0. Fetched by `analysis/fetch_bes_mii.sh` into `data/raw/` (gitignored; the package holds response text, which is not committed even though the licence would allow it).

- `overall_large_coded.rda`: 81,549 BES Internet Panel answers, waves 21-23, each with the original BES human code (50 categories, `label`) and codes from zero-shot LLMs (GPT-4, Claude 2, Claude 1.3, GPT-3.5, PaLM chat-bison) and supervised models (SVM, NN, DistilRoBERTa).
- `overall_sample_coded.rda`: a 1,000-answer subsample that also has an independent second human coder (`newhandcoder_label`).

## Estimand

Population = the 81,549 answers. Target = prevalence vector p of the original human code over the 50 categories, overall and by wave. The original human code is treated as gold here; section "Gold noise" measures how far that is from a second human coder.

## Machine coders

Primary: GPT-4 and Claude 2 (zero-shot; never trained on BES). Secondary: GPT-3.5, Claude 1.3, chat-bison. Supervised models are excluded from the primary analysis because their training data come from BES coded waves and may overlap the test waves.

No prompt or codebook development happens in this analysis, so there is one split only: the gold-coded validation sample (random, size n) versus the rest.

## Design

For n in {250, 500, 1000, 2000}, 1,000 repetitions: draw n answers uniformly at random without replacement as the gold sample; all other answers are machine-coded only. Estimators: naive classify-and-count (machine codes on all answers), gold-only, PPI, PPI++ (per-category power tuning). Same estimators as `sim/prevalence.py`.

## Primary outcome (fixed in advance)

For GPT-4, at n = 500:
1. Per-category bias and RMSE of each estimator against the full-sample human prevalence.
2. 95 % CI coverage of gold-only, PPI and PPI++ per category.
3. Summary: mean RMSE over categories with p >= 1 %, and over categories with 0.1 % <= p < 1 %.

## Secondary

- Same for other n and other LLMs.
- Wave contrast (W23 minus W21) for the 10 most common categories: naive versus PPI bias.
- Gold noise: on the 1,000 double-coded answers, per-category prevalence difference between the second human coder and the original code, compared with the GPT-4 vs original difference on the same answers.
