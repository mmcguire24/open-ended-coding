# H9c: chains as links between statements, tested with step F on fresh inflation answers

Run 2026-12-04 under `docs/plan_question_graph.md` section 15. The method, outcome and rule were written and pushed before any code or model call.

**Files:**
- `H9c_narr_stepF.json`: paired scores for both arms, alignment maps, chain and link counts, and the exploratory ablation;
- `H9c_narr_reliability.json`: facet and link α on a 50-answer frozen re-encode;
- `H9_schema_narr_v3.json` and `_r1`–`_r5`: the v3 schema medoid and its replicates, with scores in `H9_narr_schema_v3_stability.json`;
- `H9_narr_chain700.json`: run 7 (the graph on the site).

## 1. What changed

A relation may now join a facet to itself. The encoder writes such a relation as a **link** between two statements of one answer, and only where the answer states the connection in words ("because", "led to", "caused", …). The schema step still sees only the question.

- **Schema.** All 5 fresh replicates declared a *cause leads to cause* relation, so the stop rule was not triggered. The medoid (r1) has facets `cause`, `responsible_actor` and `judgment`.
- **Run 7.** The 700 `dev` answers of run 4, in the same order, were encoded under v3. 135 answers (19 %) carry 187 links. The most common are pandemic → supply disruption (42 respondents), wages and labour market → supply disruption (28), and pandemic → wages (21).

## 2. Reliability

50 answers were re-encoded with run 7's vocabulary frozen; MASI α:

| | α | Exact agreement |
|---|---|---|
| cause | 0.81 | 0.74 |
| responsible_actor | 0.91 | 0.94 |
| judgment | **0.43** | 0.50 |
| **links** (per-answer set of (relation, from, to)) | **0.70** | 0.88 |

Links pass the 0.667 gate, narrowly; 8 and 12 of the 50 answers had a link in the two encodings. `judgment` is below the gate, but it takes part in no relation and does not enter step F.

## 3. Step F on fresh answers (pre-stated)

**Data:** `test` answers 401–600 in the step F order, not used before. Each arm encoded them with its vocabulary frozen.
- **Arm A:** run 4, the v2 question-only schema, no links.
- **Arm C:** run 7, the v3 schema with links.
- **Reference:** 554 edges, 151 of them chains.

**Alignment.** Two calls per arm. A value maps to a node only if both calls agree, and a relation's direction counts only if both agree. Agreement was 93 % of values for A and 94 % for C, and both calls agreed on every relation direction.

Edge F1, pooled; 95 % percentile bootstrap over answers, 2,000 paired resamples:

| | Precision | Recall | F1 |
|---|---|---|---|
| Arm A graph | 0.73 | 0.57 | 0.643 |
| Arm A star | 0.72 | 0.53 | 0.610 |
| Arm C graph | 0.72 | 0.59 | 0.648 |
| Arm C star | 0.70 | 0.54 | 0.612 |

| Difference | Point | 95 % CI |
|---|---|---|
| **Primary: C graph − C star** | **+0.036** | **+0.010 to +0.062** |
| C graph − A graph (confounded: the schema differs in more than links) | +0.005 | −0.027 to +0.037 |
| A graph − A star (agreement alignment) | +0.033 | +0.010 to +0.057 |
| C star − A star | +0.002 | −0.021 to +0.025 |

**Chains and links:**

| | Arm A | Arm C |
|---|---|---|
| Reference chain edges recovered (of 151) | 42 | 53 |
| Chain edges drawn | 76 | 85 |
| Link edges drawn | 0 | 32, in 29 answers |
| Link edges matching a reference chain | – | 20 (63 %) |

The most common link edge, Covid → supply chains, was drawn 13 times and is right 9 times.

**Decision under the pre-stated rule: it counts.** The interval for C graph − C star lies above 0, and link α is 0.70 ≥ 0.667.

## 4. Deviation

**One alignment call was redone.**
- *What happened:* arm C's first alignment reply keyed values by bare id ("T001"). Run 7's three facets each number their values from T001, so the JSON keys overwrote one another, and six cause values were lost, including supply disruption, stimulus and energy. Under the agreement rule they mapped to none.
- *What was done:* the prompt now asks for `facet:id` keys, and only that reply was redone. The second call had used `facet:id` keys and was kept.
- *Score before the redo:* C graph − C star 0.000 (−0.013 to +0.013), with C recall 0.27. That reflects lost keys, not the model's judgement.

## 5. What this shows [reader note]

1. **The chain graph passes, but most of the margin is not from the chains.**
   - Arm A, with no links, beats its star by almost as much (+0.033). Under the agreement alignment, the within-statement *factor attributed to party* relation already supplies most of the chain edges: government → spending, government → energy.
   - The extra margin from links is small. Dropping only the link edges from arm C's graph, an exploratory check that was not pre-stated, lowers F1 by 0.009 (−0.006 to +0.024).
2. **The links themselves are mostly right.**
   - 20 of 32 link edges match a reference chain, and chain recall rises from 42 to 53 of 151.
   - The encoder links sparingly (35 of 199 fresh texts, 18 %, had a raw link), so it recovers only a small part of the 151 reference chains.
3. **Agreement alignment settles the fragility found in section 14.** With it, arm A beats its star (+0.033) on a third set of fresh answers. The section 13.4 failure came from a single alignment choice, not from the graph.
4. **Reliability is the weak point.** Link α is 0.70, just above the gate. A sharper link instruction might raise both α and the link rate. Testing that would need a new pre-stated test on new answers.

**Cost:** about 1.31 M Haiku tokens over 51 calls, plus the 6 schema calls: run 7 819 k; the frozen encodings of both arms, the reliability check and 5 alignment calls 489 k. Aside from the unparseable alignment reply and the refused schema replicate, there were no failed calls.
