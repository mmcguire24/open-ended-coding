# H9cx round 2: combined extended + chains, with a shared value map and 400 fresh answers

Run 2026-12-05 under `docs/plan_question_graph.md` section 17. The method, outcome and rule were written and pushed before any model call.

**Files:**
- `H9cx2_narr_stepF.json`: the pre-stated comparison on test answers 601–1000;
- `H9cx2_narr_stepF_pooled.json`: exploratory, pooled over 401–1000;
- `H9cx2_narr_reliability.json`: facet and link α on 100 answers;
- `H9_narr_combined700.json`: run 8 on 700 `dev` answers (the site graph).

## 1. What changed from round 1

- **One shared value map.** Two fresh alignment calls on the shared vocabulary; their agreement was applied to both arms. In round 1 each arm had its own calls, and one value aligned differently decided the result.
- **Twice the fresh answers:** `test` answers 601–1000, not used before.
- **Run 8 extended to all 700 `dev` answers.** Frozen run 6 vocabulary; 106 answers (15 %) carry 139 links.
- **Reliability on 100 answers**, with a bootstrap interval for link α.

All 54 calls ran in parallel and none failed.

## 2. Reliability (100 answers re-encoded)

| | α |
|---|---|
| causal_factor | 0.81 |
| responsible_party | 0.91 |
| perceived_motive | 0.78 |
| policy_instrument | 0.94 |
| **links** | **0.45** (95 % CI 0.20 to 0.66) |

12 of the 100 answers had a link in each encoding. Exact agreement on the link set was 0.87, but most of that is agreement on "no link".

The three link checks so far:

| Check | Answers | Link α (95 % CI) |
|---|---|---|
| Section 15 | 50 | 0.70 (0.44 to 0.89) |
| Section 16 | 50 | 0.39 (0.06 to 0.66) |
| Section 17 | 100 | 0.45 (0.20 to 0.66) |

The upper ends of the last two intervals fall just short of the gate. The facets all pass.

## 3. Step F on answers 601–1000 (pre-stated)

400 answers, 1,067 reference edges, 333 of them chains. Edge F1 pooled; paired percentile bootstrap, 2,000 resamples; shared map.

| | Precision | Recall | F1 |
|---|---|---|---|
| Run 6 graph (extended) | 0.73 | 0.45 | 0.553 |
| Run 6 star | 0.72 | 0.43 | 0.535 |
| Run 8 graph (extended + links) | 0.72 | 0.46 | 0.557 |
| Run 8 star | 0.70 | 0.43 | 0.533 |

| Difference | Point | 95 % CI |
|---|---|---|
| **Primary: run 8 graph − run 6 graph** | **+0.004** | **−0.008 to +0.016** |
| Links ablation (run 8 with vs without its links) | +0.005 | −0.004 to +0.014 |
| Run 8 graph − its star | +0.025 | +0.010 to +0.040 |
| Run 6 graph − its star | +0.018 | +0.007 to +0.030 |
| Run 8 star − run 6 star (encoder prompt only) | −0.002 | −0.010 to +0.006 |

**Chains:**

| | Run 6 | Run 8 |
|---|---|---|
| Reference chain edges recovered (of 333) | 52 | 74 |
| Link edges drawn | – | 40 |
| Link edges right | – | 25 (63 %) |

64 of the 400 answers (16 %) carry a raw link.

**Decision under the pre-stated rule: links do not count.** The primary interval includes 0, and link α is 0.45.

F1 is lower on this set than on 401–600 (about 0.55 against 0.66), for both arms and both stars alike. This set has more reference edges per answer, so recall is lower. The comparisons are paired, so this does not affect the differences.

## 4. Exploratory: pooled over answers 401–1000

600 answers: 1,621 reference edges, 484 of them chains. Shared map, with each arm's frozen encodings from sections 16 and 17.

| Difference | Point | 95 % CI |
|---|---|---|
| Run 8 graph − run 6 graph | +0.007 | −0.005 to +0.017 |
| Links ablation | +0.0075 | **+0.0003 to +0.014** |
| Run 8 graph − its star | +0.028 | +0.016 to +0.040 |
| Run 6 graph − its star | +0.021 | +0.012 to +0.031 |

Chains recovered: 111 vs 79 of 484. Link edges: 39 of 57 right (68 %).

## 5. What this shows [reader note]

1. **Links do what they were meant to do, but on too few answers to matter for F1.**
   - Across 600 answers they lift chain recall by about 40 % (79 to 111 of 484), and about two thirds of link edges are right.
   - But only about 15 % of answers get a link, so pooled F1 moves by about 0.007. That is visible only when pooled, and even then only just.
2. **Link reliability is the binding constraint.** Three checks place link α between about 0.4 and 0.7, and the two larger checks sit below the gate. The encoder agrees with itself on *whether* an answer has a link more than on *which* link.
3. **The v3 encoder costs nothing elsewhere.** The two stars, which use only facet values, differ by −0.002, and the four facets stay reliable (α 0.78–0.94). Adding the link rule does not disturb the rest of the encoding.
4. **A shared value map removes the round-1 artefact.** With the arms' maps fixed in common, the sign of the comparison no longer depends on one value.
5. **Possible next steps:**
   - (a) improve link reliability, for example by asking for the connecting words as evidence for each link and checking them in code;
   - (b) accept links as a descriptive layer, with chain recall reported, not as a test win.

**Cost:** 1.44 M Haiku tokens over 54 calls; about 15 minutes in total.
