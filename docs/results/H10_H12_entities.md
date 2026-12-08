# H10–H12 and D1: entities and cross-question links on ANES 2020

Run 2026-12-08. Pre-registration: `docs/research_entities_crosslinking.md`, section 5. Code: `entities/`.

Aggregates only are committed:
- the outcomes: `H10_H12_entities.json`;
- the extraction gate: `H10_H12_gate.json`;
- the exploratory GraphRAG reports: `H10_H12_graphrag_*.json`.

No answer text, entity table or respondent-level output is in the repository.

## Summary

| | Result | Counts? |
|---|---|---|
| E5 gate | Extraction and linking reproduce: α (MASI) 0.89 (0.87–0.91) over 1,000 dev answers; persons 0.97 | passed |
| H10 | KB-checked party attribution correlates with knowledge (partial ρ 0.056), but no better than answer length (0.072) or Kraft-style sophistication (0.085) | **no** |
| H11 | Cross-question links add nothing (log-loss gain 0.0003, CI −0.0005 to +0.0010). Entities as a whole lose heavily to sentence embeddings | **no** |
| H12 | Entity classes are no more stable from 2016 to 2020 than flat codes (−0.017, −0.052 to +0.019) | **no** |
| D1 | Issue ownership in respondents' own words. A named problem carries into a party evaluation above chance for Trump, Democratic politicians, Black Lives Matter, China, Congress and Social Security, but **not** for COVID-19 | descriptive |

**Main finding: entities are sparse.**
- On test, 35.5 % of answers name any specific entity:
  - MIP: 61 %, almost all of it COVID-19;
  - dislikes of Republicans: 35 %;
  - dislikes of Democrats: 25 %;
  - likes of Republicans: 22 %;
  - likes of Democrats: 15 %.
- Most of what people say is about issues and qualities, not named things. Facets carry that; entities cannot.
- So an entity layer is precise and reproducible, but on its own it is a thin signal. Every pre-stated graph test failed against simple baselines.

## Data and splits

- **Answers:** ANES 2020, five open questions (MIP and four party like/dislike questions).
- **Closed items:** the cumulative-file extract in the Hobbs & Green capsule (CC0; ANES terms apply), linked by respondent id. Every 2020 open-ended respondent matched.
- **Split:** by respondent, seed 20261208.
  - Dev: 1,204 respondents (3,759 answers).
  - Test: 6,821 respondents (21,017 answers).
- **Panel:** 2016 like/dislike answers of test panel respondents (5,173 answers, 1,949 respondents).
- **Cost:** 1,071 fresh tool-less Haiku calls, 8.3 M tokens.

## Pipeline as run (E1–E5)

1. **E1 extraction:** batches of 40 answers. Kinds: person, organisation, law or policy, event, media, place, other named. Generic groups and issues are excluded.
   - Test: 11,852 mentions.
   - 2016 panel: 817 mentions.
2. **E2 linking:** each extracted name is resolved to a Wikipedia article and its Wikidata QID, then a model call verifies the link against up to three answers. Decisions made on dev are reused on test.
   - Test: 622 distinct names, 561 linked.
   - Hierarchy: P31, P279, P106, P39 and current P102 fetched by SPARQL for 599 QIDs.
3. **E3 NIL clusters:** unlinked names are kept only if 5 or more respondents use them.
4. **E5 gate** (`H10_H12_gate.json`): α 0.890 (0.866–0.914); answers with an entity only: 0.805.
   - By kind: person 0.97, event 0.95, law or policy 0.93, place 0.85, organisation 0.78, other 0.69.
5. **KB consistency:** 408 of 421 persons named in dev party answers (97 %) have a current party in Wikidata.

**Spot read (100 dev links, by hand).**
- Persons, events and laws were right.
- It found one bug: the verify step saw only each answer's first 40 words, so mentions later in long answers were rejected. Fixed to 120 words on dev, before test.
- Two classes are excluded everywhere:
  - "United States" (Q30), which answers use for "the country" in general;
  - links that land on Wikimedia disambiguation or set-index pages (now NIL).

## H10: KB-checked party attribution as a knowledge measure

**Population:** test respondents who named at least one office-holder with a single current party (D or R) in a party like/dislike answer, and who have the three knowledge items and education: n = 1,492, with 2,557 judged mentions. Of those mentions, 77.9 % sit under the party the person belongs to.

| Measure | Partial ρ with knowledge (0–3), controlling education | 95 % CI |
|---|---|---|
| KB attribution (graph) | 0.056 | 0.005 to 0.105 |
| Total words (B-len) | 0.072 | 0.022 to 0.126 |
| Discursive sophistication, re-implemented (B-kraft) | 0.085 | 0.034 to 0.136 |

- Attribution − length: −0.016 (−0.094 to +0.059).
- Attribution − Kraft: −0.029 (−0.099 to +0.043).
- **Does not count.**

**Why it failed** [reader note]:
- **Range restriction.** People who name office-holders at all already know more, so all three measures are compressed in this group.
- **A "wrong-party" mention is often not a mistake.** Many are about the other side: a Democratic-Party dislike that names Trump ("they only oppose Trump"). The pre-stated measure cannot tell such a reference from a misattribution.
- **Gender (descriptive).** The knowledge items show the usual gap (men +0.19 SD, women −0.18). The attribution measure shows almost none (±0.02), and the Kraft-style measure a small gap (±0.09).

## H11: cross-question links and the vote

**Population:** test respondents with party ID 3–5 and a two-party vote: n = 1,515, 37.6 % Republican vote.

**Method:** 5-fold cross-fitting with L2 logistic regression (C chosen by inner CV).

**Features (fixed on dev, kept if used by ≥ 20 dev respondents):**
- 25 per-question entity and class features;
- **only 2 link features** (Trump named in both the Republican dislike and another answer). 44 test respondents have any link feature.

| Model | Held-out log loss |
|---|---|
| Prior only | 0.662 |
| Per-question entities (B-union) | 0.579 |
| B-union + links | 0.579 |
| Kelley–Mirer net likes (B-km) | 0.439 |
| Sentence embeddings per question (B-emb) | **0.311** |

- Links vs union: +0.0003 (−0.0005 to +0.0010).
- Embeddings beat union + links by 0.268 (0.241 to 0.295).
- **Does not count.**
- Cross-question entity links are too rare to carry information at this scale. The entity layer also discards most of what predicts the vote.

## H12: stability across waves

**Population:** test panel respondents (2,185 with any panel answer).

**Outcome:** per-respondent Jaccard of the 2016 vs 2020 label sets, minus the exact expectation under random re-pairing. The expectation is the mean of the full Jaccard matrix; it was checked against a 20,000-draw permutation (0.2143 vs 0.2144).

| Layer | Respondents with labels in both waves | Observed | Chance | Corrected |
|---|---|---|---|---|
| Entity classes (KB level 1 + NIL clusters) | 282 | 0.220 | 0.133 | 0.087 |
| Flat one-shot codebook, K = 22 | 1,774 | 0.239 | 0.135 | 0.104 |

- Difference: −0.017 (−0.052 to +0.019; 2,000 bootstrap resamples of respondents).
- **Does not count.**
- Both layers show real stability above chance.
- The entity layer covers only 282 of 2,185 panel respondents (13 %), against 81 % for the flat codes.

## D1: issue ownership in respondents' own words

**Population:** 5,000+ test respondents with a MIP answer and at least one like/dislike answer.

**Method:**
- For each entity or class named in the MIP answer by ≥ 50 respondents: the share who name it again in a party evaluation, against a 10,000-draw permutation of MIP answers within party-ID strata.
- p-values are Holm-adjusted. The floor of 0.0021 is 21 items × 1/10,001.
- The last column gives the weighted share of MIP namers who also name it under that question.

| Named as a top problem | n | Carried into a party answer | Chance | Holm p | Where it goes |
|---|---|---|---|---|---|
| COVID-19 pandemic | 2,505 | 4.6 % | 4.4 % | 1.00 | nowhere in particular |
| Republican politicians (class) | 505 | 45.1 % | 28.7 % | 0.002 | dislike Rep 36 % |
| Donald Trump | 494 | 44.3 % | 27.3 % | 0.002 | dislike Rep 35 % |
| Democratic politicians (class) | 167 | 14.4 % | 7.6 % | 0.025 | dislike Dem 16 % |
| Black Lives Matter | 143 | 5.6 % | 1.8 % | 0.043 | dislike Dem 5 % |
| China | 142 | 5.6 % | 1.0 % | 0.005 | like Rep 3 %, dislike Dem 2 % |
| US Congress | 103 | 7.8 % | 1.5 % | 0.005 | dislike Dem 6 %, like Dem 4 %, dislike Rep 4 % |
| Social Security (OASDI) | 63 | 9.5 % | 1.2 % | 0.002 | like Dem 8 % |
| Joe Biden | 120 | 0.8 % | 1.5 % | 1.00 | — |

**What a single question would miss** [reader note]:
- **COVID-19 is not tied to either party.** It is by far the most-named problem (2,505 respondents), but its MIP namers mention it in party evaluations no more often than chance.
- **Trump is.** A MIP mention of Trump carries into a Republican-Party dislike for about a third of those respondents.
- **Social Security is "owned" by the Democrats.** Respondents worried about it credit the Democratic Party, eight times the chance rate.
- **Biden as a "problem"** (120 respondents) is not repeated in party answers at all.

## GraphRAG read-out (exploratory, not a result)

- **Graph:** 67 entities named by ≥ 15 test respondents, with 1,205 co-mention edges, mostly across questions. Louvain gives 3 communities.
- **Reports:** one fresh call per community, seeing its statistics and 40 sampled answers. Then four global questions were answered from the reports alone (map-reduce).
- **Checks:** all outputs were read by hand. There are no verbatim quotes and no single respondents. The reports cite counts; the global answers flag their own limits. For example, they say co-mention shows association, not reasons, and that valence by party ID is not in the statistics.
- **Not tested:** nothing in these reports is a tested claim. Where they overlap D1 they agree, for example on Trump and the Republican dislike, and on Social Security and the Democratic like.

**Communities:**
1. **The pandemic, Trump and institutions** (4,159 respondents). COVID-19 is the anchor, with 92 % of its mentions in MIP. Trump is the most polarizing node: 44 % of his mentions are in Republican dislikes and 16 % in Democratic dislikes. Social Security and Medicare draw Democratic likes. Impeachment appears mostly as a Democratic dislike.
2. **Rights, movements and abroad** (984 respondents, Republican-leaning).
   - The Constitution and the Second Amendment are reasons to like the Republican Party (63 % of Second Amendment mentions).
   - China, ICE and Black Lives Matter are mostly named as problems.
   - The Green New Deal and single-payer health care are reasons to dislike the Democrats.
3. **Democratic figures** (814 respondents, about 70 % Republican-identifying).
   - Biden and Harris are named mainly as problems.
   - Pelosi, Clinton and Schumer are named mainly as Democratic dislikes.
   - Sanders splits: 25 % like, 71 % dislike.

## Deviations from the pre-registration

1. **E2 candidates.** Wikidata's search API rate-limited this IP (HTTP 429). Candidates therefore come from Wikipedia title resolution with redirects, and the model step *verifies* one candidate instead of re-ranking ten.
2. **Verify context.** Raised from 40 to 120 words after the dev spot read. The fix was made on dev, before any test outcome.
3. **H11 B-union** has no facet features. There are no H9 encodings for all five questions; both arms lack them equally.
4. **H12 flat baseline** is the one-shot codebook (B1 style, 22 categories) instead of the H8 governed codebook. B1 matched or beat H8 on BES.
   - The entity layer's label count on the panel was 140, not 22. K = 22 was fixed from dev, where 22 classes were each used by ≥ 5 respondents.
5. **H10 B-kraft** is a Python re-implementation:
   - 20-topic LDA fitted on dev instead of STM;
   - considerations = topics with share ≥ 0.2 in any answer;
   - word choice = entropy of the length-weighted topic share;
   - opinionation = entropy of word counts over the five items;
   - the measure is the mean of the z-scored components.
6. **H12 chance term** is the exact permutation expectation rather than 1,000 draws (checked numerically). The bootstrap was 2,000 draws, as stated.

## What next [reader note]

- **Keep entities as a layer under facets, not instead of them.** They are reliable (α 0.89) and make cross-question attribution exact, as D1 shows, but they cover about a third of answers.
- **Cross-question structure is better tested at the facet level.** "Economy" as a problem → "they will fix the economy" as a like is invisible to entities. This needs H9 encodings of all five questions.
- **H10 needs to tell misattribution apart from mentioning the other side.** The stance of a mention (praise vs blame of the named person) is the missing piece.
