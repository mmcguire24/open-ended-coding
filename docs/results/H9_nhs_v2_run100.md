# H9 run 2: schema v2 on the first 100 NHS answers

Run 2026-12-04 under plan deviation 1 (`docs/plan_question_graph.md`). The schema prompt now requires:
- a place for "nothing to report" answers;
- a facet for *what* should change, when the question asks for a change.

The NHS and BES schemas were derived again by fresh Haiku agents (`H9_schema_nhs_v2.json`, `H9_schema_bes_v2.json`). Run 2 encodes the **same first 100 dev answers, in the same order, as run 1**. Nothing is scored; the reference codes were not read. Data: `H9_nhs_v2_run100.json`. On the site: "Question graph".

## Schema v2 (NHS)

Intent: *what the respondent thinks went wrong with the service, or what should be different about it.*

| Facet | Cardinality | Starter values |
|---|---|---|
| `aspect`: which part of the service | optional | waiting and timeliness, staff attitude, communication and information, clinical care, access and booking, facilities and environment |
| `problem`: what went wrong | optional | too slow, rude or unhelpful, unclear or missing information, poor clinical outcome, hard to access, poor environment |
| `change`: what should change | optional | **nothing to change**, more staff or capacity, staff behaviour change, better information, process or scheduling change, facilities or environment improvement |

Relations: `problem —is fixed by→ change`, `change —is aimed at→ aspect`, `problem —occurs in→ aspect`. This is the chain "what went wrong → what would fix it → where".

**BES v2** has four facets:
- `topic`, which includes a "no issue named or don't know" value;
- `aspect` (what is wrong: cost, shortage, unfairness…);
- `attributed_cause`;
- `scope` (personal, local, national, beyond).

Its relations include `topic —is attributed to→ cause`.

## The same 100 answers under v1 and v2

| | v1 (run 1, first 100) | v2 (run 2) |
|---|---|---|
| Uncodable answers | 36 | **15** (13 of them "Did not answer") |
| Statements | 89 | 105 |
| Answers uncodable in v1 that v2 codes | | 22 of 36 |
| Values added during encoding | | 1 (*short-staffed or under-resourced*) |

The two required checks did what they were for:
- **"Nothing" is now an answer:** *nothing to change* is used by 54 respondents.
- **The relations now link a problem to a fix:** *rude or unhelpful —is fixed by→ staff behaviour change* (4 respondents), *unclear or missing information → better information* (2), *poor environment → facilities improvement* (2), *short-staffed → more staff* (1).

## What v2 lost

**Praise vs criticism.** v2 has no evaluation facet. Of the 32 answers that v1 coded as praise, 30 became *nothing to change*, which is defensible but loses the praise. *Nothing to change —is aimed at→ staff attitude* (13 respondents) is how v2 records "the staff were lovely". So:
- v1 answers "what is praised and what is criticised";
- v2 answers "what went wrong and what would fix it".

Neither schema answers both. The schema prompt asked for a change facet and a nothing-to-report value. It did not ask the agent to keep an evaluation facet, and the v2 agent dropped it.

## Caveats

- 100 answers is small. Most relations have 1–4 respondents, and only the relations involving "nothing to change", "too slow" and "hard to access" reach 5 or more.
- The schema is chosen by one agent call. Two calls on the same prompt can give different facets (as v1 and v2 differ for reasons beyond the prompt change). Before a full run, the schema step needs a stability check: derive the schema several times, and report how often each facet appears.
- No review ran (the first is at 500 answers), and no reference was read.

## Possible next steps (not decided)

1. Add a third required check to the schema prompt: keep evaluation (praise or criticism) as its own facet when the question invites it. The v1 prompt suggested this; v2 did not enforce it. This would be logged as deviation 2.
2. Run the schema step 5 times per question and measure agreement between the facets.
3. Run BES with schema v2, its confirmatory dataset.
