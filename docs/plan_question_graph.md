# Plan H9: a relational graph built from what the question asks

Written 2026-12-04, before any LLM call for this design. It follows `docs/reflection_2026-12-04.md`. This plan is a proposal: H9 is not yet in `docs/hypotheses.md`, and it goes there only after the pilot, with the outcomes below unchanged.

## 1. Idea

H8 builds one flat list of themes. H9 copies the structure of survey-gap-graph more closely.

| survey-gap-graph | H9 |
|---|---|
| Fixed schema of facets: error source, structure, regime, method, assumption, estimand, property. Each value has a definition and a distinctness test. | A schema of facets **derived from the question alone**: what the question is trying to determine |
| One encoding per paper: contributions, claims, limitations and questions, each tagged with facet values | One encoding per answer: one or more **statements**, each filling some facets |
| Typed relations (`assumes`, `relaxes`, `concerns`, …) | Typed relations between facets, named in the schema (for example "problem `would be fixed by` change") |
| Governed vocabularies: provisional terms, nearest terms, distinctness tests, logged merges and splits | The same governance (`induce/codebook.py`), **one vocabulary per facet** |
| Gap rules over the graph → gap cards | Rules over the weighted graph → outputs a survey researcher uses (section 6) |

## 2. Data and splits

- **NHS:** the same data and the same respondent-level splits as H8 (`docs/plan_nhs_pilot.md`): dev 1,500, map 500, test 1,384, seed 20261203.
- **BES:** the same splits as H8. BES is the fresh dataset for the confirmatory test, because the NHS design choices below were partly prompted by seeing the NHS comparison.

The builder reads only answer id, respondent and text (`induce.data.load_builder`). Reference codes are read only by scoring code.

## 3. Step 1: derive the schema from the question

A fresh Claude Haiku sub-agent sees only the question text and these instructions. For NHS the question carries the same context line as in H8. For BES, H9 adds one context line that every respondent knew: "Asked in the British Election Study internet panel; respondents live in Great Britain." The H8 BES pilot had no such line, and its seed came out US-centric. The BES wording itself is still unverified against the questionnaire (`QUESTION_VERIFIED = False`). It returns:

- **facets** (2–6). Each facet has:
  - an id and a name;
  - what it captures;
  - a one-line test that separates it from every other facet;
  - its cardinality in a statement (exactly one, or at most one);
  - up to 6 starter values with definitions. Starter values may come only from general knowledge of the question's domain, never from answers.
- **relations** (0–6). Each relation joins two facets, with a name, a direction and a one-line meaning.
- **statement rule**: what counts as one statement, so that an answer raising two points gives two statements.

Code then checks the schema:
- facet ids are unique;
- every relation names two facets that exist;
- every facet has a distinctness test;
- there are at most 6 facets.

A failed check is sent back to a new agent once, with the error. The schema is then frozen for the run and committed, since it contains no survey data.

## 4. Step 2: encode answers

**Batches.** Distinct answer texts, in a fixed random order (seed = run number), go out in batches of 25. Each batch goes to a fresh Haiku sub-agent, using the file protocol from H8 (`request_NNN.txt` → `reply_NNN.json`). The request contains the question, the schema, the current vocabulary of each facet (id, label, definition, include, exclude), and the answers.

**Reply, per answer:** a list of statements. Each statement maps facet ids to a term id, a new-term reference (`NEW1`, …) or nothing. The answer can also be marked `UNCODABLE`.

**New terms.** Each new term names its facet and gives:
- label, definition, include and exclude rules;
- 1–3 nearest terms in the **same** facet;
- a distinctness test.

**Governance.** Each new term is audited by `Codebook.add`, in that facet's codebook. A refused term maps to its nearest term, and the refusal is logged. A term becomes active once 3 respondents use it.

**Reviews.** These run every 500 answers, as in H8 (merge/split flags from embeddings, using the label-free thresholds). The 300-answer pilot ends before the first review.

**Relations are not tagged separately.** If a statement fills two facets that the schema joins by a relation, that relation holds between those two values for that respondent. This keeps tagging to one decision per facet. The cost is that relations between different statements are not recorded.

## 5. Step 3: the graph

- **Nodes:** facet values. Each node's weight is the number of respondents with a statement using it.
- **Edges:** pairs of values joined by a schema relation inside one statement. Each edge's weight is the number of respondents.

Every weight is reported as a share of answers in the build split. In the full build, shares on `test` are estimated with prediction-powered inference from a human-coded subsample, where a reference exists (H1 machinery).

## 6. Outputs for survey researchers (rules over the graph)

1. **Main findings.** For each facet, values by share, each with example statements (selected by the same rule and filters as `analysis/h8_examples.py`).
2. **Relations.** The strongest edges for each relation. For example: the problems most often linked to each requested change, and the reasons given for each problem.
3. **Problems without a fix.** Values of the "problem" side of a relation that many respondents raise but few link to a change. This applies only when the schema has such a relation.
4. **Group contrasts.** Value and edge shares by a grouping variable present in the data: NHS "Service type 1"; BES party identification, which is read only in scoring code. Tests use a multiple-comparison correction (Benjamini–Hochberg at q = 0.1).
5. **Not covered by closed questions** (BES only). Values with no matching closed item. This output is defined later and is not part of this plan's outcomes.

## 7. Outcomes, fixed now

The pilot (section 8) scores nothing. The full test uses these outcomes.

**Primary (confirmatory), on BES `test`:**
- Recovery of the human issue codes by the facet that holds the issue: the share of the 50 codes for which a value of that facet has F1 ≥ 0.5, with the mapping fixed on `map`.
- AMI between that facet's value and the human code.
- **Baselines:** the H8 flat codebook, built the same way and run on the same splits; B1 (a one-shot LLM codebook).

**Secondary, NHS `test`.** These are post-hoc on NHS, because the design was prompted by the NHS comparison.
- Recovery F1 of the v6 topic labels by the facet that holds the service aspect, against H8 run 1 with the mapping fixed on `map`.
- Macro-F1 of the facet that holds valence or state, against the human "Comment sentiment" column.

**Secondary, both datasets: conclusion agreement.**
- Spearman correlation between theme shares from mapped facet values and from human codes.
- Sign agreement of group contrasts that are significant in the human codes.

**Secondary, graph component.**
- **Reproducibility:** overlap of the top-20 edges between two builds with different answer orders, measured by Jaccard similarity and the rank correlation of edge weights.
- **Baseline for this:** the same measure on co-occurring tag pairs from two flat H8 builds.
- The relational part counts as a result only if it beats that baseline (CLAUDE.md).

**Secondary, BES only: test–retest.** Within-respondent agreement of the issue facet across waves (Hobbs & Green 2025), compared with H8 and with the human codes. BES respondents answer the question in several waves.

**Cost:** tokens per 100 answers.

## 8. Pilot (this plan's first run)

1. Derive schemas for the NHS and BES questions (one fresh agent each).
2. Encode the first 300 NHS dev answers in run order (seed 1).
3. Report:
   - the schema;
   - the vocabulary of each facet;
   - the graph (nodes and edges with respondent counts);
   - examples;
   - governance events;
   - cost.
4. Nothing is scored. Pause for the user's review.

## 9. Prior work (novelty `partly_done`)

These references were checked in OpenAlex but not yet read:

- **Aspect–opinion–sentiment triples** are standard: Pontiki et al. 2014, SemEval aspect-based sentiment analysis; Peng et al. 2020, aspect sentiment triplet extraction.
- **Causal mapping of qualitative data:** Powell, Copestake & Remnant 2023, *Evaluation*. LLM text-to-causal-map work: Giabbanelli & Witkowicz 2024; Giabbanelli et al. 2025.
- **Concept mapping of open-ended survey answers:** Jackson & Trochim 2002.

What may be new is the combination: a facet schema derived from the question's intent, governed vocabularies for each facet with a logged history, and survey estimates of node and edge shares with uncertainty.

## Deviation log

1. **Schema v2 and run 2** (2026-12-04, decided after the 300-answer pilot `docs/results/H9_nhs_pilot300.md`, before any `map`/`test` use, at the user's request).
   - **Schema prompt:** two required checks are added. The schema must give a place to "nothing to report" answers, and if the question asks for an action, *what* should be done must be a facet of its own. Facets that not every statement speaks to must be optional.
   - **Encoding prompt:** "nothing"-type answers are coded with such a value when one exists. `UNCODABLE` is kept for blank or empty answers.
   - **Re-derivation:** both schemas are derived again by fresh agents (`H9_schema_<ds>_v2.json`). The v1 prompts and schemas are kept (`SCHEMA_V1`, `ENCODE_V1`, `H9_schema_<ds>.json`).
   - **Run 2:** encodes the first 100 answers of the same NHS dev order as run 1 (seed 1), so the two schemas can be compared on the same 100 answers. The user asked for 100.
   - **Why:** the pilot left 24 % of answers uncodable, most of them "Nothing", and had no facet for the requested change.
   - **Risk:** the change was prompted by seeing NHS answers, though not the reference codes. NHS therefore stays secondary, and BES stays the confirmatory dataset.
