# H9 pilot: question-derived graph on the first 300 NHS answers

Run 2026-12-04, following `docs/plan_question_graph.md` section 8. Nothing is scored; the reference codes were not read.

Files:
- `H9_schema_nhs.json` and `H9_schema_bes.json`: the schemas the agents derived;
- `H9_nhs_pilot300.json`: the vocabularies, the graph, the governance log and examples;
- `H9_nhs_pilot300_graph.svg`: the figure.

Code is in `qgraph/` (`build.py`, `report.py`, `pilot_step.sh`) and `analysis/h9_figure.py`.

## 1. The schemas, derived from the question alone

Each schema was made by one fresh Claude Haiku sub-agent that saw only the question. Both passed the code checks on the first attempt.

**NHS.** Intent: *find out which aspects of the service patients think should change, and in what form they say it (a problem they had, or a concrete suggestion).*

| Facet | Cardinality | Starter values |
|---|---|---|
| `area`: which part of the service the point is about | one | waiting times, staff attitude, communication and information, clinical care, facilities and environment, access and booking |
| `evaluation`: critical, approving, or neutral/mixed | one | criticism, praise, neutral or mixed |
| `point_form`: a problem described or a change proposed | one | problem described, change proposed |

Relations: `evaluation —is about→ area`, `point_form —targets→ area`.

**BES.** Intent: *which national issue the respondent judges most important, classified by the issue named and by how they frame it.*

| Facet | Cardinality | Starter values |
|---|---|---|
| `topic`: the issue named | one | cost of living, health and social care, immigration and asylum, housing, economy and jobs, Brexit and EU relations |
| `attribution`: who or what is blamed | optional | government or politicians, external or global forces, Brexit, immigration or migrants |
| `verdict`: the respondent's judgement of the issue | optional | getting worse, needs urgent action, being handled badly, unfair or unjust |

Relations: `attribution —is blamed for→ topic`, `verdict —is a verdict on→ topic`.

[reader note] Both schemas keep evaluation separate from topic, which was the main problem in the H8 comparison. Neither schema has a facet for **what change is asked for**: NHS `point_form` records only *whether* a change is proposed, not *which* change. So the relation the user had in mind ("this problem would be fixed by that change") cannot be built from this schema.

## 2. Encoding 300 NHS answers

- **Batches:** 10 batches of 25 distinct texts (280 distinct texts in 300 answers).
- **Cost:** about 0.87 M Haiku tokens, which is roughly 2.9 k tokens per answer. Most of that is fixed sub-agent overhead (about 75 k tokens per agent call); the request files themselves totalled 110 kB.
- **Statements:** 227 answers were encoded into 337 statements. 73 answers were marked uncodable.

| Statements per answer | 1 | 2 | 3 | 4+ |
|---|---|---|---|---|
| Answers | 154 | 53 | 12 | 8 |

32 % of coded answers contain more than one statement. (In H8 run 1, 17 % of answers had more than one tag; the two numbers are not directly comparable.)

**Governance:**
- 11 new `area` values were added during encoding, each with nearest terms and a distinctness test. None were refused.
- 16 values were promoted to active once 3 respondents used them.
- No values were added to `evaluation` or `point_form`.
- No review ran, because the first review is at 500 answers.

Values added:
- *staffing levels*;
- *overall service* (a whole-service judgement such as "Good");
- *support or assessment provided*;
- *patient activities*;
- *patient transport*;
- *food and meals*;
- *staff pay and recognition*;
- *feedback response*;
- *continuity of care*;
- *staff competence*;
- *funding and resources*.

## 3. The graph

The edges `evaluation —is about→ area` are the informative part.

![criticism and praise by service area](H9_nhs_pilot300_graph.svg)

| Area | Criticising | Praising | Neutral | Change proposed |
|---|---|---|---|---|
| staff attitude | 19 | 60 | 1 | 6 |
| waiting times | 32 | 23 | 5 | 7 |
| overall service | 9 | 43 | 8 | 3 |
| access and booking | 19 | 11 | 7 | 5 |
| clinical care | 10 | 7 | 4 | 4 |
| communication and information | 12 | 6 | 2 | 5 |
| patient transport | 2 | 10 | 1 | 0 |
| support or assessment provided | 10 | 2 | 0 | 3 |
| staffing levels | 5 | 0 | 3 | 4 |

All counts are respondents, among the first 300 dev answers.

What the graph shows that the flat H8 list did not:
- A researcher can read directly that staff attitude is mostly praised (60 to 19), while waiting times and access are mostly criticised.
- Support or assessment draws criticism and almost no praise.

These are within-sample counts, with no uncertainty interval yet.

## 4. Problems found

1. **"Nothing" has no place in the schema.** 73 answers (24 %) were marked uncodable: "Did not answer" (31) and "Nothing" variants (about 33). For this question, "Nothing" means *nothing to improve*, and it is a substantive answer. It is the same issue the H8 comparison found. The schema step should be asked to cover the "no problem / nothing to change" answer type. That would be a deviation for the next run, logged before it runs.
2. **`point_form` is forced onto praise.** It has cardinality "one" and only two values, so "Good" is coded *problem described*. As a result, the `point_form —targets→ area` edges mostly mean "a statement about this area", and add little.
3. **No content facet for the requested change.** See section 1. "More staff" is coded as area *staffing levels* plus *change proposed*, which keeps the area but loses "more staff" as a requested action.
4. **Governance never refused a value.** Every proposal had a definition, nearest terms and a distinctness test, so the rule audit passed every time. Whether the values are distinct enough is left to the embedding checks at the first review.
5. Encoding quality looked sensible on the batches inspected. One agent noted coding "chaotic and unorganised" under *staff attitude*, a loose fit. No human or reference check has been done.

## 5. What would change before going further (needs the user's go-ahead)

- **Schema prompt.** Add two required checks:
  - "include a value or facet for answers that say there is nothing to report (here: nothing to improve)";
  - "if the question asks for an action or a change, make the content of that change a facet".

  Then re-derive both schemas with a fresh agent. This is a deviation, decided before any test-split use.
- **Cardinality.** Make `point_form`-like facets optional, so praise does not have to choose between "problem" and "change".
- **Next run.** Re-encode the same 300 answers under the revised schema, to compare the two schemas on the same answers. Then run the full 1,500 with reviews.
