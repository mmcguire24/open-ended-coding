# Assessment of the founding memo, and competing methods

Written 2026-12-03 against `docs/memo_2026-12-02.md`. Results quoted here come from `sim/prevalence.py` (seed 1, saved in `docs/results/prevalence_sim_seed1.txt`).

## 1. What the memo gets right

- It separates discovery, classification and measurement validation, and refuses to treat clusters or single human codes as ground truth.
- Its novelty claim is already narrow (section 11.4): a versioned, evidence-linked graph of the coding process, tested for incremental value over strong baselines.
- It names the right baselines for targeted review (He & Schonlau 2022) and prompt construction (HALC).
- It points at the right estimand problem: high accuracy does not imply unbiased prevalence (section 7).

## 2. Citation check

All 15 works cited in the memo resolve in OpenAlex with matching titles and authors (`lit/papers.json`). Small corrections:

- He & Schonlau, "A Model-Assisted Approach..." (JSSAM 10(2)): first published online 2021.
- Pietsch & Lessmann (J. Business Analytics 1(2)): first published online 2018.
- HALC: Reich, Thoms & Schrimpf (2026), *Communication Methods and Measures*. The memo gives no authors or venue.
- Kosmajac et al. (2020) is in ICDM Workshops, doi:10.1109/icdmw51313.2020.00088.

## 3. The main gap in the memo: estimation is a solved-ish problem it treats as open

Section 7 says a misclassification-matrix correction "may be explored". There is a mature literature on exactly this, with guarantees, that the memo does not cite:

| Method | What it gives | Ref |
|---|---|---|
| Prediction-powered inference (PPI) | Unbiased estimate + valid CI from machine codes on all cases plus gold codes on a random subsample | Angelopoulos et al. 2023, *Science* |
| PPI++ | Power-tuned PPI, never worse than gold-only asymptotically | Angelopoulos, Duchi & Zrnic, *Ann. Appl. Stat.* 2026 (arXiv 2023) |
| Design-based supervised learning (DSL) | Same idea for LLM labels in social-science regressions | Egami et al. 2023, NeurIPS |
| Active statistical inference | Chooses *which* cases to gold-code to minimise variance | Zrnic & Candès 2024, ICML |
| Quantification (adjusted classify-and-count, EM prior adjustment) | Prevalence from classifier output | Forman 2008; Saerens et al. 2002 |
| ReadMe | Category proportions from text without classifying individual responses | Hopkins & King 2010, AJPS |

Consequence: "coding errors distort prevalence, and here is a correction" is `partly_done`. What remains open is survey-specific: weights, subgroup contrasts with differential error, multi-label codes, error matrices that do not transport across waves, and gold codes that are themselves noisy.

## 4. What the simulation shows

Setting: 5 categories, true shares 50/25/15/8/2 %, classifier accuracy 0.931, N = 10,000 machine-coded, n = 300 randomly gold-coded, 2,000 reps.

1. **Accuracy hides prevalence bias (exact).** At 93.1 % accuracy, the rare category is overstated by 30 % in relative terms (2.0 % to 2.6 %), the 15 % category by 10 %.
2. **Differential error makes fake group differences (exact).** Two groups with identical true shares; one group's recall on category 1 drops from 0.93 to 0.80. The naive contrast shows a 3.25-point gap in two categories that does not exist.
3. **PPI removes the bias and its CIs cover** (coverage 0.93-0.95), with CIs about a third as wide as gold-only for common categories.
4. **But PPI is not free.** For the 2 % category plain PPI has higher RMSE than gold-only (0.0089 vs 0.0080), because the classifier is poor on it. PPI++ fixes the RMSE (0.0071) but its CI under-covers (0.917) at n = 300, where the category has about 6 gold cases.
5. **Naive can have the lowest RMSE** at this N and n (rare category 0.0062) because its bias is small next to sampling noise. Its reported uncertainty is still wrong, and its bias does not shrink with N.
6. **Matrix inversion is fragile** with small validation samples: singular in 66 of 2,000 reps, and twice the RMSE of PPI.

Points 4-6 are the interesting ones: the right estimator depends on n, N, the rare categories and the classifier's per-category quality. That is a decision rule worth proving.

## 5. Where a graph could still earn its place

Two routes, both testable on existing double-coded data with no new human coding.

**Route 1: better review targeting (job 3).** Under active inference the variance-optimal gold-coding probability for case i is proportional to the square root of the expected squared coding error given its features. So a graph helps estimation *exactly as much as it improves prediction of per-response coding error*. He & Schonlau (2021) found human and model errors are correlated, so the test is whether graph features (concept neighbourhood, distance to code definitions, local disagreement density) add predictive information beyond model confidence. One number decides it: variance of the active-PPI estimate at a fixed review budget.

**Route 2: codebook diagnostics (job 1).** Discovery cannot be scored by accuracy, but it can be scored by **planted faults**: take a coded dataset, merge two codes, drop a code, or split one at random, and measure whether a diagnostic (C1 uncovered, C2 overlap, C3 heterogeneity, C6 rare themes) finds the planted fault. Baselines: embedding clustering and LLM-only codebook critique.

Graph pieces that help neither route (versioning, provenance, audit trail) are good engineering and good reporting practice (Conry-Murray et al. 2024), but they are not a methodological result. Build them only as infrastructure.

## 6. Decision rule

- If graph features do not improve out-of-sample error prediction over model confidence + He & Schonlau features (H2), drop Route 1.
- If graph diagnostics do not beat embedding and LLM-only diagnostics on planted faults (H4), drop Route 2.
- If both fail, the project's contribution is the estimation track (H1, H5, H6): survey-weighted, subgroup-aware, transport-robust prevalence estimation from LLM codes, with a proven estimator-choice rule.

## 7. Caveat on "gold"

PPI is unbiased for the prevalence of whatever the gold coders would assign, not for respondents' meaning. Human-human disagreement and self-coding (Glazier et al. 2021) bound how far that gap can be ignored. Where two independent human codes exist, the gap can be bounded computationally (H5 extension).
