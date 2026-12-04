# H9 on ANES 2020: schema stability, 300 dev answers, facet review, one revision

Run 2026-12-04 under `docs/plan_question_graph.md` section 10 (written and pushed before any LLM call on ANES). Steps A–D are done; step E (the held-out comparison on `test`) has not run. Nothing here is scored against a reference: the 2020 answers have no human codes.

Data: ANES 2020 "Is there anything in particular that you don't like about the Democratic / Republican Party?", both parties pooled, from the Hobbs & Green capsule (CC0). Each answer is prefixed with its party. Fetch: `analysis/fetch_anes_text.py`.

Files:
- `H9_schema_anes_v2_r1..r5.json`, `H9_anes_schema_stability.json`;
- `H9_schema_anes_v2.json` (question-only schema, r3);
- `H9_anes_dev300.json` (vocabularies, graph, governance);
- `H9_anes_review_dev300.json`;
- `H9_schema_anes_v2_rev.json` (revised schema).

Code: `qgraph/stability.py`, `qgraph/review.py`.

## A. Five schemas from the same question

All five passed the code checks first time.

| Replicate | Facets |
|---|---|
| r1 | party aspect · issue domain · complaint direction |
| r2 | party aspect · fault type · comparison with the other party |
| **r3 (medoid, used)** | **fault type · target · issue area** |
| r4 | complaint present · complaint target · complaint basis · comparison frame |
| r5 | target · objection · subject |

[reader note] Reading the five side by side:
- **What is faulted and how:** every replicate has a facet for *what* is disliked (aspect or target) and one for *what kind of fault* (fault, objection, basis).
- **Issue facet:** three of the five have one.
- **Comparison with the other party:** two have one.
- **Group the party serves:** none has a facet for it, though r4 has an "interests served" value and r2 an "ignores ordinary people" value.

The schema step is stable in its core, but varies at the edges.

The embedding measure was weak:
- Matched facet similarity between replicates ranged from 0.71 to 0.84 (bge-small).
- It does not separate facets cleanly: r2's *comparison* facet "matched" r3's *issue area* at 0.79.
- So the medoid rule picked a sensible schema, but the similarity numbers should not be read as agreement rates.

## B. 300 dev answers under the question-only schema

- **Encoding:** 12 batches of 25 distinct texts gave 610 statements (2.0 per answer).
- **Uncodable:** 1 answer ("same as previous", which refers to the respondent's other answer, which the encoder does not see).
- **New values during encoding:** 9 in total.
  - 6 in `fault_type`: *opposes its policy positions*, *self-interested or indifferent to the public*, *subservient to a leader or faction*, *arrogant or condescending*, *immature or childish*, *unrepresentative or exclusive*.
  - 3 in `issue_area`: *environment and climate*, *guns and gun policy*, *education*.
  - None were refused.
- **Cost:** about 1.1 M Haiku tokens for the 12 batches, about 90 k per call, most of it fixed agent overhead.

Fault type by party, as a share of respondents, dev only. This is descriptive, with no intervals, from 161 Republican and 139 Democratic answers:

| Fault type | Republican Party | Democratic Party |
|---|---|---|
| self-interested or indifferent to the public | 37 % | 19 % |
| too extreme | 9 % | 32 % |
| subservient to a leader or faction | 14 % | 2 % |
| dishonest, corrupt or incompetent | 26 % | 30 % |
| opposes its policy positions | 27 % | 27 % |
| divisive or hostile | 17 % | 23 % |
| too weak or moderate | 19 % | 14 % |

## C. Facet review

The thresholds were fixed in the plan before the run.

| Check | Result | Flag? |
|---|---|---|
| Use (share of statements) | fault type 100 %, target 79 %, issue area 39 % | no (all ≥ 5 %) |
| Redundancy (NMI) | fault~target 0.10, fault~issue 0.18, target~issue 0.10 | no (all ≤ 0.8) |
| Relation support (strongest edge, respondents) | issue→fault 31, target→fault 68, target→issue 27 | no (all ≥ 5) |
| Re-encoding agreement, Krippendorff α (MASI), 100 answers, frozen vocabulary | fault type 0.69, **target 0.59**, issue area 0.88 | **target** (< 0.667) |
| Missing points (fresh agent, 50 answers) | **25 of 50** answers had a point the schema could not express | listed |

Recurring missing points named by the checker, with the number of answers out of 50:
1. **Which group the party is said to serve, harm or exploit** (12).
2. Respect for the constitution, law and democratic process (4).
3. Fiscal irresponsibility or wasteful spending (4).
4. Authoritarian or coercive control (2).
5. Tolerating wrongdoing or bigotry within the party (2).
6. Inflexibility (2).

[reader note] Point 1 matches ANES's own master-code heading "Party or candidate: group connections" in the 1984–2004 human codes. The question-only schema missed this dimension, and the review found it from 50 answers. It is the kind of gap the review step was added to catch. The `target` facet is mostly *party as an organisation or image* (the default when no leader or voter group is named), which is where coders disagreed.

## D. One revision

A fresh agent got the question, the schema, the review report and the 50 answers, and returned a revised schema with a reason for each change. The revision passed the code checks first time.

| Facet | Change |
|---|---|
| `stance_fault` | New. Split from fault type: faults in policy positions. It keeps *no complaint given* and *general dislike*. |
| `conduct_fault` | New. Split from fault type: honesty and competence, hostility, subservience, plus new values *undermines democracy or freedom*, *tolerates wrongdoing or bigotry*, *inflexible*. |
| `target` | Kept, with *party as an organisation* made the explicit default (aimed at the α flag). |
| `issue_area` | Unchanged. |
| `group_served_or_harmed` | **New**: the wealthy or corporations; working or middle class; the poor; minorities, women or immigrants; the country as a whole; the party itself. |

Relations in the revised schema: issue → stance fault, target → conduct fault, target → issue, **group → conduct fault**.

[reader note] Two changes deserve a check in step E:
- **Self-interest moved facets.** The reviser removed *self-interested or indifferent to the public* as a fault (the most common fault for the Republican Party) and moved its content into the group facet (*the party itself or its leaders*).
- **Five facets instead of three.** The schema now has five facets, which may lower agreement.

## Next: step E (not run)

Step E, as fixed in the plan:
- encode 200 `test` answers twice: run 2 with the question-only schema, run 3 with the revised schema;
- primary outcome: the missed-point rate (Wilson intervals, paired McNemar);
- secondary: α per facet, uncodable rate, new values per 100 answers.

Estimated cost is about 32 Haiku calls (about 3 M tokens). Before it runs, the question wording must be checked against the ANES 2020 questionnaire.
