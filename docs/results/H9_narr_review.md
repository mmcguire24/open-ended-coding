# H9 on "Why has inflation increased?": schema stability, 200 dev answers, facet review

Run 2026-12-04 under `docs/plan_question_graph.md` section 13, which was written and pushed before any model call on these answers. Steps A–C. The edge-recovery test against the authors' hand-coded causal graphs (step F, 13.4) has not been run.

**Data:** US household answers to "Which factors do you think caused the increase in the inflation rate?", November 2021 – May 2022.
- **Source:** Andre, Haaland, Roth, Wiederholt and Wohlfart, *Review of Economic Studies* replication package.
- **Size:** 5,064 answers, median 36 words.
- **Splits:** dev 1,000, map 500, test 3,564.

**What the models saw:** the answer text only. The authors' causal-graph codes are in a separate file that no step read, and no request contains their code names.

**Encoder:** every step used the tool-less Haiku call through the headless CLI.

**Files:**
- `H9_schema_narr_v2_r1..r5.json`, `H9_narr_schema_stability.json`;
- `H9_schema_narr_v2.json` (medoid, r2);
- `H9_narr_dev200.json`: vocabularies, graph and examples; on the site under "Question graph";
- `H9_narr_review_dev200.json`.

## A. Five schemas from the same question

| Replicate | Facets | Relation |
|---|---|---|
| r1 | causal factor · responsible actor | factor *is traced to* actor |
| **r2 (medoid, used)** | **causal factor · responsible party** | **factor *is attributed to* party** |
| r3 | cause · responsible party | cause *is attributed to* party |
| r4 | cause type · responsible party | cause *is blamed on* party |
| r5 | responsible party · cause mechanism | party *works through* mechanism |

Medoid scores (mean matched similarity): 0.79, 0.85, 0.83, 0.81, 0.79.

[reader note] **All five schemas are the same two-facet design: a cause, and who is responsible for it.** No schema has a facet or relation for one cause leading to another. The schema format cannot hold one in any case: a relation must join two different facets (plan section 3), so "Covid → supply chains → inflation" has no place. In the authors' coding, 45 % of these answers contain such a chain. This is a structural limit of H9 as specified, not of this run. It bears directly on step F: there, the induced graph can add only cause → actor edges to the star baseline.

## B. 200 dev answers under the question-only schema

- **Encoding:** 8 calls of 25 distinct texts gave 441 statements (2.2 per answer); 64 answers have one statement and 66 have three or more.
- **Uncodable:** 0 answers. No codes were dropped.
- **New values during encoding:** 13, all in `causal_factor`. Examples: wage and labour costs, labour and workforce issues, tax and regulatory costs, immigration and border policy, industry concentration, natural or environmental events, the housing market, shipping costs, sustainability-transition costs.
- **Cost:** 132 k tokens, about 660 per answer.

## C. Facet review

| Facet | Share of statements | α (re-encoding, MASI) | Flag |
|---|---|---|---|
| causal_factor | 100 % | 0.80 | |
| responsible_party | 45 % | 0.94 | |

- **Flags:** none. This is the first question here where every facet clears α 0.667.
- **Redundancy:** NMI between the two facets is 0.45, below the 0.8 flag. Some causes almost fix their actor, for example "money printing" and the Fed.
- **Strongest edges** (*is attributed to*, respondents):
  - unspecified government policy → federal government: 45;
  - stimulus spending → federal government: 34;
  - energy prices → federal government: 19;
  - geopolitical uncertainty → foreign or global: 18;
  - corporate greed → businesses: 14.
- **Missed points:** 19 of 50 answers (38 %). Recurring kinds named by the checker:
  - which cause matters most, or the order of causes (6 answers);
  - trade policy, tariffs or sanctions (3);
  - the structure of the economy (3);
  - demand dynamics and cascading feedback (3);
  - policymakers' motives (2);
  - population or household finances (2).
- [reader note] The checker did not name cause-to-cause chains as a recurring missed point, even though nearly half the answers contain one by the authors' coding. One reading is that a checker shown a "cause, actor" encoding does not look for chains. Step F's chain recall measures this directly against the human reference.

## Scale-up to 700 dev answers (plan 13.5)

Run 4 is run 1 continued along the same order, with the same schema and vocabulary (`H9_narr_dev700.json`, on the site). It is descriptive only.

- **Encoding:** 1,596 statements from 700 answers (2.3 per answer). 6 answers were uncodable, and no codes were dropped.
- **Values:** `causal_factor` grew from 18 to 35 values, of which 23 are active (used by at least 3 respondents). The 17 added after the first 200 answers are mostly rare: for example a weak or strong dollar, the national debt, trade balance, cost pass-through by firms, a general supply-and-demand imbalance, consumer behaviour, stock markets, the media. `responsible_party` gained one value.
- **Cost:** 372 k tokens over 20 calls, about 740 per answer.
- **No new review:** the facet review (section C) was not rerun on the 700.

## Cost, steps A–C

| Step | Calls | Tokens |
|---|---|---|
| A. Five schemas | 5 | 39 k |
| B. Encode 200 dev answers | 8 | 132 k |
| C. Re-encode 100, missed points on 50 | 5 | 76 k |
| **Total** | **18** | **247 k** |
