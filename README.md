# open-ended-coding

Which methods can turn open-ended survey answers into codes that are **valid**, **cheap**, and give **unbiased population estimates**? This repo tests the graph-assisted idea in the founding memo against simpler and better-proven alternatives, and keeps only what earns its place.

Sister project: [`survey-gap-graph`](https://github.com/mmcguire24/survey-gap-graph) (concept graph of survey-methodology papers and narrow gap cards). This repo borrows its habits: anchored claims, falsifiable cards, results that can be proved or checked by computation, no new surveys.

## The question

Coding open-ended answers has three jobs that are often mixed up:

1. **Discovery:** what themes are in the answers? (codebook building)
2. **Classification:** which code fits each answer? (human, classifier or LLM)
3. **Estimation:** what share of the population gave each theme, and how do groups differ? (the number that gets published)

Most of the literature scores job 2 by accuracy. Job 3 is what readers use, and high accuracy does not make it unbiased (see `sim/prevalence.py`).

## Tracks under test

| Track | Idea | Why it might win | Why it might not |
|---|---|---|---|
| **G. Graph-assisted coding** (memo) | Link responses, concepts, codebook rules, coder/model decisions and disagreements in one graph; use graph diagnostics to fix the codebook and pick cases for review | Can explain *where* and *why* coding fails; supports audit | Unproven over strong non-graph baselines; complex |
| **P. Prediction-powered estimation** | LLM codes everything; a random gold-coded sample corrects the bias (PPI, PPI++, DSL) | Provably unbiased, valid CIs, little machinery | Needs a random gold sample; gains depend on LLM quality |
| **A. Active / targeted review** | Spend the human budget where error is most likely (He & Schonlau; active inference) | Proven gains in error-finding and variance | Gains limited by how well error is predicted |
| **L. Strong LLM pipeline** | Systematic prompt construction (HALC-style), repeated coding | Already near human on some tasks | Category-level errors still distort prevalence |

The working hypothesis (see `docs/assessment.md`): **the graph is worth building only if it improves A or P**, i.e. its features predict coding errors better than model confidence alone, or its diagnostics find codebook faults that embeddings/LLMs miss. Both are testable on existing double-coded data.

## Layout

| Path | What |
|---|---|
| `docs/memo_2026-12-02.md` | Founding research memo (graph-assisted coding proposal) |
| `docs/assessment.md` | Critical read of the memo, competing methods, decision rule |
| `docs/plan_inductive_codebook.md` | Plan for H8: build a hierarchical codebook from the question alone (hybrid: local embeddings + Claude API); `docs/plan_nhs_pilot.md` adds the NHS patient-feedback dataset (`INDUCE_DATASET=nhs`) |
| `docs/hypotheses.md` | Falsifiable hypotheses H1-H8 with baselines, outcomes and how each is checked |
| `lit/papers.json` | Bibliography, every entry checked against OpenAlex, with strand and reading status |
| `lit/TEMPLATE.md`, `lit/records/` | Reading-record template (memo section 9 fields) and records |
| `lit/matrix.py` | Builds the comparison matrix from the records |
| `data/datasets.md` | Candidate public / permissioned datasets (to verify) |
| `analysis/` | Real-data analyses: `fetch_bes_mii.sh` (BES data), `bes_mii_prevalence.py` (H1 test), `h8_examples.py` (example answers per induced term, fixed selection rule), `h9_figure.py` (H9 criticism/praise figure) |
| `qgraph/` | H9 builder: facet schema derived from the question, per-answer statements, governed vocabulary per facet, weighted relational graph (`docs/plan_question_graph.md`) |
| `sim/prevalence.py` | Exact identities + Monte Carlo: coding error to prevalence error; naive vs gold-only vs PPI vs PPI++ vs matrix inversion |
| `induce/` | H8 inductive-codebook builder: data loaders and splits, local embeddings, codebook model with governance rules, review detectors |
| `site/` | Static site (codebook explorer, hypotheses, papers, docs); `python site/export.py` refreshes `site/data/`; deployed by `.github/workflows/pages.yml` |
| `tests/` | `python -m pytest -q tests` |
| `docs/results/` | Saved outputs |

## Quick start

```bash
python sim/prevalence.py           # numpy only, ~5 s
python lit/matrix.py               # comparison matrix from lit/records/
```

## Rules

See `CLAUDE.md`. In short: every result must be provable mathematically, computationally or theoretically; existing data only, no new surveys; no response text from restricted data in the repo.
