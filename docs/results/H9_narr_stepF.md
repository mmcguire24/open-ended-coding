# H9 step F: does the graph recover the hand-coded causal links? (inflation narratives)

Run 2026-12-04 under `docs/plan_question_graph.md` section 13.4. The outcome, the baseline and the rule were written before the run. The scores are in `H9_narr_stepF.json`, along with the full alignment map.

**Data:** the first 200 `test` narratives (order seed 1), encoded with the question-only schema v2 and the CLI encoder (run 2).
- 22 cause values and 5 responsible-party values.
- 447 statements; 5 answers uncodable.

**Reference:** the authors' hand-coded causal graphs (`dag_code`).
- 181 of the 200 answers have one, with 532 directed edges between them.
- 138 of those edges are *chains*: edges that do not end at "price increase" (pi).

**Alignment:** one fresh call that saw only the value labels and definitions, the schema's single relation and the 18 node names. It saw no answers and no codes.
- It mapped 12 of 27 values to a node; 15 map to none.
- It judged the one relation, *cause is attributed to party*, as effect → cause. So the party is drawn as the cause of the factor, e.g. government → energy prices.
- A second, independent alignment agreed on 93 % of values and on the relation, and gives the same result (difference −0.013).

## Primary outcome (pre-stated)

Edge-level F1, pooled over the 200 answers; answers with no reference graph count with empty sets. The interval is a 95 % percentile bootstrap over answers (2,000 resamples).

| | Precision | Recall | F1 (95 % CI) |
|---|---|---|---|
| **Induced graph** | 0.64 | 0.46 | 0.535 (0.490–0.576) |
| **Star baseline** (same nodes, every node → pi) | 0.67 | 0.46 | 0.548 (0.508–0.586) |
| **Difference** (graph − star) | | | **−0.013 (−0.029 to +0.002)** |

**Decision: the graph does not count as a result.** The rule needs the interval to lie above 0. It includes 0, and the point estimate is negative. This holds under both alignments.

## Secondary outcomes

- **Nodes:** precision 0.75, recall 0.59.
- **Chain-edge recall:** 11 of 138 (8 %). The star scores 0 here by construction.
- **Induced chain edges:** 52 were drawn, and 11 were right (21 %).
- **Values mapped to none:** 15 of 27. Most are real causes with no matching node, such as wages, trade, currency, climate, housing and immigration.

## Why the graph did not help [reader note]

1. **The question-only schema has no cause → cause relation.**
   - Its one relation links a cause to the *party blamed*.
   - The reference's chains are mostly cause → cause: Covid → supply (23 missed), Covid → supply chains (19), Covid → labour shortage (18), labour shortage → supply chains (10).
   - H9 cannot draw any of these, because the schema step never proposed a relation between two causes. The question ("what caused inflation?") invites a list of causes, not a chain.
2. **Attribution edges are right when the mapping is concrete.**
   - Government → energy prices was drawn 11 times and was right 10 times.
   - Government → demand was drawn 31 times and was never right. The alignment mapped *stimulus spending* to "demand in general", while the coders file it under "government spending" (government → government spending, 11 missed).
   - That single mapping choice costs the graph its precision. It sits in the alignment, not the encoding, and both alignments made it.
3. **The star is strong here,** as the plan expected: about half of the reference graphs are pure stars. To beat it, a graph must add chains, and this schema cannot.

## What this does and does not show

- **It shows** that on the one dataset with gold relations, H9's question-derived relation adds nothing over a flat list of mapped causes. The edges it adds are mostly attribution edges, and one alignment choice makes most of them wrong.
- **It does not show** that a graph cannot help. A schema with a cause → cause relation might. But adding one now would be a change made after seeing this result, and would need fresh `test` answers and a new pre-stated rule.
- **Limits:**
  - 200 answers;
  - one encoding run;
  - an alignment made by the model (published in the JSON);
  - Haiku for every step.

**Cost:** 140 k tokens to encode the 200 answers (8 calls) and 12.8 k for the 2 alignment calls.

**Scorer fix made during the run:** value ids repeat across facets (T001 is both a cause and a party). The alignment replies keyed them as `facet:id` and `facet/id`, and the first scorer read bare ids, so it mapped nothing. The scorer now reads facet-scoped keys. No model call was repeated, and the rule and the data are unchanged.
