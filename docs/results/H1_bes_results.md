# Results: H1 first real-data test, BES "most important issue"

Run 2026-12-03, `python analysis/bes_mii_prevalence.py` (seed 1, 1,000 reps). Plan written beforehand: `H1_bes_plan.md`. Full output: `H1_bes_gpt4_seed1.txt`.

Data: 81,549 BES Internet Panel answers (waves 21-23), 50 categories, original BES human code as gold; LLM codes from Mellon et al. (2024). 15 categories have prevalence >= 1 %, 21 have 0.1-1 %.

## Primary outcome (GPT-4, n = 500 random gold codes)

| Estimator | RMSE, p >= 1 % | 95 % CI coverage, p >= 1 % | RMSE, 0.1-1 % | Coverage, 0.1-1 % |
|---|---|---|---|---|
| Naive (GPT-4 codes only) | 0.0037 | no valid CI | 0.0008 | no valid CI |
| Gold only (500 human codes) | 0.0089 | 0.933 | 0.0022 | 0.641 |
| PPI | **0.0029** | 0.935 | 0.0016 | 0.837 |
| PPI++ | 0.0034 | 0.904 | 0.0017 | 0.580 |

## Findings

1. **GPT-4's prevalence errors are small overall but not random.** Agreement 93.8 %, total variation distance 0.041 from the human distribution. The largest relative errors: foreign affairs 1.1 % to 0.3 %, war 1.8 % to 2.6 %, inflation 2.8 % to 3.6 %. Claude 2 and Claude 1.3 make the same errors in the same direction (correlated machine errors, as in He & Schonlau 2021). PaLM chat-bison puts economy-general at 16.0 % against 9.9 %.
2. **PPI with 500 gold codes cuts RMSE by about 3x against gold-only** for common categories. It also beats naive (0.0029 vs 0.0037), but only modestly: with a good LLM, naive coding gives a good point estimate for common categories. What it lacks is any valid statement of uncertainty, and its bias does not shrink with N.
3. **Naive bias matters most for change over time.** From wave 21 to wave 23, the human-coded rise in "inflation" is 7.3 points; GPT-4 says 9.6 (32 % too large). The rise in "living costs" is 42.3 points; GPT-4 says 39.6. PPI with 500 gold codes per wave recovers both (mean 7.23 and 42.36, RMSE under 0.8 points).
4. **Standard (Wald) CIs fail for rare categories, for every estimator.** At n = 500, categories with 0.1-1 % prevalence are covered 64 % (gold only), 84 % (PPI) and 58 % (PPI++) of the time, not 95 %. Even at n = 2,000, PPI covers 94 % but PPI++ only 86 %. Example: "europe" (2.8 %) PPI coverage is 0.575, because GPT-4 rarely disagrees with humans on it. Most 500-answer gold samples contain no disagreement, so the estimated rectifier variance is zero while the true bias is not.
5. **PPI++ is worse than plain PPI here** at every n: estimating the tuning weight from a few hundred cases per category adds error and breaks coverage. The asymptotic "never worse" guarantee does not hold at these sample sizes.
6. **Some PPI intervals over-cover (1.000)** for categories GPT-4 codes almost perfectly. The target is the prevalence in these 81,549 answers (a finite population), but the PPI variance formula also counts sampling noise in the machine-coded share as if they were a sample from a larger population. For a finite-population target that term should be dropped or corrected.
7. **The human "gold" is itself noisy at nearly the same scale.** On 1,000 double-coded answers, a second human coder differs from the original code by a total variation distance of 0.032; GPT-4 differs by 0.041. Most of GPT-4's prevalence distortion is within the range of human-human disagreement; inflation (2.6 % human, 3.5 % GPT-4, 2.9 % second human) is the clearest exception.

## What this means for the hypotheses

- **H1** (survey-weighted PPI rule): supported in direction. The unweighted version works, and the estimator-choice question is real: naive vs PPI vs gold-only depends on n, the category's prevalence and the coder's per-category error rate. Two concrete open problems came out of the data:
  - **valid intervals for rare categories** under PPI (zero-disagreement samples). This is a provable, survey-relevant refinement; candidate tools are Wilson/score-type or exact intervals for the rectifier, or Bayesian shrinkage.
  - **the finite-population variance** of PPI when the target is the coded sample itself.
- **H5/H6** (subgroup and wave contrasts): the wave result (finding 3) is a first real example of naive error distorting a contrast. A per-subgroup analysis needs respondent covariates, which this package does not include (only wave).
- **H2/H3** (graph features predict errors): this dataset can be used. It has text, a second human coder for 3,000 answers, and 5+ machine coders per answer, so per-answer error labels and confidence-only baselines (agreement among LLMs) are available.

## Caveats

- Gold = original BES code, one coder per answer; finding 7 bounds how much that matters.
- Unweighted; BES weights are in the main panel files (not in this package).
- Gold samples drawn at random from the same 81,549 answers; real designs would gold-code before seeing all machine codes, which changes nothing for simple random sampling.
