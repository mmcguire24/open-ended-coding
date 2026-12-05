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

**Run (2026-12-04).** The BES primary outcome and its H8 and B1 baselines are run under `docs/plan_inductive_codebook.md` section 12, written before the run.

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

## 10. ANES 2020 run: schema stability, facet review, held-out check (addendum)

Written 2026-12-04, before any LLM call on ANES, at the user's request.

### 10.1 Why

The NHS runs fixed the schema from the question alone and found its gaps only by reading the output. This addendum adds two steps:
- a **stability check** of the schema step;
- a **facet review** after part of the answers are encoded.

The review is allowed to change the schema. Building a scheme from the answers is how codebooks are normally made. What must be kept apart is the answers that shape the schema and the answers used to judge it (Egami et al. 2022). So the review uses only `dev`, and every outcome below is measured on `test`.

### 10.2 Data

- **Source:** ANES 2020 open-ended answers to "Is there anything in particular that you don't like about the Democratic / Republican Party?". The file is from the Hobbs & Green replication capsule (Harvard Dataverse doi:10.7910/DVN/FSK6NZ, CC0; it is ANES's public open-ended release, so the ANES terms of use also apply).
- **Fetch:** `analysis/fetch_anes_text.py` writes it to `data/raw/anes_hg/` (gitignored), reading only the needed files from the 12.9 GB zip by HTTP range requests.
- **Pooling:** both parties are pooled under one schema (`INDUCE_DATASET=anes`), so the two parties' graphs can be compared. Each answer's text is prefixed with the party it is about ("[Republican Party] …"). The schema agent sees the question with a "[Democratic / Republican]" slot.
- **Size:** 9,547 answers from 6,203 respondents.
- **Splits:** by respondent, seed 20261203: dev 1,001, map 500, test 8,046. Each split is about half each party.
- **Wording:** not yet checked against the ANES 2020 questionnaire (`QUESTION_VERIFIED = False`); it must be checked before the test step.
- **No human codes:** ANES's master codes cover 1984–2004 only, so nothing here is scored against a reference. A later 1984–2004 run can do that, after ANES registration.

The orchestrator has seen a few answers and the top-level headings of the 1984–2004 code list. So, as before, every schema, review and encoding step is done by fresh sub-agents.

### 10.3 Steps

**A. Schema stability.**
- Five fresh Haiku agents each derive a schema from the same v2 prompt (`H9_schema_anes_v2_r1..r5.json`).
- Each facet is embedded as "name: captures" with the H8 embedding model (bge-small-en-v1.5).
- For each pair of schemas, facets are matched one-to-one by cosine similarity (Hungarian assignment).
- **Reported:**
  - the number of facets per schema;
  - for each facet of the medoid schema, its best-match similarity in each other schema;
  - all five schemas side by side.
- **Rule fixed now:** the schema used for the run (the "question-only schema", `H9_schema_anes_v2.json`) is the **medoid**, the replicate with the highest mean matched similarity to the other four. Ties go to the lower replicate number.

**B. Encode dev.** The first 300 `dev` answers in run order (seed 1), batches of 25 distinct texts, run 1.

**C. Facet review**, on those 300 answers. A metric beyond its threshold is a **flag** for the reviser, not an automatic change.

| Metric | Flag when |
|---|---|
| Use: share of statements filling the facet | below 5 % |
| Overflow: values added per facet during encoding; size and content of the uncodable group | listed, no threshold |
| Redundancy: normalised mutual information between two facets' values over statements that fill both | above 0.8 |
| Relation support: respondents per relation | no edge of the relation reaches 5 |
| Reliability: a fresh agent re-encodes 100 of the 300 answers with the vocabulary frozen as it was after the first encoding (no new values allowed). Per facet, Krippendorff's α over answers, on the set of values each answer uses, with MASI distance. | α below 0.667 |
| Missing points: a fresh agent reads 50 of the answers next to their encodings (as labels) and lists points the schema cannot express | listed |

**D. Revise once.**
- A fresh Haiku agent receives the question, the question-only schema, the review report (metrics, flags, missing points) and the 50 answers from the missing-points check.
- It returns a revised schema in the same format, with a one-line reason per change.
- The same code checks apply.
- The revised schema is frozen as `H9_schema_anes_v2_rev.json`.
- There is one revision only.

**E. Held-out comparison on `test`.**
- The first 200 `test` answers in a fixed order (seed 1) are encoded twice:
  - run 2: with the question-only schema;
  - run 3: with the revised schema.
- Both runs start from the starter values only; neither reuses dev vocabulary.

### 10.4 Outcomes for step E, fixed now

**Primary: missed-point rate.**
- For each schema, fresh agents read each answer next to its encoding (as labels) and judge whether the encoding misses any point the respondent made (yes/no per answer).
- **Reported:** the rate per schema with a Wilson 95 % interval, and the paired difference (revised minus question-only) with an exact McNemar test.
- The auditor necessarily sees which schema's labels it reads; that is a stated limitation.

**Secondary:**
- uncodable rate;
- new values per 100 answers;
- per-facet α from re-encoding 100 of the 200 answers (as in C);
- statements per answer.

**Descriptive, not tested here:**
- Republican-vs-Democratic contrasts of value and edge shares (Benjamini–Hochberg q = 0.1), from run 3.
- No graph-vs-flat claim is made from this run. The CLAUDE.md baseline for the relational part (the H8 flat codebook, the edge-reproducibility outcome of section 7) is left to a later run.

**Cost:** tokens per 100 answers, for each step.

### 10.5 Scale-up for descriptive party graphs (addendum)

Written 2026-12-04, after step E was reported and before any of these answers was encoded.

**Why.** At 200 answers most edges in the per-party graphs rest on 2–3 respondents, too few to read the two parties' relational patterns.

**What stays fixed.** The primary outcome of step E (10.4) is not recomputed or changed. Nothing here is used to revise the schema.

**Run 4 = run 3 continued.**
- Command: `qgraph.build extend 4 --from 3 --limit 2000 --batch 50`.
- Same revised schema (`v2_rev`), same codebook state, same open-vocabulary rule and the same answer order (test split, seed 1). The first 200 answers are run 3's, already encoded. Answers 201–2,000 are new.
- Encoder: a lean, tool-less Haiku call through the headless Claude Code CLI (`qgraph/encode_cli.sh`), given the same encoding prompt as before. See deviation 3.
- Deviations from E: the encoder, and batches of 50 distinct texts instead of 25. Both are there to cut token cost.

**Gates, in order.**
1. *Cost pilot.* One batch of 50. Report tokens per answer against step E. Go on only if the reply parses and tokens per answer are lower.
2. *Agent comparability.* The same lean agent re-encodes 50 of run 3's 200 answers (random, seed 20261204) with the vocabulary frozen. Report α (MASI) per facet between the lean agent and run 3's codes. If any facet is below 0.667, stop and report before encoding further.
3. *Reliability at scale.* After the run, the lean agent re-encodes a random 100 of answers 201–2,000 (seed 20261204) with the vocabulary frozen. Report α per facet next to run 3's.

**Outputs (descriptive).**
- Per-party share of answers using each value, and using each relation edge, with 95 % bootstrap intervals. Resampling is by respondent: 2,000 resamples, seed 20261204.
- Republican-vs-Democratic contrasts of those shares: Fisher exact, Benjamini–Hochberg q = 0.1, as in step E. They are labelled exploratory because the vocabulary keeps growing during the run.
- Cost: tokens per 100 answers.

**Not claimed.** No graph-vs-flat result is claimed from this run; the H8 baseline comparison is still open.

**Stop and resume (2026-12-04).** Run 4 was paused at 301 answers when work moved to the MIP question. At the user's request it resumes for 1,000 more answers, stopping at 1,301; the remaining answers up to 2,000 are left for later. The order, schema and encoder are unchanged. The outputs above, and gate 3 (re-encoding 100 answers drawn from 201 onward), are reported at 1,301.

**Completion to 2,000 (2026-12-04, written before answer 1,302 was encoded).** At the user's request run 4 resumes from 1,302 and runs to the 2,000 set in the command above, with the order, schema, codebook state and encoder unchanged. The evaluation at 2,000:
- **Gate 3 as written:** the lean agent re-encodes a random 100 of answers 201–2,000 (seed 20261204), vocabulary frozen; α (MASI) per facet with 95 % bootstrap intervals next to run 3's and the 1,301 check. Flag below 0.667.
- **Missed points (added here, the review's measure from step C):** a fresh call reads 50 answers drawn at random from 1,302–2,000 (seed 20261204) next to their encodings and lists what the schema could not express. Reported: the share of answers with at least one missed point, with a Wilson 95 % interval, next to run 3's held-out rate from step E. Descriptive only: the step E outcome is not recomputed.
- **Drift:** per-party value shares in answers 1–1,301 against 1,302–2,000, to show whether the later answers change the picture. Descriptive.
- The outputs above (shares, contrasts, cost) are recomputed at 2,000 and replace the 1,301 versions on the site; the 1,301 files stay in the repo.

## 11. ANES 2020 "most important problem": the same procedure on a single question (addendum)

Written 2026-12-04, before any model call on these answers, at the user's request.

### 11.1 Why

The party-dislike question (section 10) is really two questions, one per party, pooled under one schema with a party prefix. "Most important problem" is a single question asked of every respondent after the election, and its answers are the longest of the ANES texts in the capsule (median 16 words; a quarter have 32 or more). This section runs steps A–E of section 10 on it unchanged, except where stated below.

### 11.2 Data

- **Source:** ANES 2020 post-election open-ended "most important problems facing the country" (SDA codebook `nes2020full`: V202205, V202207 and V202209, mentions 1–3), from the same Hobbs & Green capsule file `mips_text_formatted_v2.csv` (`INDUCE_DATASET=anes_mip`).
- **Unit:** one text per respondent, as released in the capsule. The capsule does not document whether it is the first mention only or the mentions together. No join marker appears consistently (";" or "//" in under 3 % of texts). *Added after step E:* the published example quotes show words run together where one mention ends and the next begins ("economy/unemploymentcovid19", "jobscovidhomelessness"). So the text is most likely the mentions joined, often with no separator.
- **Size:** 7,299 respondents with a non-empty answer, of 8,280 post-election cases.
- **Splits:** by respondent, seed 20261203: dev 1,000, map 500, test 5,799.
- **Wording:** the SDA codebook confirms the item, its timing and the three mentions, but gives no wording, and the ANES questionnaire site refuses automated access. The schema prompt uses "What do you think are the most important problems facing this country?" with that context; `QUESTION_VERIFIED = False`.
- **Reference codes:** the capsule includes an ANES MIP code file (`anes_1988_on_mip_codes.R`). It has not been opened and is not used here, so no step is shaped by it.

### 11.3 Differences from section 10

- **Encoder for every model step** (schema replicates, encoding, re-encoding, missed-point checks, revision, held-out audits): the tool-less Haiku call through the headless CLI (`qgraph/encode_cli.sh`, section 10.5, deviation 3), not sub-agents. Gate 2b found it no worse than the sub-agents on the same requests.
- **Missed-point prompt:** content-free. Its example of a recurring missing point no longer names any dimension (deviation 4).
- **Batches:** 25 distinct texts per encoding request, as in section 10, because these answers are longer.
- **No groups:** the question defines no groups, so there are no party nodes or party contrasts. Descriptive outputs are the graph, the values and relations with counts, and examples.
- **Everything else as in 10.3 and 10.4:** the five replicates and the medoid rule; 300 dev answers (run 1); the review metrics and flags; one revision; 200 test answers encoded twice (run 2 question-only, run 3 revised, order seed 1). The primary outcome is the missed-point rate, with Wilson intervals, the Newcombe paired difference and exact McNemar; the same secondary outcomes; cost per 100 answers.
- **Not claimed:** no graph-vs-flat result. The H8 baseline comparison is still open.

## 12. CFPB student-loan complaints: steps A–C on long free-text narratives (addendum)

Written 2026-12-04, before any model call on these texts, at the user's request.

### 12.1 Why

A third question, outside surveys, with much longer answers (median 158 words against 16 for "most important problem"). Every complaint is scoped to one product the consumer picked on the form, so restricting to one product makes it a single question about one kind of thing (unlike the pooled party question).

### 12.2 Data

- **Source:** CFPB Consumer Complaint Database Narratives Archive, export 8 (complaints received 1 November – 31 December 2024). Public. Fetched by `python3 -m induce.fetch_cfpb` into `data/raw/cfpb_sl/` (gitignored).
- **Scope:** product "Student loan", non-empty narrative: 1,227 complaints. No exact duplicates.
- **Length rule, fixed now:** narratives over 600 words (69, 5.6 %) are excluded, so a batch fits in one request. 1,158 remain.
- **Unit and splits:** one narrative per complaint (the data has no consumer id). Seed 20261203: dev 500, map 200, test 458.
- **Question given to every model step:** "What happened?", with context that it is a CFPB complaint about a student loan and that the Bureau redacts details as XXXX (`induce/data.py`). The product is named because all texts share it.
- **Preset labels withheld:** the consumer's sub-product, issue and sub-issue choices, and the company, are written to a separate `reference.csv` that no builder step reads. No prompt, schema or example is written from them. They may be used later only as a reference for scoring, under a plan written before that use.

### 12.3 Steps

- **A. Schema stability:** five replicates from the question alone; the medoid is the question-only schema (rule of 10.3).
- **B. Encode dev:** the first 200 `dev` answers in run order (seed 1), run 1, **batches of 10** distinct texts (the texts are about 10 times longer than the MIP answers).
- **C. Facet review** on those 200, with the metrics and flags of 10.3: re-encoding 100 answers with the vocabulary frozen (α, MASI), missed points on 50 answers, content-free prompt (deviation 4).
- **Encoder:** the tool-less Haiku call through the headless CLI for every step (11.3).
- **Not in this section:** the revision (D) and the held-out comparison (E). They need a new go-ahead and get their own outcomes written first. No graph-vs-flat claim.

## 13. Inflation narratives: a survey question with a hand-coded causal-graph reference (addendum)

Written 2026-12-04, before any model call on these answers, at the user's request.

### 13.1 Why

This is the first dataset here whose human reference is itself a graph. Andre, Haaland, Roth, Wiederholt and Wohlfart ("Narratives about the Macroeconomy", *Review of Economic Studies*) asked US households one open question: why has inflation risen? They hand-coded every answer as a directed causal graph over about 18 named factors, for example `c19+supchain,supchain+pi` (Covid → supply chains → price increase). So the relations H9 induces can be scored, not only its categories. In the five household waves, 91 % of answers carry a code. 45 % have an edge that does not end at inflation (a chain), so a flat list of causes cannot express them.

### 13.2 Data

- **Source:** replication package, Zenodo record 15311300 (CC BY-NC 4.0 per its README). Fetched by `python3 -m induce.fetch_narr` into `data/raw/narr/` (gitignored). No answer text or codes are committed.
- **Scope:** household answers from the five descriptive waves (November 2021, December 2021, January 2022, March 2022, May 2022), 5,064 non-empty answers. The experiment and retest waves are left out, because some of those respondents first read an "expert" narrative.
- **Question** (survey item `story_open`, from `households_nov21.qsf`): "Why has the inflation rate increased? … Which factors do you think caused the increase in the inflation rate? Please respond in full sentences." This is given with the survey context; the $1,000-bundle example is omitted (`induce/data.py`).
- **Unit and splits:** one answer per respondent, the waves pooled. Seed 20261203: dev 1,000, map 500, test 3,564.
- **Reference withheld:** the authors' `dag_code` and `aux_code` are written to a separate `reference.csv` that no builder step reads. No prompt, schema, example or alignment is written from the answers' codes. The reference codebook's node *names* enter only the alignment step in F, which sees no answers.

### 13.3 Steps A–C (run now)

As section 12.3:
- **A:** five schemas from the question alone; the medoid is used.
- **B:** the first 200 `dev` answers (seed 1), run 1, batches of 25.
- **C:** facet review, with re-encoding of 100 answers and missed points on 50 (content-free prompt).

Encoder: the tool-less Haiku CLI call. No revision in this section.

### 13.4 Step F: edge recovery against the hand-coded graphs (outcome fixed now; run after A–C at the user's go-ahead)

**Encoding.** The first 200 `test` answers (seed 1) are encoded with the question-only schema, as run 2.

**Alignment** (one fresh call that sees no answers). It receives:
- the run 2 vocabulary (value labels and definitions) and the schema's relations;
- the reference nodes, by name only: politics/government (pol), Covid-19 (c19), war in Ukraine (ukr), government spending (govspend), monetary policy (monpol), pent-up demand (pudem), demand shift (demshift), demand in general (demand), supply chains (supchain), labour shortage (labshort), energy prices (energy), supply in general (supply), inflation expectations (exp), base effects (base), government debt (debt), taxes (tax), profits or greed (profits), price increase / inflation (pi).

It maps each value to at most one reference node or to none. For each relation, it says whether the relation runs cause → effect, effect → cause, or is not causal.

**Induced graph per answer:**
- **Nodes:** the reference nodes its codes map to (except pi).
- **Edges:** for each statement and each causal relation whose two facets are filled, an edge from the mapped cause value to the mapped effect value. Self-loops and unmapped ends are dropped.
- **Final step:** every node with no outgoing edge gets an edge to pi.

**Baseline** (the strongest non-graph structure): the **star**. The same mapped nodes, each with one edge to pi, and no chains. This is what a flat codebook plus "every cause explains inflation" gives. Since about 55 % of answers are pure stars, it is a strong baseline.

**Primary outcome:**
- **Measure:** edge-level F1, pooled over the 200 answers. Precision and recall are over directed edges, and answers whose reference has no edges count with empty sets.
- **Comparison:** induced graph vs star, as a paired difference with a 95 % bootstrap interval over answers (2,000 resamples).
- **Rule:** the graph counts as a result only if the interval lies above 0.

**Secondary outcomes:**
- node-level precision and recall;
- recall of chain edges, i.e. reference edges not ending at pi (the star scores 0 here by construction, so this is descriptive);
- the share of values that map to none.

The alignment is a model judgment. Its map is published with the result, and a second alignment call is reported for stability. Because the alignment is the same for both arms, mapping errors hit graph and star alike.

**Run (2026-12-04, at the user's go-ahead).** Step F runs as written above. The run is run 2: `init 2 --limit 200 --batch 25 --split test --order-seed 1`, with the CLI encoder. Two alignment calls are made, and the first is the scored one. The bootstrap interval of the paired difference is the percentile interval over 2,000 answer resamples. These are the plan's terms; F1 is a pooled ratio, not AMI, so the duplication bias found in plan_inductive_codebook section 12 does not apply in the same way.

**Result:** graph − star edge F1 = −0.013 (−0.029 to +0.002), so the graph does not count. See `results/H9_narr_stepF.md`.

### 13.5 Scale-up to 700 dev answers (descriptive, added 2026-12-04 before running, at the user's request)

Run 4 is run 1 continued along the same order: the first 700 `dev` answers, the same schema and vocabulary, batches of 25 (`qgraph.build extend 4 --from 1 --limit 700`). It is descriptive only, giving a fuller graph for the site. It is not a test, it uses no reference codes, and it changes nothing in 13.4. Step F stays unrun until the user asks.

## 14. Extension review: provisional facets and relations from missed points (addendum, 2026-12-04)

Written before any code or model call for it, at the user's request.

**Why.** Missed points plateau at 40–45 % of answers on every dataset, and what is missed is structural: chains, comparisons, bare emotion. Step F (13.4) failed because the question-only schema had no relation that could express a chain. No new *value* can repair that; only a new facet or relation can. This step lets the scheme grow from the data, under governance, while the question-only core stays separately scorable.

### 14.1 Method (H9x = H9 plus one extension review)

1. **Audit.** A missed-point audit (the existing MISSING prompt, unchanged) covers 100 answers of the finished build, sampled with seed 2, in two chunks of 50.
2. **Proposal** (one fresh, tool-less call). It sees:
   - the question, the intent, the schema (facets, relations, statement rule) and the value vocabulary;
   - the audit's missed points and recurring kinds;
   - the answer texts the audit cites as examples (at most 3 per recurring kind).

   It may propose **at most 3 additions**. Each addition is a new facet (with up to 6 starter values), a new relation, or a new facet together with the relations that join it. The prompt names no dataset-specific content.
   - Every new facet is `optional`, so "the answer doesn't say" means the facet is simply left empty.
   - The extended schema must pass `validate_schema` (at most 6 facets and 6 relations). If it fails, the additions that break it are dropped, in reverse order.
3. **Backfill.** The extended schema replaces the old one in a new run.
   - All answers of the build are encoded again, in the same order and batches, with open values.
   - The old facets start from the old run's vocabulary; new facets start from their starter values.
   - This is a full re-encode rather than the facet-only backfill first discussed. It reuses the tested encoder, and it avoids order bias, because every answer sees the additions.
4. **Gates.** Each new facet must pass all three; a relation passes if both its facets pass and it has an edge in at least 3 % of answers.
   - **Use:** filled in at least 3 % of answers.
   - **Distinct:** NMI with every other facet at most 0.8 (the existing review threshold).
   - **Reliable:** MASI α of at least 0.667 on a re-encode of 50 answers (the existing reliability check).

   Failed additions are stripped from the schema and from every statement. What remains is H9x.

### 14.2 Test on the inflation narratives (pre-stated)

- **Build:** run 4, the 700 `dev` answers already encoded with the question-only schema. Arm A is run 4 as it stands. Arm B is run 4 plus the extension review (backfill run 5; after the gates, run 6).
- **Fresh answers:** `test` answers 201–400 in the same seed-1 order as step F. Answers 1–200 were used in step F, so they are excluded.
- **Frozen encoding:** both arms encode the same 200 answers with their vocabulary frozen, using the re-encode prompt (no new values), 25 answers per call.
- **Alignment:** as in 13.4. The prompt is unchanged, and value keys are `facet:id`. There is one scored call per arm and one more per arm for stability.
- **Graphs, star baseline and edge F1:** as in 13.4, pooled over the 200 answers, with a percentile bootstrap over answers (2,000 resamples, paired).

**Primary outcome and rule:**
- **Measure:** arm B graph − arm B star, edge F1.
- **Rule:** the extension counts as giving the graph a result only if the 95 % interval lies above 0.

**Secondary outcomes:**
- arm B graph − arm A graph (does the extension help the graph?);
- arm A graph − arm A star (a replication of step F on fresh answers);
- chain-edge recall for each arm;
- missed-point share for each arm, by the same audit on 50 of the fresh answers (descriptive only, since the auditor reads the schema it judges);
- what was proposed, and which gates each addition passed.

**If nothing passes the gates,** arm B equals arm A, and the result is "the extension added nothing".

**Result (2026-12-04):** see `results/H9x_narr_stepF.md`.
- **Primary:** passes, B graph − B star = +0.030 (+0.008 to +0.052).
- **But the extension adds nothing:** B − A = +0.007 (−0.008 to +0.023), and arm A passes alone.
- **And the pass reverses under the second alignment,** because one value (stimulus spending) maps to government spending in one alignment and to demand in the other.

## 15. Chains: within-facet links between statements (addendum, 2026-12-04)

Written before any code or model call for it, at the user's request (option B of the chain discussion).

**Why.** A relation joins two different facets inside one statement, so a chain (Covid → supply shortages → prices) cannot be written. The encoder splits such an answer into two cause statements and the link between them is lost. Step F (13.4) and the extension test (14) both failed for this reason. The missed-point audit cannot catch it, because both causes are captured.

### 15.1 Method (H9c)

1. **Schema (prompt v3).** The v2 schema prompt gains one general rule:
   - a relation may join a facet to *itself* (a within-facet relation) when one value of that facet can cause, lead to or be compared with another value of the same facet within one answer;
   - the schema agent declares one only if the question invites such links.

   `validate_schema` then allows `from == to`. Five fresh replicates are derived from the question alone, and the medoid is chosen by the existing rule (`qgraph/stability.py`).

   **Stop rule:** if the medoid declares no within-facet relation, the test stops and is reported as "the schema step did not ask for chains". No relation is added by hand.
2. **Encoder (prompt v3).** The v2 encoding prompt is unchanged, except that it also returns `links`. Each link is `{"from": i, "to": j, "relation": id}`, joining statements i and j of one answer through a within-facet relation.
   - A link is allowed only where the answer itself states the connection in words ("because", "caused", "led to", "due to", "which made", or a comparison word for a comparison relation).
   - Never link values that are only listed together.
   - The frozen re-encoding prompt gets the same addition.
3. **Graph.** A link adds an edge from the value of that facet in statement i to its value in statement j. Self-loops (the same value) are dropped.
4. **Reliability of links.** For each answer, the links form a set of (relation, value from, value to). MASI α is computed on a 50-answer frozen re-encode, the same check as for facets.

### 15.2 Test on the inflation narratives (pre-stated)

- **Build:** run 7 encodes the 700 `dev` answers in the seed-1 order (as run 4), batches of 25, starting from the v3 medoid's starter values.
- **Arms:**
  - Arm A: run 4, the v2 schema, no links.
  - Arm C: run 7.

  Both use their 700-answer vocabulary, frozen.
- **Fresh answers:** `test` answers 401–600 in the step F seed-1 order. Answers 1–400 were used in sections 13.4 and 14.
- **Alignment (changed from 13.4 and 14, because of the fragility found in 14).**
  - Two independent alignment calls are made per arm.
  - A value maps to a node only if both calls give the same node; otherwise it maps to none.
  - A relation's direction counts only if both calls agree; otherwise it is not causal.
  - Within-facet relations are aligned the same way. For them, *cause_to_effect* means statement i's value causes statement j's.
- **Graphs and star:** as in 13.4, plus the link edges. The star uses the same mapped nodes, each with an edge to pi.

**Primary outcome and rule:**
- **Measure:** arm C graph − arm C star, edge F1 pooled over the 200 answers, with a paired percentile bootstrap over answers (2,000 resamples).
- **Rule:** the chain graph counts as a result only if the 95 % interval lies above 0 **and** link α ≥ 0.667.

**Secondary outcomes:**
- arm C graph − arm A graph (a confounded comparison, because the schema is re-derived and so may differ in more than links; reported, not decisive);
- arm A graph − arm A star under the agreement alignment;
- chain-edge recall for each arm;
- link precision: drawn chain edges that match a reference chain edge;
- the number of the 5 replicates that declared a within-facet relation;
- link α and facet α.

### 15.3 Run notes

- **Schema replicates.** Replicate 2's first reply was refused by `validate_schema` (a facet with more than 6 starter values). As with BES replicate 3, it was redone with one fresh call, which validated; the refused reply is kept in the scratch folder.
- **Stop rule: not triggered.** All 5 replicates declared a within-facet *leads to* relation on their cause facet. The medoid is r1 (`H9_schema_narr_v3.json`, scores in `H9_narr_schema_v3_stability.json`): facets `cause`, `responsible_actor`, `judgment`; relations *cause leads to cause* and *cause is blamed on responsible_actor*.
- **Alignment deviation.** Arm C's first alignment reply keyed values by bare id. Run 7's facets share ids (T001…), so the JSON keys overwrote each other and six cause values were lost. The prompt now asks for `facet:id` keys, and that one reply was redone; the second call had used `facet:id` keys and was kept. Before the redo the primary difference was 0.000 (−0.013 to +0.013).
- **Result** (`docs/results/H9c_narr_stepF.md`): **counts under the rule.**
  - C graph − C star = +0.036 (+0.010 to +0.062); link α 0.70.
  - Secondary: C graph − A graph +0.005 (−0.027 to +0.037); A graph − A star +0.033 (+0.010 to +0.057).
  - Chain recall: 53 vs 42 of 151. Link edges: 20 of 32 match a reference chain.
  - Exploratory, not pre-stated: dropping only the link edges lowers C's F1 by 0.009 (−0.006 to +0.024). Most of the margin over the star comes from the within-statement relation, which arm A also has.

## 16. Combined: extended facets plus chain links (addendum, 2026-12-04)

Written before any code or model call for it, at the user's request ("run a combined one … quicker … on less data").

**Why.** Sections 14 and 15 changed different things: 14 added facets inside statements, and 15 added links between statements. Section 15 re-derived its schema, so it lost the extension facets and gained an unconnected, unreliable evaluation facet. As a result, its comparison with arm A was confounded.

### 16.1 Method (H9cx, run 8)

- **Schema.** Run 6's schema (the 4 facets that passed the gates, with their 3 relations), plus one within-facet relation, `factor_leads_to_factor` (causal_factor --leads to--> causal_factor). Its name and meaning are taken word for word from the v3 medoid's *cause leads to cause*. Nothing else is added or changed.
- **Vocabulary.** Run 6's final vocabulary, frozen. There are no new values, so batches are independent and run in parallel. This replaces the sequential build of sections 14 and 15, for speed.
- **Encoder.** The frozen re-encoding prompt v3 (`REENCODE_V3`), the same link rule as section 15.
- **Data.**
  - (a) **Site graph:** the first 300 `dev` answers in the seed-1 order, descriptive only.
  - (b) **Test:** `test` answers 401–600 in the step F order, the set of section 15. This allows a head-to-head comparison with runs 4 and 7 on the same answers. These answers were scored in section 15 but never used to tune any prompt or schema.
  - **Run 6** is also frozen-encoded on (b), with its own v2 prompt and no links.
- **Alignment.** Agreement of two calls per arm, as in 15.2.
- **Reliability.** Link and facet α from a 50-answer frozen re-encode of (a).

### 16.2 Outcomes (pre-stated)

- **Primary:** run 8 graph − run 6 graph on (b), edge F1 pooled, with a paired percentile bootstrap (2,000 resamples). The two arms differ only in the link rule, so this is the clean test of links that section 15 could not make.
  - **Rule:** links count as a result only if the 95 % interval lies above 0 and link α ≥ 0.667.
  - **Caveat:** (b) is not unseen data for this programme.
- **Secondary:**
  - run 8 graph − run 8 star;
  - run 6 graph − run 6 star under the agreement alignment (does section 14's pass survive?);
  - run 8 against runs 4 and 7 on (b);
  - chain recall and link precision.

### 16.3 Result (`docs/results/H9cx_narr_stepF.md`)

- **Links do not count.**
  - Primary: run 8 − run 6 = −0.022 (−0.055 to +0.008).
  - Link α 0.39: only 8 and 6 of the 50 answers had links.
- **Cause.** Runs 6 and 8 share a vocabulary but had separate alignment calls. Under run 8's calls, *demand / stimulus spending* went to none.
- **Exploratory, with run 6's map for both:** run 8 − run 6 = +0.006 (−0.016 to +0.026).
- **Section 14's pass survives agreement alignment:** run 6 − star = +0.034 (+0.013 to +0.057). Run 6 has the highest graph F1 so far (0.665).

## 17. Combined run, second round: a shared value map and more answers (addendum, 2026-12-05)

Written before any model call for it, at the user's request ("keep doing some more of this combined one").

**Why.** Section 16 had two flaws.
- Arms that share a vocabulary each got their own alignment calls, and a single value aligned differently decided the comparison.
- Few answers carry links (about 15 %). So both the score difference and link α rested on very few cases: 6–8 answers in the α check.

### 17.1 Method

- **Arms (unchanged from 16):** run 6 (extended, v2 prompt, no links) and run 8 (extended + factor → factor links, v3 prompt). Both use run 6's vocabulary, frozen.
- **Shared value map.**
  - Two fresh alignment calls on the shared vocabulary, listing run 8's relations, which include all of run 6's.
  - The agreement of the two calls gives one map and one set of directions, applied to **both** arms.
  - No existing alignment reply is reused.
- **Fresh answers:** `test` answers 601–1000 in the step F order (400 answers, not used before), frozen-encoded by both arms.
- **Site graph:** run 8 extended to the first 700 `dev` answers (answers 301–700 frozen-encoded the same way). Descriptive only.
- **Reliability:** 100 of run 8's 700 `dev` answers re-encoded (frozen), giving facet and link α. Link α also gets a 95 % bootstrap interval over answers, and the number of answers with a link in each encoding is reported.

### 17.2 Outcomes (pre-stated)

- **Primary:** run 8 graph − run 6 graph on the 400 answers, edge F1 pooled, paired percentile bootstrap (2,000 resamples), shared map.
  - **Rule:** links count as a result only if the 95 % interval lies above 0 **and** link α ≥ 0.667.
  - **Power note** [reader note]: section 16's same-map difference was +0.006 with an interval about ±0.02 on 200 answers. On 400 the interval should be about ±0.015, so a difference of that size would probably still include 0.
- **Secondary:**
  - the links ablation: run 8's graph with vs without its link edges, same encodings and map;
  - each arm's graph − star;
  - chain recall and link precision;
  - the share of answers with links.
- **Exploratory:** the same comparisons pooled over answers 401–1000. The 401–600 set was scored in 15 and 16.

### 17.3 Result (`docs/results/H9cx2_narr_stepF.md`)

- **Links do not count.**
  - Primary: run 8 − run 6 = +0.004 (−0.008 to +0.016).
  - Link α 0.45 (0.20 to 0.66) on 100 answers.
- **Secondary:**
  - links ablation +0.005 (−0.004 to +0.014);
  - chain recall 74 vs 52 of 333; 25 of 40 link edges right.
- **Exploratory, pooled over 401–1000:** links ablation +0.0075 (+0.0003 to +0.014); chain recall 111 vs 79 of 484.
- **Deviation:** value examples now also skip quotes on the banned list (`qgraph/report.py`). One offensive value quote, already banned as a relation example, had been selected for run 8's 700-answer graph.

## 18. Extended + chains on ANES party dislikes (addendum, 2026-12-05)

Written before any model call for it, at the user's request ("run this extended chain on the political party one too"). It runs the procedure of sections 14–17 on the ANES 2020 "dislike about the party" question. **Base:** run 4, the revised schema with 5 facets and 2,000 `test` answers in the seed-1 order (section 10.5).

### 18.1 Method

1. **Chains (v3 schema).**
   - Five fresh v3 replicates from the question alone; the medoid is chosen as in section 15.
   - **Stop rule:** if the medoid declares no within-facet relation, no link is added and the run continues as an extension only.
   - **Otherwise:** its link relation is attached to the run 4 facet that best matches the medoid facet it joins. The match uses the facet-matching embedding of `qgraph/stability.py`, and its similarity is reported. The relation's name and meaning are kept word for word.
2. **Extension review (section 14 procedure).**
   - Missed-point audit of 100 run 4 answers (seed 2, two calls of 50).
   - One proposal call: at most 3 optional facets or relations.
3. **Backfill.**
   - Run 5 = run 4's schema, plus the extension, plus the link.
   - The first 500 answers of run 4's order are re-encoded sequentially (batches of 50) with the v3 encoder, so new facets can grow values.
   - Old facets keep run 4's vocabulary.
4. **Gates (section 14) on the 500 answers:**
   - use ≥ 3 %;
   - NMI ≤ 0.8;
   - α ≥ 0.667 on a 100-answer frozen re-encode.

   Failed additions are stripped, giving run 6. The link is gated the same way: link α ≥ 0.667, and at least 3 % of answers carrying a link. If it fails, it is stripped like a facet.
5. **Site graph.** Run 6's vocabulary is frozen, and answers 501–1000 of the same order are encoded in parallel, giving a 1,000-answer descriptive graph.

### 18.2 Outcome (pre-stated)

ANES has no reference graph, so step F cannot be used. The outcome is the one used for the ANES held-out test (section 10): the **missed-point rate on fresh answers**.

- **Data:** `test` answers 2,001–2,200 of the seed-1 order, not used before.
- **Encodings:** frozen-encoded by run 4 (v2 prompt, its own vocabulary) and by run 6 (v3 prompt, its vocabulary).
- **Audit:** each encoding is audited by fresh calls with the same missed-point prompt.
- **Primary:** the share of answers with at least one missed point, run 6 − run 4. Paired 95 % bootstrap interval over answers, plus an exact McNemar test.
- **Rule:** the combined schema counts as an improvement only if the interval lies entirely below 0.
- **Secondary:**
  - per-facet α;
  - link α (with interval) and the link rate;
  - which additions passed their gates;
  - per-party shares of any new facet.
- **Caveat** [reader note]: the audit is noisy (about ±10 answers per 50), and the extension was proposed from audit findings on the same population, so a fall in missed points is expected. That is why fresh answers are used.

### 18.3 Result (`docs/results/H9x_anes_party.md`)

- **Chains: stop rule triggered.** 1 of 5 v3 replicates declared a link; the medoid (r2) declared none.
- **Extension:** one facet proposed, *comparison to the other party*. It failed the use gate (2.6 % < 3 %) and was stripped, so the combined schema equals run 4's.
- **The pre-stated test was not run.** With identical schemas it would measure only audit noise.
- **Base arm, measured before the gates:** 53 of 200 fresh answers have a missed point.
- **Flag:** *target* α 0.26 in the 100-answer gate re-encode.
- **Deviation:** an edit to `qgraph/review.py` briefly broke `reencode_requests` and `revise_request`. It was found when the first reliability call failed, and fixed before any reply was used. The missed-point audit, which uses `missing_request`, was unaffected.

## Potential follow-ups

- **Hierarchical values (2026-12-05, user discussion; not started).** The codebook supports a tree (a `parent` field, governed merge and split), but H9 values are all flat under their facet. So named actors collapse into coarse values, and the name is not recorded. In the 700 inflation `dev` answers, Biden is named in 101, "president / administration" in 90, companies in 75, Democrats in 29, Trump in 26, and the Fed / Powell in 11. Most of these become *federal government* or *businesses*. Proposed design:
  1. Frozen parallel re-encode with an ungoverned **mention** field per statement (the named entity, verbatim).
  2. One governance call groups recurring mentions into **child values** under the existing parents (for example *Biden administration* under federal government), gated by use (≥ 3 % of the parent's respondents).
  3. α at both levels; counts and relations roll up to the parent, so scoring stays at the parent level.
  4. The site expands a value into its children.

  Alternatives considered: children proposed during a sequential build (slower; the encoder may waver between levels), and grouping existing values upward (cheap, but cannot recover named actors). Descriptive unless a test is pre-stated; the inflation reference codes do not name people.

## Deviation log

1. **Schema v2 and run 2** (2026-12-04, decided after the 300-answer pilot `docs/results/H9_nhs_pilot300.md`, before any `map`/`test` use, at the user's request).
   - **Schema prompt:** two required checks are added. The schema must give a place to "nothing to report" answers, and if the question asks for an action, *what* should be done must be a facet of its own. Facets that not every statement speaks to must be optional.
   - **Encoding prompt:** "nothing"-type answers are coded with such a value when one exists. `UNCODABLE` is kept for blank or empty answers.
   - **Re-derivation:** both schemas are derived again by fresh agents (`H9_schema_<ds>_v2.json`). The v1 prompts and schemas are kept (`SCHEMA_V1`, `ENCODE_V1`, `H9_schema_<ds>.json`).
   - **Run 2:** encodes the first 100 answers of the same NHS dev order as run 1 (seed 1), so the two schemas can be compared on the same 100 answers. The user asked for 100.
   - **Why:** the pilot left 24 % of answers uncodable, most of them "Nothing", and had no facet for the requested change.
   - **Risk:** the change was prompted by seeing NHS answers, though not the reference codes. NHS therefore stays secondary, and BES stays the confirmatory dataset.
2. **ANES question wording, checked partially** (2026-12-04, before step E).
   - **What could not be checked:** the ANES 2020 questionnaire on electionstudies.org refuses automated access (HTTP 403), so the exact wording could not be compared.
   - **What was checked:** the ANES 2020 full-release codebook (Berkeley SDA, `nes2020full`, variables V201160PRE–V201165PRE) confirms the structure the schema prompt describes. A yes/no item ("Is there anything R dislikes about the Democratic / Republican Party") is followed by an open answer ("What does R dislike about the … party"), asked only of those who said yes.
   - **What remains unconfirmed:** the phrase "anything in particular", taken from the cumulative-file wording, is not confirmed for 2020.
   - **Consequence:** the schemas are already frozen, so nothing changes. `QUESTION_VERIFIED` stays `False`.
3. **Scale-up encoder: headless CLI instead of a custom sub-agent** (2026-12-04, during gate 1 of 10.5).
   - **Change:** 10.5 first named a custom sub-agent `h9-encoder` with only Read and Write. Agent types are loaded when a session starts, so it was not available. The encoder is instead `qgraph/encode_cli.sh`: `claude -p --model haiku` with no tools, no MCP servers and no settings, a one-line system prompt, run from an empty folder. The request goes in on stdin and the JSON reply is written to a file. Only the token usage is printed.
   - **Unchanged:** the encoding prompt, the schema, the codebook, the answer order and the gates.
   - **Gate 1 (cost), passed:** one call of 50 answers, one turn, 31,667 tokens (10,483 prompt, 21,182 reply), about 630 tokens per answer. Step E was about 3.7 k per answer (about 3 M tokens over 32 calls of about 25 answers). All 50 answers coded, none returned for retry.
   - **Gate 2 (agent comparability), failed on the pre-stated rule:** 50 of run 3's answers (seed 20261204), re-encoded by the CLI encoder with run 3's vocabulary frozen. α (MASI) against run 3's codes, with a 95 % bootstrap interval over answers:

     | Facet | CLI encoder, n = 50 | Step E agents, n = 100 |
     |---|---|---|
     | stance_fault | 0.75 [0.58, 0.89] | 0.73 [0.62, 0.82] |
     | conduct_fault | 0.73 [0.57, 0.87] | 0.72 [0.62, 0.81] |
     | target | **0.62** [0.36, 0.83] | 0.68 [0.51, 0.80] |
     | issue_area | 0.82 [0.70, 0.93] | 0.93 [0.87, 0.98] |
     | group_served_or_harmed | **0.62** [0.43, 0.79] | 0.78 [0.67, 0.89] |

     Target and group fall below 0.667. The intervals overlap with step E's on every facet, and the two checks use different answers. Encoding beyond the first 50 new answers is stopped pending the user's decision.
   - **Gate 2b, paired** (user's go-ahead 2026-12-04, written before running):
     - *Design:* the CLI encoder re-encodes the same 100 answers that step E's re-encoding check used (run 3, seed 1), with run 3's vocabulary frozen. Both encoders are then compared with run 3's codes on the same answers.
     - *Outcome:* per facet, α(CLI) − α(step E agent), with a 95 % paired bootstrap interval over answers (2,000 resamples, seed 20261204).
     - *Rule:* stop if any facet's interval lies entirely below zero, meaning the CLI encoder is clearly worse. Otherwise go on to 2,000 answers, and report any facet with α < 0.667 as low reliability next to its graphs.
     - *Result (`docs/results/H9_anes_gate2b.json`):* passed. The requests were byte-identical to step E's, so only the encoder differed. 4 calls, 76,410 tokens. α against run 3's codes on the same 100 answers:

       | Facet | Step E agent | CLI encoder | CLI − E (95 % paired CI) | CLI vs E agent |
       |---|---|---|---|---|
       | stance_fault | 0.73 | 0.74 | +0.01 (−0.09, 0.10) | 0.74 |
       | conduct_fault | 0.72 | 0.80 | +0.08 (−0.01, 0.17) | 0.82 |
       | target | 0.68 | **0.63** | −0.05 (−0.19, 0.09) | 0.66 |
       | issue_area | 0.93 | 0.88 | −0.05 (−0.14, 0.04) | 0.85 |
       | group_served_or_harmed | 0.78 | 0.71 | −0.07 (−0.18, 0.03) | 0.81 |

       No interval lies below zero. `target` is below 0.667 and is reported as low reliability.
4. **An example written from the ANES answers was in the missed-point prompt** (found 2026-12-04 while preparing section 11).
   - **What:** the `MISSING` prompt asked for recurring missing points "phrased as a dimension a researcher might want (for example \"which group the party is said to serve\")". The orchestrator wrote that example after seeing ANES answers. It was in the prompt for the dev review (step C) and for every held-out audit (step E, both schemas).
   - **Why it matters:** "group served" was the top recurring missing point in the review (12 of 50), and it motivated the revised schema's `group_served_or_harmed` facet. In step E the same example may have led the auditor to count that point as missed more often under the question-only schema, which has no such facet. That would widen the primary difference (63 % vs 45 %).
   - **Status:** the ANES section 10 results stand as reported but carry this caveat until re-audited. A re-audit of both step E runs with the content-free prompt would measure the effect.
   - **Fix:** the example was replaced by content-free wording before any section 11 call. The old text is recorded in `qgraph/prompts.py`.
5. **Parser repair for the CLI encoder** (2026-12-04, section 11, found during step E).
   - **What:** the CLI encoder sometimes wrote value labels instead of value ids, and `facet:NEWn` instead of `NEWn`. The parser dropped those codes: 21 in the dev run, 155 in run 2, 171 in run 3. Answers left empty were retried, which hid the problem. The sub-agent runs (party dislikes, NHS) have none.
   - **Fix:** the parser accepts both forms; a label counts only if it is unique in its facet. Runs 1–3 were rebuilt from their saved replies (`qgraph.build replay`), with no new model calls. Replay reproduces an unaffected run exactly.
   - **Seen before the fix:** run 3's audit on the broken codings (75 of 200 with a missed point). It is discarded, and both runs were audited on the repaired codings. Run 2 had not been audited.
   - **Dev review:** its metrics are recomputed on the repaired run 1. The revision (step D) was made from the pre-repair review, and the schema stays frozen. The pre-repair numbers differ slightly (for example, α for `stated_cause` was 0.75 and is now 0.82); the flags are the same.

