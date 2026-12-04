# H9 on ANES 2020 "most important problem": schema stability, 300 dev answers, facet review, one revision

Run 2026-12-04 under `docs/plan_question_graph.md` section 11. The section was written and pushed before any model call on these answers. Steps A–D are done; step E (held-out comparison) is reported in `H9_anes_mip_heldout200.md`. Nothing here is scored against a reference: the capsule's ANES code file for this question has not been opened.

Data: ANES 2020 post-election "most important problems facing the country" (SDA `nes2020full` V202205/V202207/V202209), one text per respondent as released in the Hobbs & Green capsule (CC0). Splits: dev 1,000, map 500, test 5,799 respondents.

Every model step used the tool-less Haiku call through the headless CLI (`qgraph/encode_cli.sh`), with the content-free missed-point prompt (plan deviation 4).

Files:
- `H9_schema_anes_mip_v2_r1..r5.json`, `H9_anes_mip_schema_stability.json`;
- `H9_schema_anes_mip_v2.json` (question-only schema, r1);
- `H9_anes_mip_dev300.json` (vocabularies, graph, governance);
- `H9_anes_mip_review_dev300.json`;
- `H9_schema_anes_mip_v2_rev.json` (revised schema).

## A. Five schemas from the same question

| Replicate | Facets |
|---|---|
| **r1 (medoid, used)** | **problem domain · problem direction · stated cause · stated remedy · nothing to report** |
| r2 | problem topic · problem level · perceived cause |
| r3 | problem topic · attributed cause · problem locus |
| r4 | problem domain · problem evaluation · remedy action |
| r5 | problem topic · scope · attributed cause |

- r3's first reply put 7 starter values in one facet. The code check refused it, and one fresh call replaced it. The other four passed first time.
- Medoid scores (mean matched similarity, bge-small): 0.84, 0.83, 0.84, 0.79, 0.82. r1 is highest.

[reader note] Reading the five side by side:
- **Topic:** every replicate has a facet for what the problem is about.
- **Cause:** four of five have a facet for who or what is to blame.
- **Level, scope or framing:** three have one.
- **Remedy:** two have one.
- **No problem named:** only r1 has a facet for it.

The core is stable; the edges vary, as with the party-dislike question. The medoid is the largest schema, which matters for step E: the revised schema is compared against the richest of the five, not a typical one.

## B. 300 dev answers under the question-only schema

- **Encoding:** 12 calls of 25 distinct texts gave 1,006 statements (3.4 per answer) and 2,004 codes (after the parser repair; 1,983 before). These answers carry more statements than the party dislikes (2.0 per answer).
- **Uncodable:** 1 answer.
- **New values during encoding:** 13, all provisional.
  - 12 in `problem_domain`: environment and energy; crime, policing and firearms; foreign relations; education; media and information trust; crime and justice; social welfare; infrastructure; housing and homelessness; civil liberties and rights; arts and culture; cybersecurity.
  - 1 in `stated_remedy`: institutional reform.
  - [reader note] "Crime, policing and firearms" and "crime and justice" overlap. The vocabulary's duplicate check did not catch them, because their labels differ.
- **Cost:** 297 k tokens over 12 calls, about 1,000 per answer. Most of it is reply text (212 k), which is longer here because answers carry more statements.

## C. Facet review

Numbers below are recomputed after the parser repair (plan deviation 5), which restored 21 dropped codes in this run. The revision in D was made from the pre-repair review: α 0.85, 0.49, 0.75 and 0.82 for domain, direction, cause and remedy, and cause in 16 % of statements. The flags are the same either way.

| Facet | Share of statements | α (re-encoding, MASI) | Flag |
|---|---|---|---|
| problem_domain | 99 % | 0.86 | |
| problem_direction | 75 % | **0.49** | α below 0.667 |
| stated_cause | 17 % | 0.82 | |
| stated_remedy | 7 % | 0.87 | |
| nothing_to_report | **0 %** | 1.00 | use below 5 % |

- **Redundancy:** no pair of facets exceeds NMI 0.8 (highest: domain and remedy, 0.34).
- **Relation support:** every relation has an edge with at least 5 respondents. The strongest are "government institutions *is blamed on* a named party or politician" (29) and "named only *is described as* social division" (101).
- **Missed points:** 20 of 50 answers had a point the encoding did not express. Recurring kinds named by the checker:
  - a stated consequence or harm of the problem (5 answers);
  - norm-based or bipartisan-cooperation remedies (3);
  - individual or public behaviour as the cause (3);
  - ideology or economic system as the problem (2);
  - a causal mechanism linking cause and problem (2);
  - waste or misuse of public funds (2).
- [reader note] `nothing_to_report` was never used because the statement rule produced no statement for an answer that names no problem, so the facet had nothing to attach to.

## D. One revision

A fresh call received the question, the schema, the review and the 50 answers with their encodings. The revised schema (`H9_schema_anes_mip_v2_rev.json`) passed the code checks first time. Its changes, each with the review finding it cites:

- **New facet `stated_consequence`** (harm to people, national decline or debt, causal chain), with a relation from domain to consequence. Cites the top missed point.
- **`stated_cause`:** new starters for individual or public behaviour, and for ideology or system.
- **`stated_remedy`:** new starters for bipartisan cooperation and for institutional reform (already added during encoding).
- **`problem_domain`:** social welfare merged into economy and jobs; crime, policing and firearms added as a starter; a note that new subjects are added as values; waste of public funds added to government institutions.
- **`problem_direction`:** a "failing or broken" starter, and explicit tie-breaks between "named only" and "too much or too little". Cites α 0.49.
- **Statement rule:** an answer naming no problem now yields one statement with only `nothing_to_report` filled. Cites 0 % use.
- **`nothing_to_report`:** its refusal value now also covers unintelligible text.

## Cost, steps A–D

| Step | Calls | Tokens |
|---|---|---|
| A. Five schemas (one retry) | 6 | 38 k |
| B. Encode 300 dev answers | 12 | 297 k |
| C. Re-encode 100, missed points on 50 | 5 | 111 k |
| D. Revision | 1 | 34 k |
| **Total** | **24** | **480 k** |

For comparison, steps A–D on the party-dislike question took 23 sub-agent calls and about 2 M tokens.
