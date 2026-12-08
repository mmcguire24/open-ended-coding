# Entity extraction and cross-question linking: research note and plan

Date: 2026-12-08. Status: pre-registered here, then run the same day; results in `docs/results/H10_H12_entities.md` (H10-H12 rejected, D1 descriptive, deviations listed there).

## 1. The question

The H9 graph turns each answer to **one** question into statements: facets filled with governed values. A full survey asks one respondent many questions. "Deep insight" means joining what a person says across those answers, and with their closed answers. That needs two things the current pipeline lacks.

1. **Entities.**
   - Facet values are abstract ("a politician", "government spending").
   - Answers also name concrete things: Biden, Pelosi, Obamacare, Fox News, the border wall.
   - A concrete referent is stable across questions and across waves.
   - It can be linked to an outside knowledge base, which gives its type hierarchy and its relations (party membership, office) for free.
2. **A respondent key.** Every answer from one person, open and closed, hangs off one id. That makes a respondent graph:

```
respondent ──answered──▶ answer(question q) ──mentions──▶ entity ──instance of / member of──▶ KB class
     │                         └──states──▶ statement(facet, value, polarity)
     └──closed items: party ID, vote, issue scales, knowledge items, weight
```

**Cross-question linking** means edges between one person's answers: the same entity, or the same parent class, appears in two of their answers. An example is the respondent whose most important problem is "immigration" and who dislikes the Democratic Party "because of the open border".

## 2. The data already supports this (checked 2026-12-08)

The Hobbs & Green replication capsule (Harvard Dataverse doi:10.7910/DVN/FSK6NZ, CC0; ANES terms of use also apply) already holds what we need. `analysis/fetch_anes_text.py` reads it by range requests.

- **ANES 2020 open-ended answers:**
  - Party like/dislike, 4 questions, 17,480 answers (6,834 respondents).
  - Most important problem (MIP), 7,299 answers.
  - Median length: 12 words for like/dislike answers, 16 words for MIP answers.
- **Overlap between questions:**
  - 6,105 respondents answered MIP and at least one like/dislike question.
  - 1,093 answered all five questions.
- **Closed items:** `anes_key_demographic_variables.RData`, a 2020 extract of the ANES cumulative file, 8,280 rows.
  - The respondent ids match **every** 2020 open-ended respondent: 6,834 of 6,834 like/dislike respondents and 7,299 of 7,299 MIP respondents.
  - It has 7-point party ID, two-party presidential vote (known for 5,283 of the 6,105), liberal–conservative self-placement and party placements, five issue scales, three office-recognition knowledge items, demographics and the full-sample weight.
- **Panel, 2016 to 2020:**
  - `anes_16to20_panel_ids.RData` maps 2016 ids to 2020 ids.
  - 2,086 panel respondents gave like/dislike text in both waves, so entity stability over four years can be measured.
- **The rest of ANES 2020:** the 2020 ids are ANES case ids. The full ANES 2020 Time Series, with about 1,700 variables, can therefore be joined after ANES registration (permissioned).

**Data rule (CLAUDE.md).**
- These covariates and texts stay in `data/raw/` (gitignored). Only code and aggregates are committed.
- Entity tables at answer or respondent level are not committed either. They are derived from response text.

## 3. Concepts and what the literature gives us

All papers below were checked on OpenAlex: title, authors, year and DOI were matched, and they were added to `lit/papers.json` under the strands `entities_and_linking` and `cross_question`. Only metadata has been checked; none has been read yet (`to_read`).

### 3.1 Extraction: finding mentions

- **Named entity recognition with LLMs.** LLMs do NER as generation (GPT-NER, `wang2025gptner`). Generative information extraction in general is reviewed in `xu2024genie`.
- **Fit for short answers.** Few-shot extraction of mentions *plus a canonical name* suits answers of about 12 words, where classic NER taggers struggle with lower-case, misspelt and abusive forms ("chump", "45", "the orange man").
- **What counts as an entity.** We need a wider set than person, organisation and place: policies and laws (ACA), events (Jan 6, COVID), media outlets, groups (immigrants, unions) and issues. Groups and issues blur into facet values. Section 4.1 keeps them apart: an *entity* is something with a referent in a public knowledge base; everything else stays a facet value.

### 3.2 Linking: one id per referent

- **Entity linking.** Each mention is mapped to a knowledge-base id. The standard modern recipe has two stages: dense candidate retrieval, then re-ranking (BLINK, `wu2020blink`). Generating the entity name directly also works (GENRE, `decao2021genre`). A recent survey covers English and other languages (`guellil2024el`).
- **Knowledge base.** Wikidata (`vrandecic2014wikidata`) is open and has the relations we need:
  - instance of (P31), subclass of (P279);
  - member of political party (P102), position held (P39).
  - Both its search API and its SPARQL endpoint answered from this session.
- **Within-survey entity resolution.** Mentions that have no KB entry still need clustering: "the squad", local officials, nicknames. Record linkage theory (`fellegi1969`) and modern entity resolution (`binette2022er`) give the evaluation frame: pairwise precision and recall of the clustering, and of matches. LLMs are now competitive matchers (`peeters2023em`).
- **Hierarchy.** This answers the earlier "Biden is a politician" question (`plan_question_graph.md`, potential follow-ups). The KB supplies the parent chain: Biden → politician (P106) → member of the Democratic Party (P102) → holds the office of President (P39). The hierarchical-values follow-up then needs no model-invented tree. Facet values sit at the top, entities below them, and KB classes in between.

### 3.3 Cross-question and survey theory

- **Considerations.** Zaller and Feldman (`zaller1992`): answers sample from a pool of considerations, so the same consideration should recur across a person's answers. Cross-question links measure that pool directly.
- **Belief-system constraint.** Converse (`converse1964`): constraint is how far one idea predicts another within a person. Entity overlap between MIP and party evaluations is a text measure of it.
- **Issue ownership.** Petrocik (`petrocik1996`): voters credit one party with handling an issue. If a person's MIP entity appears in their like of party P or dislike of party Q, that is a respondent-level ownership attribution.
- **Likes and dislikes predict vote.** The net count of likes and dislikes predicts the vote (`kelley1974`, `kelley1983`). This is the classic non-text baseline for anything built from these questions.
- **Validity of the questions.**
  - Open-ended MIP answers do track salient issues (`geer1991`).
  - Candidate likes and dislikes partly rationalise a preference already held (`rahn1994`). That warns against reading a link between a like/dislike answer and the vote as causal.
- **Sophistication from open text.** Kraft (`kraft2023`) measures "discursive sophistication" from ANES open-ended answers and validates it against knowledge items. This is the strongest existing text measure to beat for any entity-based sophistication measure.
- **Survey knowledge graphs.** Pan et al. (`pan2021surveykg`) build a knowledge graph of *questionnaire metadata* (questions and variables), not of answers. Our respondent-level answer graph differs from it.
- **Graph summarisation for "insight" queries.** GraphRAG (`edge2024graphrag`) builds an entity graph over a corpus, summarises its communities and answers global questions.
  - **Not provable here:** judging summaries needs human or LLM judges and has no pre-statable truth. It can only be an exploratory front end over results that *are* tested.
- **Joint structure of two blocks.** Canonical correlation (`hotelling1936`) is the textbook baseline for "how much do two question blocks share". It applies to entity count vectors from MIP and from like/dislike answers.

**Novelty:** `partly_done`. Entity linking, entity resolution and CCA are textbook. Linking survey open-ended answers to a knowledge base, and testing cross-question entity links against closed items and a panel, is the new part.

## 4. Proposed pipeline (E1–E5)

**E1. Mention extraction.**
- A fresh, tool-less Haiku call per batch of 25 answers. Each call returns, per answer, a list of `{span, canonical_name, kind}`.
  - `kind` is one of: person, organisation or party, law or policy, event, media, place, other named.
  - Generic groups and issues are *not* entities and stay with facets.
- The same `qgraph/encode_cli.sh` path and frozen-prompt parallelism (`xargs -P 25`) as the H9 encodes.
- About 25,000 answers, so about 1,000 calls.

**E2. Linking.**
- **Candidates:** Wikidata `wbsearchentities` returns the top 10 for each distinct `canonical_name`. Distinct names are far fewer than mentions, and the results are cached.
- **Re-rank:** a second tool-less call picks the QID or `NIL`, seeing only the name, its kind and up to three mention contexts.
- **Hierarchy:** P31, P279, P106, P102 and P39 are fetched for each chosen QID, two hops up, from one SPARQL batch.

**E3. NIL resolution.**
- `NIL` names are clustered within the survey (exact match after normalisation, then an LLM matcher on name pairs with cosine ≥ 0.8).
- Clusters under 5 respondents are dropped from analysis, not only from reporting.

**E4. Respondent graph.** Nodes and edges as in section 1.
- A **cross-question link** joins answers *a* and *b* (different questions, same respondent) when they share a QID or a NIL cluster at level 0, or share a KB parent at level 1.
- The link is directed by question role, for example MIP → dislike_pty_dem, and carries the polarity of the like/dislike answer.

**E5. Gates, before any hypothesis test.**
- **Extraction reliability:** two independent E1+E2 runs on a 1,000-answer dev sample. Krippendorff α with MASI over per-answer QID sets must be ≥ 0.80. Link α is reported per `kind`.
- **KB consistency:** for persons in a party like/dislike answer, the share with any P102. This is reported, not gated.
- **Spot read:** I read 100 linked mentions to catch systematic errors before the test. This is a quality check, not an outcome, and no codes are produced.

**Privacy rule.**
- Person mentions that do not link to a Wikidata entity with a public office or role (P39 or P106) are dropped at E2. They may be family members, neighbours or the respondent.
- No answer text, entity table or respondent-level output is committed.

## 5. Hypotheses (pre-stated; added to `docs/hypotheses.md` as `open`)

**Split.**
- By respondent, over the union of 2020 respondents with any of the five open-ended answers. Seed 20261208.
- dev 15 %: prompts, linker thresholds, feature design.
- test 85 %: all outcomes.
- Panel respondents are split by their 2020 id with the same rule.
- No outcome variable is opened on `test` before the features are frozen.

**Weights.** Primary analyses are unweighted (prediction and reliability). Descriptive prevalences are weighted with the full-sample post-election weight.

### H10: entity layer with KB hierarchy

**Hypothesis.** A knowledge-base check of party attributions — the share of a respondent's linked office-holders whom they name under the *correct* party, using Wikidata P102 — measures political knowledge better than text length and Kraft-style discursive sophistication.

- **Strongest baseline:**
  - **B-len:** total words across the respondent's open-ended answers. It is notoriously hard to beat.
  - **B-kraft:** a re-implementation of the discursive-sophistication components (topic count, opinion spread, length) from `kraft2023`. It is re-implemented because R is not installed; the re-implementation is noted as a deviation.
- **Graph component:** the KB edges (P102, P39) that turn mentions into correct or incorrect attributions.
- **Outcome:** the partial Spearman correlation with the 0–3 office-recognition knowledge index, controlling for 7-category education. Test respondents with at least one linked office-holder.
- **Decision:** counts if the attribution measure's partial correlation beats both baselines, with the paired bootstrap 95 % CI of the difference (2,000 resamples) excluding 0.
- **Secondary:** gender gap in each measure, as in `kraft2023`, descriptive only.

### H11: cross-question links

**Hypothesis.** Respondent-level cross-question entity links add information about two-party presidential vote beyond the same entities used per question without links.

- **Strongest baseline:**
  - **B-emb:** a sentence embedding (bge-small-en-v1.5) of each answer, concatenated per question, with L2-logistic regression.
  - **B-km:** the Kelley–Mirer net like-minus-dislike count.
  - **B-union:** per-question entity and facet indicator features. This is the same information without links.
- **Graph component:** link features — indicators for each (question pair, shared QID or parent class, polarity), pruned to links with ≥ 20 dev respondents.
- **Population:** test respondents with party ID 3–5 (leaners and pure independents) and a known two-party vote. This avoids the ceiling that strong identifiers create.
- **Outcome:** held-out log loss, by 5-fold cross-fitting within `test`.
- **Decision:** counts if B-union + links beats B-union **and** beats B-emb, with the paired bootstrap 95 % CI of each log-loss difference excluding 0.
- **Ceiling note:** `rahn1994` means a win here shows *information*, not *causes*.

### H12: stability across waves (panel)

**Hypothesis.** On the 2,086 panel respondents, entity-level content is more stable from 2016 to 2020 than flat-code content at a matched number of categories.

- **Strongest baseline:** the H8 governed flat codebook built on 2020 dev and applied to both waves, cut to the same number of categories K as the entity layer at KB level 1.
- **Outcome:** chance-corrected respondent-level overlap. The per-respondent Jaccard of 2016 and 2020 label sets, minus its mean under 1,000 permutations of the 2016–2020 pairing.
- **Decision:** counts if the entity layer's corrected overlap exceeds the flat layer's, with a bootstrap CI excluding 0.
- **Caveat:** true change between 2016 and 2020 (new figures such as Biden 2020) lowers both measures. Only the difference is interpreted.
- **Status:** exploratory unless the E5 gate passes in both waves.

### D1: issue ownership descriptive (no competition, exact test)

- **Measure:** for each MIP entity or parent class with ≥ 50 test respondents, the share of those respondents whose like/dislike answers carry the same entity, split into credit to party P vs blame on party Q.
- **Null:** permutation of the MIP answers across respondents within party-ID strata (10,000 draws). This gives exact Monte Carlo p-values with Holm correction.
- **Purpose:** this is the "deep insight" read-out: which concrete problems people tie to which party, in their own words. It names no graph claim, so it needs no baseline.

## 6. What is provable and what is not

| Claim | How checked |
|---|---|
| Extraction is reproducible | α over two independent runs (computational) |
| Links are KB-consistent | direct SPARQL checks against P102/P39 (computational) |
| The entity layer measures knowledge (H10) | partial correlation with the knowledge items, bootstrap CI |
| Cross-question links add information (H11) | out-of-sample log loss vs three baselines, bootstrap CI |
| Entities are stable traits (H12) | permutation-corrected panel overlap |
| Issue ownership pattern (D1) | permutation test |
| "Insight" summaries (GraphRAG style) | **not provable**: exploratory only, never reported as a result |

## 7. Cost and order

1. **E1 and E2 on dev** (about 3,700 answers): about 150 extraction calls, 150 re-rank calls and a few thousand cached Wikidata lookups. Then the E5 gate.
2. **If the gate passes:** E1 and E2 on `test`, about 850 + 850 calls, frozen prompts and parallel.
3. **2016 panel text** (about 6,000 answers for 2,086 people): about 250 + 250 calls, for H12 only.
4. **Formulas:** α, permutation-corrected Jaccard and the partial correlation are each checked numerically on toy data (`sim/`) before they are reported.

## 8. Fit with H9

- Entities do not replace facets. They hang **below** facet values, which is the hierarchical-values follow-up, and **across** questions, which is new.
- The H9 lessons carry over:
  - links stated in words are precise but rare, so a cross-question link here is an *inferred* respondent-level co-mention, not a stated relation;
  - α gates come first;
  - a graph component counts only against a pre-stated baseline.
