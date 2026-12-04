# H9cx: extended facets plus chain links (run 8)

Run 2026-12-04 under `docs/plan_question_graph.md` section 16. The method, outcome and rule were written and pushed before any code or model call.

**Files:**
- `H9cx_narr_stepF.json`: all arms on test answers 401–600, alignment maps, chain counts and the exploratory shared-map check;
- `H9cx_narr_reliability.json`: facet and link α;
- `H9_narr_combined300.json`: the site graph (300 `dev` answers).

## 1. What was run

- **Schema.** Run 6's schema, unchanged: causal factor, responsible party, perceived motive and policy instrument, with their 3 relations. Plus the v3 *leads to* relation from causal factor to itself, worded as in the v3 medoid.
- **Vocabulary.** Run 6's final vocabulary, frozen. With no new values, all batches could run in parallel: 36 calls in about 5 minutes, against about 35 minutes for a sequential build.
- **Encoder.** The v3 link rule: link two statements only where the answer states the connection in words.
- **Data.**
  - Site graph: 300 `dev` answers (299 coded). 46 of them (15 %) carry 63 links.
  - Test: the same `test` answers 401–600 as section 15. Run 6 was also frozen-encoded on them, with its own prompt and no links.

## 2. Reliability (50 answers re-encoded)

| | α |
|---|---|
| causal_factor | 0.78 |
| responsible_party | 0.87 |
| perceived_motive | 0.81 |
| policy_instrument | 0.88 |
| **links** | **0.39** |

- **Links fail the 0.667 gate.** Only 8 and 6 of the 50 answers had a link in the two encodings, so the estimate rests on very few cases. In section 15 it was 0.70 with 12 and 8.
- **The four facets all pass**, and stay reliable under the v3 encoder.

## 3. Step F, all arms on the same 200 answers

Agreement alignment: two calls per arm, and a value or direction counts only if both agree. Edge F1, pooled; 95 % percentile bootstrap, 2,000 paired resamples.

| Arm | Schema | Graph F1 | Star F1 | Chains recovered (of 151) |
|---|---|---|---|---|
| 4 | question only | 0.643 | 0.610 | 42 |
| 6 | extended | **0.665** | 0.632 | 43 |
| 7 | chains (v3 re-derived) | 0.648 | 0.612 | 53 |
| 8 | extended + chains | 0.643 | 0.613 | 37 (14 of 17 link edges right) |

| Difference | Point | 95 % CI |
|---|---|---|
| **Primary: run 8 graph − run 6 graph** | **−0.022** | **−0.055 to +0.008** |
| Run 8 graph − its star | +0.029 | +0.010 to +0.051 |
| Run 6 graph − its star (section 14's pass, now under agreement alignment) | +0.034 | +0.013 to +0.057 |
| Run 8 − run 4 | 0.000 | −0.036 to +0.035 |
| Run 8 − run 7 | −0.005 | −0.043 to +0.032 |
| Run 8 links ablation (exploratory: graph with vs without its links) | +0.012 | +0.002 to +0.024 |

**Decision under the pre-stated rule: links do not count.** The primary interval includes 0, and link α is 0.39.

## 4. Why run 8 scores below run 6 [reader note]

The cause is the alignment, not the links or the encoder.
- **The two runs share a vocabulary, but each had its own alignment calls.** Those calls treated 4 of the 62 values differently.
- **The decisive value is again *demand / stimulus spending*.** Run 6's two calls agreed on *government spending*. Run 8's two calls disagreed, so the agreement rule sent it to none, and its chain edges disappeared.
- The other three values that differ are *Federal Reserve*, *self-enrichment* and *support withdrawal*.

**Exploratory check, not pre-stated.** Scoring both runs with run 6's value map, which is possible because the vocabulary is the same:

| Same-map difference | Point | 95 % CI |
|---|---|---|
| Run 8 − run 6 | +0.006 | −0.016 to +0.026 |
| Run 8 − run 8 without links | +0.007 | −0.004 to +0.019 |
| Run 8 − its star | +0.034 | +0.012 to +0.058 |

With a shared map, the combined run is slightly ahead of run 6, and the links add a little, but neither difference is clearly above 0.

## 5. What this shows [reader note]

1. **The extended schema is the best graph so far.** Run 6 has the highest graph F1 (0.665). It beats its star under the stricter agreement alignment (+0.034), so section 14's pass survives.
2. **Links are precise but rare and unreliable.** 14 of the 17 link edges match a reference chain. But about 15 % of answers get one, and link α swings between 0.70 and 0.39 across two 50-answer checks. At this rate, links cannot move pooled F1 by more than about 0.01.
3. **The pre-stated design had a flaw.** Arms that share a vocabulary should share one value map; otherwise alignment noise dominates a difference of about 0.01. Any further test of links should fix the map once and use more answers with links.
4. **A frozen vocabulary is fast and seems harmless.** Run 8's frozen encoding with run 6's map scores like run 6's own, at about a seventh of the wall-clock time.

**Cost:** 966 k Haiku tokens over 36 calls; no failed calls.
