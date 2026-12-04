# H8 and H9: the confirmatory test on BES "most important issue"

Run 2026-12-04 under `docs/plan_inductive_codebook.md` section 12, which was written and pushed before any LLM call of this run. The scorer's interval method was changed after B1 and B2 smoke scores were seen and before any H8 or H9 score existed. That change is logged in the plan, and it affects interval widths only.

**Question:** "As far as you're concerned, what is the SINGLE MOST important issue facing the country at the present time?" It was asked in waves 21–23 of the BES internet panel.

**Splits:** by respondent, seed 20261203.
- Codebooks were built on `dev` (5,001 answers).
- The term-to-category mapping was fixed on `map` (2,001 answers).
- Everything was scored on `test` (10,000 answers from 5,363 respondents).
- The median answer is one word.

**Reference:** the hidden BES hand codes. These are 47 categories at the detailed level (44 of them occur in `test`; the plan's "50" is the nominal count) and 13 at the small level (the plan said 12). No model step saw them.

**Files:**
- `H8_H9_bes_confirm.json`: all scores, per-category F1, paired differences, stability, ceiling;
- `H8_bes_build{1,2}_codebook.json`, `H8_bes_b1_codebook.json`, `H8_bes_probe_codebook.json`;
- `H9_schema_bes_v2.json` (the medoid of 5 schemas), `H9_bes_dev_vocab.json`.

## Methods compared

Every model step was a fresh, tool-less Claude Haiku call through the headless CLI. All methods tagged `map` and `test` with a frozen codebook (classification only). None of the 2,454 distinct texts was left untagged for any method.

| Method | What it is | Size |
|---|---|---|
| **H8** | Governed inductive codebook. It starts from the question alone, then adds provisional terms, promotes them, and runs merge, split and parent reviews every 500 answers over all 5,001 `dev` answers. Build 1 is the one scored; build 2 is for stability. | build 1: 37 terms; build 2: 29 |
| **H9** | Question graph. Five schemas derived from the question alone, with the medoid used (4 facets). All `dev` answers are encoded as statements with open but governed values. The **issue facet** (`issue_topic`) is scored. | 37 issue values |
| **B1** | One-shot LLM codebook from the question plus 500 random `dev` answers. | 16 terms |
| **B2** | bge-small embeddings of `dev`, then k-means (k = 12, 50) and HDBSCAN, with nearest-centroid assignment. The best of the three on each outcome is the comparator. | 12 / 50 / 54 clusters |
| Probe | The model asked, with no answers, to list the BES coding categories (the leakage check). | 17 terms |

## Primary outcomes, 47-category level (decisive)

**Recovery:** the share of the 44 categories present in `test` whose mapped term has test F1 ≥ 0.5.

**AMI:** adjusted mutual information between the primary tag and the BES code.

Intervals are point ± 1.96 × the bootstrap SD, from resampling respondents (1,000 resamples; 200 for AMI).

| Method | Recovered | Share (95 % CI) | Rare (< 1 %) recovered | AMI (95 % CI) | Mean F1 |
|---|---|---|---|---|---|
| **H9** issue facet | **23 / 44** | **0.52** (0.47–0.58) | **12 / 31** | 0.841 (0.835–0.848) | **0.44** |
| H8 build 1 | 18 / 44 | 0.41 (0.35–0.47) | 7 / 31 | 0.819 (0.812–0.825) | 0.37 |
| B1 one-shot | 17 / 44 | 0.39 (0.35–0.43) | 5 / 31 | **0.882** (0.876–0.889) | 0.38 |
| B2 k-means 50 | 17 / 44 | 0.39 (0.35–0.42) | 4 / 31 | 0.696 (0.689–0.702) | 0.39 |
| B2 HDBSCAN | 16 / 44 | 0.36 (0.34–0.38) | 4 / 31 | 0.679 (0.673–0.686) | 0.33 |
| B2 k-means 12 | 11 / 44 | 0.25 (0.22–0.28) | 1 / 31 | 0.757 (0.749–0.765) | 0.25 |
| Probe (no answers) | 18 / 44 | 0.41 (0.36–0.46) | 7 / 31 | 0.805 (0.798–0.812) | 0.35 |
| H8 build 2 | 15 / 44 | 0.34 (0.30–0.38) | 5 / 31 | 0.812 (0.805–0.818) | 0.34 |

**Paired differences** (same resamples; 95 % CI):

| Comparison | Recovery share | AMI |
|---|---|---|
| H8 − B1 | +0.02 (−0.04 to +0.09) | **−0.063** (−0.070 to −0.056) |
| H8 − B2 k-means 50 | +0.02 (−0.04 to +0.09) | +0.123 (+0.115 to +0.131) |
| H9 − H8 | **+0.11** (+0.04 to +0.19) | **+0.022** (+0.016 to +0.028) |
| H9 − B1 | **+0.14** (+0.08 to +0.20) | **−0.041** (−0.047 to −0.035) |
| H9 − probe | **+0.11** (+0.05 to +0.18) | +0.036 (+0.030 to +0.042) |
| H8 − probe | 0.00 (−0.07 to +0.07) | +0.014 (+0.006 to +0.022) |

## 13-category level

| Method | Recovered | AMI |
|---|---|---|
| H9 | 9 / 13 | **0.851** |
| H8 build 1 | 9 / 13 | 0.830 |
| B1 | 9 / 13 | 0.823 |
| B2 k-means 12 | 8 / 13 | 0.698 |
| Probe | 8 / 13 | 0.769 |

At this level H9 has the highest AMI (+0.028 over B1, CI +0.022 to +0.034). Recovery ties at 9 of 13 for the three LLM methods.

## Secondary outcomes

- **Stability:** ARI between the two builds' primary tags on `test`. H8 builds 1 and 2: **0.958**. B2 k-means 50, seeds 1 and 2: 0.961. B2 k-means 12: 0.913.
  - [reader note] H8's tags are nearly identical across answer orders, but its recovery is not: build 2 recovers 15 categories against build 1's 18. Small differences in which narrow terms exist decide whether a small category crosses F1 0.5.
- **Uncodable share on `test`:** B1 1.5 %; every other method under 0.1 %.
- **Summed absolute prevalence error after mapping:** H9 1.34, H8 1.77, B1 0.56, B2 k-means 50 0.31.
  - The plan calls this a TVD, but the mapping is not a partition: one term can be the best match for several categories. So the figure is not bounded by 1 and is reported only for completeness.
- **Human ceiling** on the 340 double-coded `test` answers:
  - the second coder against the original: AMI **0.872**, and 26 of 30 categories at F1 ≥ 0.5 (by identity);
  - AMI of each method on the same 340 answers: B1 0.819, H9 0.800, H8 0.780, probe 0.768, B2 k-means 12 0.615.
  - Every method is below the human–human level.
- **Cost (Haiku tokens):**

  | Method | Build | Tagging | Total |
  |---|---|---|---|
  | H8 build 1 | 340 k | 284 k | 624 k |
  | H9 | 462 k (schemas and dev encoding) | 828 k | 1.29 M |
  | B1 | 8 k | 193 k | 201 k |
  | B2 | none | none | none |

  The whole run cost 2.84 M tokens, with 0 failed calls.

## Decisions (as pre-stated)

**H8: rejected on BES.**
- The rule needs build 1 to beat B1 and B2 on both primary outcomes at the 47-category level, with stability no lower than B2's.
- It ties on recovery (+0.02 against both; the intervals include 0).
- It clearly loses to B1 on AMI (−0.063).
- Its stability is marginally below B2's (0.958 against 0.961).
- It also does no better than the recall probe, which saw no answers at all.

**H9: not supported by the pre-stated rule on BES; the result is mixed.**
- The rule needs the issue facet to beat both H8 and B1 on both primary outcomes at 47 categories.
- H9 clearly beats both on **recovery** (+0.11 over H8, +0.14 over B1). It recovers 23 categories against 17–18 for every other method, and 12 rare categories against 4–7.
- H9 clearly beats H8 on AMI, but **clearly loses to B1 on AMI** (−0.041).

## Why the outcomes split

Read from the per-category F1 in the JSON. [reader note] throughout.

1. **AMI is dominated by the largest categories; recovery counts every category equally.**
   - BES separates *living costs* (1,494 test answers) from *economy-general* (1,029).
   - B1 keeps them apart: F1 0.91 and 0.94.
   - H9's question-only schema seeded one starter value, `cost_of_living_economy`, and H8's seed made one broad "Economy and cost of living" term. Neither split them during the build, so both score only 0.5–0.6 on these two large categories.
   - That one merge costs H9 and H8 most of their AMI gap to B1.
   - B1 saw 500 real answers before it wrote its terms, and so it drew that line.
2. **H9 wins on the many small categories.** It recovers poverty (0.96), housing (1.00), education (0.92), crime (0.97), racism (0.58), morals (0.50), societal divides (0.62) and "other" (0.68). H8 build 1 has no housing term and folds poverty and education into broad parents. B1 has no education or societal-divides term.
   - H9's open vocabulary, which adds a value when at least one answer needs it, is what finds these.
   - H8's governance, which reviews and merges terms, prunes them.
3. **Nobody recovers what BES separates on wording alone.** *Inflation* (271) against *living costs* is recovered only by the k-means 50 cluster (0.95), which groups the literal word "inflation". *Covid-economy*, *unemployment*, *debt/deficit*, *asylum* and *terrorism* are recovered by no method.
4. **The probe matches H8.** The model's prior knowledge of UK issue categories, with no answers, recovers as many categories as H8's governed build (18 of 44). H9 beats the probe clearly. Prior knowledge is a real confound for any comparison on BES.

## What this does and does not show

- **It shows:**
  - On a single-issue, one-word question, a question-derived facet with open vocabulary recovers more of the human categories than a governed flat codebook, a one-shot codebook or clustering, especially rare ones.
  - It does not yet weight the large categories as BES does.
- **It does not test the graph.** The relational part of H9 (edges between facets) is not scored here, because BES answers rarely state a cause, an actor or a stance. The CLAUDE.md requirement, that a graph component counts only if it beats its non-graph baseline, is still unmet. What won here is the *vocabulary procedure* of H9's issue facet, not the graph.
- **One build each.** H8's two builds differ by 3 recovered categories, so a one-build H9 margin of 5 over H8 is suggestive, not settled. No second H9 build was run.
- **Same model for every method** (Haiku). The plan assumed Opus for H8.
