# H8 milestone 2 pilot on NHS patient feedback (run 1)

Run 2026-12-03, following `docs/plan_nhs_pilot.md`. Question: the NHS Friends and Family Test follow-up "How could we improve?" / "What could we do better?". Seed from the question, then the first 500 dev answers in batches of 100 distinct texts, then one review, then pause. **Nothing was scored:** the reference labels were not loaded. The LLM steps were done by fresh Claude Haiku sub-agents, one per step, using the file protocol of the BES pilot. All 7 agents made exactly two tool calls.

The frozen codebook is in `H8_nhs_m2_pilot_codebook_v2.json`, with terms, rules and the full change log. Aggregate tag counts are in `H8_nhs_m2_pilot_counts.json`. No answer text is committed.

## What happened

| Step | Kind | Result |
|---|---|---|
| 001 | seed (question only) | 5 terms: Waiting and access; Staff and care quality; Facilities and environment; Information and communication; No suggestion or praise |
| 002–006 | tag, 5 batches (407 distinct texts for 500 answers) | 17 terms added (4, 3, 4, 4, 2), **0 refused** |
| 007 | review at 500 | 8 auto-promotions; 10 merge flags, 1 split flag, 1 parent group, 1 uncovered cluster and 1 rule reference flagged. All merges, the split and the parent group were kept; the uncovered cluster was left as is; 1 rule was rewritten |

The codebook is now v2: 22 live terms (13 active, 9 provisional), 7 of them one level below a top-level term. Answers carry 1.11 tags on average, and 48 of the 500 have more than one.

| Primary tag | n (of 500) |
|---|---|
| No suggestion or praise | 253 |
| Waiting and access | 68 |
| Uncodable | 49 |
| Staff and care quality | 48 |
| Transport timing and journey (under Waiting) | 18 |
| Information and communication | 14 |
| Facilities and environment | 11 |
| Unrelated or out-of-scope comment | 8 |
| 15 further terms | 1–4 each |

## Findings

1. **Compared with BES, the seed did better and the answers repeat far less.**
   - The question names the setting (an NHS service), and the five seed terms are all used: Waiting, Staff and Information each by 22 or more answers.
   - In contrast with BES, no top-level theme was missing from the seed. Growth came as narrower children (Transport timing under Waiting; Follow-up and discharge decisions, and Involving family, under Staff) and as small new themes.
   - 500 answers had 407 distinct texts, against 206 for BES, so the builder could not lean on repeated one-word answers.
2. **Half the answers make no suggestion.** 253 of 500 have "No suggestion or praise" as their primary tag. The split detector found two clean groups inside that term: "nothing / can't think of anything" against praise ("very good", "all been great"). The reviewer kept them together because neither group suggests anything. That is defensible for this question, but if the reference separates praise from non-answers it will cost category recovery. This is a real choice the full run will test, and it is recorded in the log.
3. **Many small provisional terms.** 9 terms have 1 or 2 answers each, for example "Close or overhaul the service" and "Placement with suitable peers". Longer answers raise specific points, and the tagger proposes a term for each. The retire rule (no use in 2 reviews) will prune those nobody else shares. The saturation rate is 17 new terms per 500 answers, against the stopping rule of fewer than 2 per 1,000, so the codebook is far from saturated.
4. **The merge and parent thresholds are too loose for longer answers too** (BES finding 4, now on both datasets). There were 10 merge flags, all rightly kept separate, and the parent group again held almost every top-level term. The thresholds are quantiles of the similarity between single answers. Term centroids are averages and sit closer together, and multi-tagged answers raise co-tag overlap. Proposed fix before the full runs: calibrate merge and parent thresholds on centroid pairs of randomly permuted tag assignments, which are label-free and dev only.
5. **The forward-reference fix and the new rule check worked, with one false positive.**
   - No proposal was refused; in the BES pilot, 1 was refused because of the forward-reference bug.
   - The rule check flagged one include rule. It had matched the plain phrase "told to go to urgent care", not a term name. The reviewer rewrote the rule anyway, harmlessly.
   - Narrowing the check to exclude rules, where routing to other terms is written, would remove this case.
6. **Uncodable answers are mostly form placeholders.** Of the 49 uncodable answers, the examples shown were "did not answer" and "couldn't". The tagger treated these as non-answers. The prompt says "don't know"-type answers should get a term, and the reviewer decided this cluster is a placeholder, not a theme.
7. **Sensitive content.** One answer in batch 005 describes suicidal thoughts. The tagging agent flagged it. The dataset is public, already published and anonymised, and its labellers coded safeguarding separately. No action is possible or needed here beyond not reproducing the text, and none is committed. The induced codebook has no safeguarding term yet, so this is something to watch in scoring.
8. **Cost.**
   - Requests totalled 129.5 KB (about 32k input tokens) and replies 27 KB (about 7k output tokens), roughly 3.5 times BES per 500 answers.
   - At Opus 5.5 API prices that is about $0.27 before thinking.
   - The sub-agents used 75k–94k tokens each, 610k in all for 7 agents.
   - A full build on the 1,500 dev answers would need about 15 tag batches and 3 reviews.

## Before the full runs (needs a go-ahead)

- Calibrate the merge and parent thresholds on centroids (finding 4), for both datasets.
- Narrow the rule check to exclude rules (finding 5).
- Then build the scoring module, which needs multi-label scoring for NHS, and run the full builds and baselines.
