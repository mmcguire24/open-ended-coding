# H9x on ANES party dislikes: extended + chains finds nothing to add

Run 2026-12-05 under `docs/plan_question_graph.md` section 18. The method and rule were written and pushed before any model call. **Base:** run 4, the revised schema (5 facets) on 2,000 `test` answers.

**Files:**
- `H9_schema_anes_v3_r1`–`_r5.json`, `H9_schema_anes_v3.json` and `H9_anes_schema_v3_stability.json`: the v3 schemas and medoid;
- `H9_schema_anes_ext.json`: the proposal;
- `H9x_anes_gates.json` and `H9x_anes_reliability.json`: the gates.

## 1. Chains: the stop rule triggered

Five fresh v3 schemas were derived from the question alone. Only **1 of 5** declared a within-facet relation: *target is cited as evidence of target*, as in "a named leader cited as evidence of the party's ideology". On the inflation question all 5 did. The medoid (r2: *focus*, *judgment*) declares none, so, as pre-stated, no link was added.

[reader note] This fits the question. Party dislikes are mostly lists of grievances, not causal stories, so there is little sequence for links to capture.

## 2. Extension review

- **Audit.** 100 of run 4's answers were audited, and 30 had a missed point. The recurring kinds were:
  - equivalence with the other party;
  - non-evaluative references;
  - violence or disorder;
  - moral character;
  - abandoned principles;
  - suppression of dissent;
  - priorities;
  - members' personal character.
- **Proposal.** One optional facet, **comparison to the other party** ("equally bad as the other party", "credits intent but equally corrupt", "retaliates in kind"), with no new relations.
- **Backfill and gates.** The first 500 answers of run 4's order were re-encoded sequentially with the extended schema (run 5); 100 were then re-encoded for α.

| Addition | Use (500 answers) | Max NMI | α | Gate |
|---|---|---|---|---|
| comparison_to_other_party | **2.6 %** (13 answers) | 0.00 | 1.00 | **fail** (use < 3 %) |

The only addition fails the use gate by a narrow margin and is stripped. Its α of 1.00 rests on very few cases.

## 3. The pre-stated test was not run

The combined schema after the gates is identical to run 4's schema. Comparing the two on fresh answers would measure only audit noise, so the comparison arm was not encoded or audited.

The base arm had already been measured before the gates: run 4, with its vocabulary frozen, encoded `test` answers 2,001–2,200, and an audit found missed points in **53 of 200** (26.5 %). Its recurring kinds included:
- hostility aimed at the other party;
- age or staleness of leaders;
- sameness with the other party;
- national-loyalty framing;
- identity-group favouritism;
- campaign performance;
- factional purity;
- insincere norm-breaking.

## 4. What this shows [reader note]

1. **The extended + chains procedure is not a recipe that always adds structure.** On inflation it added two facets and a chain relation. On party dislikes the question does not invite chains, and the most common missed kind is too rare to pass the use gate. The gates worked as intended: they did not let a 2.6 % facet into the schema.
2. **About a quarter of fresh answers still have a missed point** (26.5 %), spread over many small kinds, none common. A single extension of up to 3 facets cannot cover a long tail like that. Hierarchical or free-text mentions, the follow-up in the plan, may suit this question better.
3. **A flag on the *target* facet.** In this 100-answer re-encode, its α was **0.26**, against 0.62–0.68 in earlier checks; the other old facets stayed between 0.75 and 0.85. This check used the extended schema, so the extra facet may have shifted how targets are split across statements. It is not part of this test's rule and is recorded for follow-up.

**Cost:** 0.86 M Haiku tokens over 34 calls (5 schema, 2 audit, 1 proposal, 10 backfill, 4 reliability, 8 frozen base, 4 base audit); no failed calls.
