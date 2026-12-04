# Plan: build a hierarchical codebook from the question alone (H8)

Written 2026-12-03, before any code or model call. Changes to this plan after a run starts must be logged at the bottom with a reason.

## 1. Goal and hypothesis

Start with no codebook. Seed a vocabulary from the survey question only, then grow a hierarchical codebook from the answers, using the governance rules of `survey-gap-graph` (provisional terms, nearest-term and distinctness tests, merge/split with a logged reason, re-tag queue, periodic review).

**H8.** On BES "most important issue" answers, the governed build recovers the hidden BES categories better than (B1) a one-shot LLM codebook and (B2) embedding clustering with LLM names, at no worse stability across answer orders.

Track G in `README.md`; this is the first test of the graph method itself.

## 2. Division of labour (hybrid)

| Step | Done by | Why |
|---|---|---|
| Embeddings of every answer | Local open-source sentence-embedding model (CPU) | Free, deterministic, re-runnable; 81,549 short answers fit in memory |
| Candidate detection: duplicates, merge pairs, split candidates, parent groupings, uncovered clusters, saturation | Local code on embeddings and tag counts | Cheap, auditable numbers; the LLM is only asked to judge what the numbers flag |
| Seeding from the question; tagging answers; naming terms; writing definitions, include/exclude rules and distinctness tests; judging flagged merges and splits | Claude API | Needs language understanding |
| Governance checks (no duplicate labels, nearest terms exist, parent exists, every change logged) | Local code, ported from `kg/vocab_tool.py` | Same refusals as the paper graph |

## 3. Data, splits, and what the builder may see

Data: `overall_large_coded.rda` (81,549 answers, waves 21-23), fetched by `analysis/fetch_bes_mii.sh`.

The builder module loads only `id`, `wave` and answer text. The BES codes (`label`, `label_small`, `code`) are read only by the evaluation module. This is enforced in code (separate loader), not by convention.

Question text given to the seeder (standard BES wording; to be checked against the wave 21-23 questionnaire before the first run):

> As far as you're concerned, what is the SINGLE MOST important issue facing the country at the present time?

Splits, fixed with seed 20261203 before any run:

| Split | Size | Use |
|---|---|---|
| dev | 5,000 random answers | Building the codebook (all three runs and both baselines) |
| map | 2,000 random answers | Learning the induced-term to BES-category mapping for scoring only |
| test | 10,000 random answers | All reported metrics |
| rest | 64,549 | Optional final application and prevalence check; not used for any choice |

The 3,000 double-coded answers are placed in `test` where they fall in it; they give the human-human ceiling.

## 4. Codebook data model

One JSON file per codebook version, shaped like `kg/vocab.json`:

- term: `id`, `label`, `definition`, `include` (rule), `exclude` (rule), `parent`, `nearest` (1-3 ids), `distinct_test` (one line), `status` (`provisional` / `active` / `merged` / `split` / `retired`), `introduced_by` (answer id), `version_added`, `aliases`.
- `log`: every add, promote, merge, split and parent change, with version, reason and the numbers that flagged it.
- Answer tags stored separately: answer id, codebook version, up to 3 term ids (first = primary), or `uncodable`.

The hierarchy is the `parent` field; the root is the question itself. Multi-label tags are allowed; scoring uses the primary tag.

## 5. Procedure

**Step 0. Seed.** The LLM gets the question text only and returns a root term and at most 5 top-level terms the wording implies, each with definition and include/exclude rules. No answers, no examples, no mention of BES. Saved as codebook v0.

**Step 1. Embed.** Embed all 81,549 answers locally once; cache the vectors.

**Step 2. Tag in batches.** Shuffle `dev` (seed per run). Send 50 answers per request with the current codebook. For each answer the LLM returns existing term ids, or `uncodable`, or a proposed term (label, definition, include, exclude, parent, nearest terms, distinctness test). Output is schema-constrained (structured outputs). The governance check accepts or refuses each proposal; refused proposals map to the nearest term and are logged.

**Step 3. Review every 500 answers** (the 25-paper review, scaled). Local code flags; the LLM decides on flagged items only, with 5-10 example answers each:
- **Promote** provisional terms used by 3 or more answers; terms unused for 2 reviews are retired.
- **Merge candidates:** term pairs with centroid cosine similarity >= 0.85 or co-tag Jaccard >= 0.5.
- **Split candidates:** terms with >= 40 answers whose embeddings split cleanly in two (k = 2 silhouette >= 0.25). An accepted split creates child terms; affected answers go to the re-tag queue and are re-tagged before the next batch.
- **Parents:** agglomerative clustering of term centroids proposes parents for terms attached directly to the root.
- **Uncovered:** answers tagged `uncodable` or with low similarity to every term centroid are clustered; clusters of >= 10 go to the LLM as possible new terms.

Each review bumps the codebook version.

**Step 4. Stop** when two consecutive reviews add fewer than 2 active terms per 1,000 answers (saturation), or when `dev` is used up. Report the saturation curve.

**Step 5. Freeze and apply.** Tag `map` and `test` with the frozen codebook (classification only, no proposals), through the Message Batches API.

**Runs:** three full builds with different answer orders (seeds 1-3).

## 6. Baselines (same dev data, same final tagging step)

- **B1 one-shot LLM codebook:** give the LLM the question and 500 random `dev` answers; ask for a hierarchical codebook in the same schema; then tag `map` and `test` with it exactly as in step 5.
- **B2 embedding clustering:** cluster `dev` embeddings (HDBSCAN, plus k-means at k = 12 and k = 50 for reference); the LLM names each cluster and writes rules; assign `test` answers by nearest centroid and also by the LLM tagging step.

## 7. Scoring (pre-stated)

Reference = hidden BES codes, at 50 categories and at the 12-category `label_small` level.

Primary:
1. **Category recovery:** share of BES categories (at both levels) for which some induced term or subtree has F1 >= 0.5 on `test`, with the term-to-category mapping fixed on `map`. Reported overall and for categories under 1 % prevalence.
2. **Adjusted mutual information** between induced primary tags and BES codes on `test`.

Secondary: many-to-one purity; share of `test` answers left `uncodable`; prevalence error (total variation distance) after mapping; stability (adjusted Rand index between the three runs' tags on `test`; term counts); number of LLM calls, tokens, cost, wall time.

Ceiling: the same metrics for the second human coder against the original code on the double-coded answers in `test`.

Not scored but listed for review: induced terms that split a BES category or cut across two, with example answers. A mismatch may be a theme BES lumped together (memo C3/C6), not an error.

**Decision rule (H8):** supported if the governed build beats both B1 and B2 on both primary outcomes at the 50-category level, with stability ARI no lower than B2's. Otherwise rejected for this dataset.

## 8. Leakage and bias controls

- The builder never loads BES codes (section 3).
- **Recall probe:** before building, ask the same model, with no answers, to list the BES "most important issue" coding categories; score that list against the reference with the same mapping procedure. If the probe alone recovers much of the codebook, report it, as the model may know BES categories from training.
- Repeat the build on a second dataset (Patient Joe, `data/datasets.md` rank 2) before claiming generality.
- Answer-order effects are measured by the three runs, not assumed away.

## 9. Technical choices

- **LLM:** Claude Opus 5.5 (`claude-opus-5-5`, $4 / $20 per million input / output tokens) through the official Python SDK (`anthropic`). Thinking cannot be turned off on this model; effort `low` for tagging, `high` for seeding and review decisions. Structured outputs (`output_config.format`, `client.messages.parse`) for every response. Server-side refusal fallback enabled. Prompt caching: system prompt and codebook first, answers last, so batches under one codebook version share the cached prefix.
- **Batch API** (50 % price, asynchronous) for step 5 and the baselines' tagging; the building loop itself is sequential, so it uses ordinary requests.
- **Embeddings:** a small open-source English sentence-embedding model run on CPU (choice and version recorded in the results); vectors cached in `data/raw/`.
- **Cost estimate** (to be checked against measured token use after the first 500 answers; the run pauses there for approval):
  - one build on 5,000 dev answers: about 100 tagging requests plus about 10 reviews, roughly 1.5 M input and 0.4 M output tokens including thinking, about **$15**; three builds about $45;
  - tagging `map` + `test` (12,000 answers) per codebook via the Batch API: about **$6**; for 3 builds + 2 baselines about $30;
  - baselines' construction: a few dollars;
  - total for H8 on the 5,000-answer design: **about $80-100**. Tagging all 81,549 answers per codebook would add about $40 each and is optional.
- **Prerequisites:** an Anthropic API key for `api.anthropic.com` (reachable from the session; key not yet set); the embedding model download from Hugging Face (`huggingface.co` reachable; its file-download host may also need allowing).

## 10. Files

| Path | What |
|---|---|
| `induce/data.py` | Builder loader (text only) and evaluation loader (codes); split assignment |
| `induce/embed.py` | Local embeddings, cached |
| `induce/codebook.py` | Codebook model + governance checks (ported from `kg/vocab_tool.py`) |
| `induce/llm.py` | Prompts, schemas, API calls, token and cost log |
| `induce/build.py` | Steps 0-4 |
| `induce/review.py` | Candidate detection for step 3 |
| `induce/baselines.py` | B1, B2 |
| `induce/score.py` | Section 7 metrics |
| `docs/results/H8_*` | Plan deviations, outputs, write-up |

## 11. Milestones

1. Data loaders, splits, embeddings, codebook model with governance tests (no API cost).
2. Seed + first 500 answers + first review on one run; **pause** to check prompts, governance behaviour and measured cost.
3. Full build x 3, baselines, recall probe.
4. Scoring and write-up; then Patient Joe.

## Deviation log

All made during milestone 1, before any LLM call or any look at BES codes for the build.

1. **Splits by respondent, not by answer** (section 3). 43,629 respondents give the 81,549 answers; many answer in several waves. Whole respondents are assigned to a split so one person's answers cannot be in both dev and test. Sizes: dev 5,001, map 2,001, test 10,000, rest 64,547 (overshoot from whole respondents).
2. **Similarity thresholds calibrated, not fixed** (section 5, step 3). With bge-small, random pairs of unrelated dev answers already have cosine 0.56 (median) and "covid" vs "immigration" scores 0.61, so the planned 0.60 "uncovered" cut-off would never fire. Thresholds are now quantiles of the cosine between 18,964 random pairs of distinct dev answers (label-free): merge >= 0.874 (97th percentile), parent >= 0.670 (85th), uncovered < 0.722 (90th). The Jaccard (0.5) and silhouette (0.25) cut-offs are unchanged.
3. **Identical answers are tagged once** (section 5, step 2). Dev has 1,249 distinct normalised texts among 5,001 answers (median answer length: one word). Each distinct text is tagged once and the tag applies to every answer with that text; clustering uses distinct texts weighted by their counts. The LLM cost of a build falls to about a quarter of the section 9 estimate.

Made during milestone 2 (pilot, run 1, first 500 dev answers; see `docs/results/H8_m2_pilot.md`):

4. **LLM steps run by fresh Claude Haiku sub-agents, not the Opus 5.5 API** (section 9), because no API key was set. One new agent per step reads a single request file and writes one JSON reply; any agent making more than two tool calls is discarded. The orchestrating session, which has seen BES labels, writes no tags, terms or decisions. No structured-output enforcement: replies are parsed and checked by `induce/build.py`.
5. **Forward references within one reply allowed** (section 5, step 2), fixed after the pilot. A proposal naming a NEW ref defined later in the same reply was refused in the pilot; such proposals now wait for their refs. The pilot was not re-run; full builds will start from scratch with the fixed code.

## 12. Confirmatory run on BES, with H9 (addendum, 2026-12-04)

Written before any LLM call of this run and before any look at `map` or `test` codes. It runs the section 7 scoring for H8 and the plan_question_graph section 7 primary outcome for H9 on the same splits, codebooks tagged the same way.

**Methods (all built on `dev` only):**
- **H8:** governed builds over all 5,001 `dev` answers (window 500, batch 100 distinct texts), started from scratch with the current code. The pilot run is moved to `run_1_pilot` and not used. Build 1 (seed 1) is the scored H8 codebook; build 2 (seed 2) is for stability.
- **B1:** one call with the question and 500 random `dev` answers (seed 20261204), asked for a hierarchical codebook in the section 4 schema.
- **B2:** bge-small embeddings of `dev` distinct texts, weighted by count. HDBSCAN, k-means k = 12 and k-means k = 50 (seed 1). `map` and `test` answers are assigned to the nearest centroid. No LLM naming, because names do not change the scores. For each primary outcome, the best of the three counts as B2, which is generous to the baseline.
- **H9:** five fresh schema calls from the question (with the BES context line) and the medoid, as in plan_question_graph section 4. All `dev` answers are encoded with open vocabulary (batches of 50 distinct texts), and there is no revision step. The facet that holds the issue is chosen from the schema's facet definitions and recorded here before any answer is encoded. An answer's primary H9 tag is that facet's value in the first statement that fills it, or `none`.
- **Recall probe (section 8):** one call, with no answers, asked to list the BES "most important issue" coding categories. The list is used as a flat codebook and scored like the others.

**Frozen tagging.** Every codebook tags `map` and `test` with classification only and no new terms. H8, B1 and the probe use one frozen prompt (1–3 ids, most important first, or UNCODABLE) with batches of 100 distinct texts. H9 uses the qgraph frozen encoding prompt. Missing or invalid ids are re-asked once; what is still missing is scored as UNCODABLE.

**LLM (deviation).** Every step uses a fresh tool-less Claude Haiku call through the headless CLI (`qgraph/encode_cli.sh`), the same for all methods. This replaces section 9's API plan and deviation 4's sub-agents.

**Scoring (section 7, made exact).**
- Reference: BES `label` (50 categories) and `label_small` (12). An answer is "in" an induced predictor if its primary tag is that term, or (for H8, B1 and the probe) in that term's subtree. B2 and H9 are flat.
- For each BES category, the predictor with the highest F1 on `map` is fixed. Its F1 on `test` decides recovery (F1 ≥ 0.5).
- **Primary 1:** the share of categories recovered, among those with at least one `test` answer. It is reported overall and for categories under 1 % of `test`, at both levels.
- **Primary 2:** AMI between the primary tag and `label` (and `label_small`) on `test`.
- **Uncertainty:** 1,000 bootstrap resamples of `test` respondents (seed 20261204), with the mapping held fixed. Paired differences between methods use the same resamples.
- **Secondary:** uncodable share; prevalence TVD after mapping; stability ARI (H8 build 1 vs 2 on `test` primary tags; B2 k-means k = 50 with seed 1 vs seed 2); calls and tokens.
- **Ceiling:** `human2` against `label` on the double-coded `test` answers: per-category F1 with categories matched by identity, and AMI.

**Decisions.**
- **H8:** as in section 7. Supported if build 1 beats B1 and B2 on both primary outcomes at 50 categories (point estimates), with stability ARI no lower than B2's. With two builds there is one ARI pair, not three (deviation).
- **H9 (plan_question_graph section 7):** supported on BES if the issue facet beats both the H8 codebook (build 1) and B1 on both primary outcomes at 50 categories.
- For both: a win is called "clear" only if the paired 95 % interval of the difference excludes 0.

**Not run here.**
- The H9 graph-component secondary (edge reproducibility against flat co-tag pairs). BES answers are mostly one issue in one word, so there is almost nothing relational to test. It needs a dataset with relations (ANES) and two H9 builds.
- The NHS secondaries.

**Cost estimate.** About 3 M Haiku tokens in all.

**Recorded before H9 encoding (2026-12-04).**
- The five BES schemas have 3, 2, 3, 4 and 2 facets, and every one has a required issue facet. Replicate 3's first reply broke the starter-value limit and was redone with one fresh call.
- The medoid is r4. Its facets: `issue_topic` (required), `problem_aspect`, `attribution` and `stance`.
- **The H9 primary tag is `issue_topic`.**
- The earlier pilot schema is kept as `H9_schema_bes_v2_pilot.json`.

**Deviation during the run (2026-12-04): interval method.** A smoke test of the scorer on B1 and B2 showed percentile bootstrap intervals for AMI lying almost entirely above the point estimate. Resampling respondents with replacement duplicates answers, and that inflates AMI. All intervals (recovery share, AMI, paired differences) are therefore point ± 1.96 × the bootstrap SD over the same 1,000 resamples (200 for AMI). The change was made after seeing B1 and B2 scores but before any H8 or H9 score existed. It changes interval widths only, not point estimates or decisions.

## 13. H9 with a split review, retested on fresh BES data (addendum, 2026-12-04)

Written before any code or LLM call for it.

**Why.** In section 12, H9's issue facet beat every method on category recovery but lost to B1 on AMI. The per-category scores point to one cause: a broad starter value (`cost_of_living_economy`) that BES splits into its two largest categories, and H9 has no step that splits a crowded value. This idea came from looking at the `test` results, so it is tested only on data that has not been used: BES `rest`.

**Method H9s = H9 run 1 plus one split review.** It starts from H9 run 1's finished `dev` vocabulary (schema medoid r4). One pass over every facet:
1. **Candidates (label-free, H8's rule).** A live value used by at least 40 `dev` answers is a candidate if the bge-small embeddings of its answers' distinct texts (weighted by count) split cleanly in two: k-means k = 2, silhouette ≥ 0.25.
2. **Decision.** Each candidate goes to a fresh tool-less Haiku call with:
   - the value's label and definition;
   - the facet's other values;
   - up to 8 of the most frequent `dev` texts from each cluster.

   The call decides `keep`, or `split` into 2–4 new values, each with a label and definition. The new values must jointly cover the old one.
3. **Accepted splits.** The old value is retired and its parts become active values of the same facet. There is no further review and no re-encoding of `dev`.

**Fresh evaluation data.** A random 10,000 answers from BES `rest` (seed 20261205). `rest` is respondent-disjoint from `dev`, `map` and `test`, and was never used for any choice.

**Tagging.**
- H9s frozen-encodes `map` and the fresh sample with the qgraph frozen prompt, as in section 12.
- H9 (no split review) and B1 reuse their section 12 tags for any text already tagged, with the same frozen codebook and prompt. Only texts new in the fresh sample are tagged.
- The mapping to BES categories is fixed on `map`, as before.

**Outcomes and rule.**
- The section 12 scorer, with the fresh sample in place of `test`: recovery share (F1 ≥ 0.5) and AMI at the 47-category level. Bootstrap-SE intervals by respondent; paired differences on the same resamples.
- **Prediction:** H9s matches or beats B1 on AMI and still beats B1 on recovery.
- **Rule:** the split review "works" if H9s beats B1 on both primary outcomes at 47 categories (point estimates). It is "clear" if both paired intervals exclude 0.
- **Also reported:**
  - H9 against B1 on the fresh sample, as a replication of section 12;
  - H9s against H9, showing what the split review alone changes;
  - which values were split.

**Run notes (2026-12-04), written before any fresh-sample tag or score.**
1. **The pre-stated review split nothing.** Three values met the candidate rule: `issue_topic` energy_supply (105 answers, silhouette 0.27), `attribution` external_events (0.36) and `stance` worsening (0.38). Each went to its own fresh call, and each call answered `keep`. So H9s has exactly H9 run 1's vocabulary.
   - `cost_of_living_economy` (1,492 dev answers) was not a candidate. Its 2-means groups are exactly "economy" against "cost of living", but the silhouette is 0.148, below 0.25.
   - Consequence: H9s and H9 have the same frozen vocabulary and the same prompt. H9s is not re-encoded separately; its tags are H9's tags. Under the rule the split review **does not work**, because it changes nothing. The fresh run still gives the pre-stated replication of H9 against B1.
2. **Exploratory arm H9sx (not part of the rule).** This tests whether a size-based trigger would have caught the merge. Every `issue_topic` value used by at least 5 % of dev answers goes to the same review call, with its 2-means groups, whatever its silhouette.
   - The arm works on a copy of run 1 (run 3).
   - Texts whose H9 encoding used a value that was then split are re-encoded with the frozen prompt. The `map` texts are re-encoded the same way, so the mapping is refit. All other texts keep H9's encoding.
   - It is scored with the same scorer and reported as exploratory. The trigger was chosen after the section 12 results were seen, but before any fresh-sample result.
3. **H9sx split nothing either.** All 5 size-triggered values got `keep`. For `cost_of_living_economy`, the call judged that "cost of living" and "inflation / the economy" differ in wording, not in issue. So H9sx also equals H9, and the fresh run reduces to the replication of H9 against B1 (H9 = H9s = H9sx).
