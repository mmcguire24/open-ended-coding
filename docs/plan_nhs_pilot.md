# Plan addendum: H8 pilot on NHS patient feedback (longer answers)

Written 2026-12-03, before any LLM call on this dataset. Everything not stated here follows `docs/plan_inductive_codebook.md` (including its deviation log: respondent splits, calibrated thresholds, distinct texts tagged once, sub-agent LLM steps, forward references).

## Why

BES "most important issue" answers are mostly one word (1,249 distinct texts in 5,001). The builder has not yet been tested on answers that are sentences and raise several points.

## Data

`datasets/v6framework_230831.csv` from github.com/The-Strategy-Unit/pxtextmining (commit ba6c0a2, 2025-01-27; see `data/datasets.md`). Only the comments answering the "could improve" follow-up, in its two wordings, which pxtextmining's own `q_map` treats as one question: "How could we improve?" and "What could we do better?". This leaves 3,384 non-empty comments from 3,384 respondents (2 trusts). Median 7 words, 90th percentile 32.

`INDUCE_DATASET=nhs` selects it. The builder loader returns id, respondent and text only. The v6 framework labels (multi-label, one-hot) and sentiment are read only by `load_reference()`, for scoring.

## Question given to the seeder

> How could we improve? (Asked of patients after they used an NHS service, as the follow-up to the NHS Friends and Family Test rating; some services word it "What could we do better?")

The bracketed context is what every respondent saw on the form (the service and the FFT rating question), not anything taken from the answers or the coding framework. It is the NHS counterpart of BES naming "the country".

## Splits (respondent level, seed 20261203)

dev 1,500 (1,187 distinct texts) · map 500 · test 1,384.

## Thresholds (label-free, dev only, same quantiles as BES)

merge 0.728 (q97), parent 0.632 (q85), uncovered 0.656 (q90); random-pair median 0.525. Embedding max length raised from 64 to 256 tokens for longer answers.

## Pilot (milestone 2 on this dataset)

Run 1: seed, the first 500 dev answers in batches of 100 distinct texts, one review, then pause. LLM steps are done by fresh Claude Haiku sub-agents with the file protocol of the BES pilot. Nothing is scored.

New in this pilot (also applies to later BES runs): the review flags include/exclude rules that name a term that does not exist (`review.dangling_rule_refs`), and the reviewer may rewrite them (`Codebook.set_rule`, logged).

## Pre-stated outcome for the full test (not run in the pilot)

Same as plan section 7, adapted to multi-label reference codes:
- category recovery: share of v6 labels, and of the 10 major categories, for which some induced term or subtree has F1 >= 0.5 on `test`, mapping fixed on `map`, using all induced tags against all reference labels;
- adjusted mutual information between the induced primary tag and the reference's first-listed label (column order);
- baselines B1 and B2 as in the plan.

There is no second human coder in this dataset, so there is no human-human ceiling.

## Deviation log

1. **Run 1 extended from 500 to all 1,500 dev answers** (user request, 2026-12-03). Same code and thresholds, apart from item 2. Results: `docs/results/H8_nhs_dev1500.md`.
2. **Builder fixes during the run, with an exact replay.** At the review at 1,000, the review's own new terms could not refer to each other or to the term being split. The fallback rule then mis-assigned 99 answers. The fix: review references are resolved, and refused review terms no longer reassign answers. Run 1 was then rebuilt by replaying all 12 saved replies; each regenerated request was byte-identical to the original. Re-tags are now batched at 100 distinct texts. Two later fixes (the text cache after an uncovered assignment, and omitted answers going back on the re-tag queue) came after the run and do not change its data.
3. **Example answers are published** for each induced term (`analysis/h8_examples.py`; both datasets are public). The fixed selection rule and its filters are stated in the results file.
