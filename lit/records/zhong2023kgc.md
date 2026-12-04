---
id: zhong2023kgc
doi: 10.1145/3618295
source_read: https://arxiv.org/abs/2302.05019 (v1, preprint of the ACM Computing Surveys article)
read_date: 2026-12-04
gaps_in_reading: read in full were sections 1-2 (definitions), 4.1.2-4.1.3 (entity typing, linking), 4.3.1 and 4.3.6 (open and document-level relation extraction), 5.2 (knowledge fusion), 6 (condition knowledge) and 8 (discussion); the other model-by-model sections were skimmed; figures and tables not checked in detail
task: review
unit: none
language: mostly English, some Chinese
codebook: none
labels: n/a
model: survey of about 300 methods (rule-based, CRF, LSTM, GCN, BERT; pre-dates LLM-prompted construction)
human_benchmark: none
graph: concept graph
uncertainty: none
validation: none
downstream: none
weights_used: n/a
data_access: public
code_available: no
hypotheses: H9
---

## Research question

The paper surveys methods for building a knowledge graph (KG) automatically from semi-structured and unstructured data, and for refining and updating it. It organises them into three stages:
- **knowledge acquisition:** entity discovery, coreference and relation extraction;
- **knowledge refinement:** completion and fusion;
- **knowledge evolution:** conditional and temporal knowledge.

## Data

None of its own. It lists public KG projects (Wikidata, DBpedia, ConceptNet, ASER and others) and construction tools.

## Method (enough to reconstruct)

It is a narrative survey and states no search protocol. Its definitions:
- **A KG** is G = {E, R, T, F_k}: concepts, relations, factual triples (h, t, r), possibly n-ary, and a background-knowledge function F_k (a rule set, schema or principles) that constrains which facts are allowed.
- **Construction** maps data plus background knowledge to G. The authors note that construction usually cannot proceed without background knowledge, from rules or a language model.

## Evaluation design

None. The paper reports benchmark results only as other papers state them.

## Key results (with numbers)

None of its own. Its claims about the field, paraphrased:
- **Two defects of early open information extraction:** it does not merge different expressions of the same entity, so knowledge cannot be aggregated; and it captures syntax, not meaning.
- **A graph without background knowledge** about its concepts is only a data graph.
- **Knowledge fusion** merges equivalent elements such as "Trump" and "Donald Trump" through attribute alignment, entity matching and entity alignment.
- **Conditional tuples** (h, r, t, γ) hold a fact under a condition γ, with time as the most-studied case. Merging the condition into an entity harms linking.
- **Open problems:**
  - long, cross-sentence contexts;
  - user-generated text with ambiguous expressions;
  - human-machine collaboration, such as active learning that routes uncertain items to people;
  - end-to-end frameworks that join extraction and refinement.

## Error analysis (per category? per subgroup?)

None.

## Stated limitations

None stated as such. Section 8 lists the open problems above.

## Claims and support
- A KG needs background knowledge or a schema to be more than a data graph | citation (Wu et al.) | sec. 1, def. 1
- Merging conditional information into entities harms entity linking | citation (Jiang et al.) | sec. 6.1
- End-to-end extraction surpasses pipeline designs | citation, no numbers here | sec. 8.7

## Relevance to this project

[reader note] The paper places H9's question graph as a small, schema-first KG built from text. In its terms:
- H9's facets are entity types;
- facet values are canonical concepts;
- encoding is joint entity typing, linking and relation extraction into a fixed relation set;
- the vocabulary governance (refusing duplicates, mapping to an existing value, promoting at 3 respondents) is a form of knowledge fusion or entity matching.

The differences, mostly by design:
1. **What is counted.** A KG stores facts about the world, and a triple is true or false. A question graph stores *what respondents said*, and an edge weight is a count of respondents with uncertainty intervals. The paper has no notion of a population, weights or subgroup contrasts. This is H9's distinct part.
2. **Where the schema comes from.** The background knowledge F_k comes from rules, an existing ontology or a trained model. In H9 it is derived from the survey question alone, with replicate stability checked.
3. **Evaluation.** KG work is scored against gold triples (precision, recall, F1). H9 scores agreement on re-encoding (α), missed points and a held-out comparison, because no gold graph exists, except for the inflation reference graphs, which are the plan's step F.
4. **Relations.** The paper allows any entity-to-entity relation, including within one type (n-ary triples, chains through multi-hop reasoning). H9's rule that a relation must join different facets is the limit that blocks cause→cause chains. The paper's conditional tuple (h, r, t, γ) is a possible model for a condition such as "during Covid", without making it a facet value.

Pre-emption: none. The paper covers no survey responses, no respondent counts and no LLM prompting. Mark the H9 graph representation `partly_done`: the triple and graph structure is textbook KG practice, and only the application to coded survey answers, counted by respondent, is new.
