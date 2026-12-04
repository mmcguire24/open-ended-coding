# H9 on ANES 2020, held-out: question-only schema vs schema revised after review

Run 2026-12-04. This is step E of `docs/plan_question_graph.md` section 10, with the outcomes fixed in 10.4 before the run.

**Runs.** The same 200 `test` answers, in the same order (seed 1), were encoded twice from the starter values:
- run 2: the question-only schema (`H9_schema_anes_v2.json`);
- run 3: the schema revised once after the dev review (`H9_schema_anes_v2_rev.json`).

Neither schema saw these answers. Steps A–D are in `H9_anes_review.md`.

**Files:**
- `H9_anes_heldout200.json`: all outcomes;
- `H9_anes_test200_qonly.json` and `H9_anes_test200_revised.json`: the graphs (on the site under "Question graph").

Code: `qgraph/heldout.py`. Every formula was checked:
- Wilson against Newcombe's published example;
- the paired interval by simulated coverage (93–95 % at n = 200);
- α against an independent coincidence-matrix calculation.

Wording deviation: the question wording could be checked only partly (plan deviation 2).

## Primary outcome: missed-point rate

Fresh agents read each answer next to its encoding, 50 answers per agent, and listed any point the encoding could not express.

| Schema | Answers with a missed point | Rate | 95 % CI (Wilson) |
|---|---|---|---|
| Question-only (3 facets) | 126 / 200 | 63 % | 56–69 % |
| Revised (5 facets) | 90 / 200 | **45 %** | 38–52 % |

- **Difference (revised minus question-only):** −18 points, 95 % CI −25 to −10 (Newcombe paired interval).
- **Exact McNemar test:** p = 1.0 × 10⁻⁵.
- **Paired table:**
  - 75 answers missed a point under both schemas;
  - 51 under the question-only schema only;
  - 15 under the revised schema only;
  - 59 under neither.

**Limitation (stated in the plan):** the auditor sees which schema's labels it is reading, and the revised schema has more facets. A larger schema can express more almost by construction. So this outcome shows the review added dimensions that matter on new answers. It does not show that every added facet is needed.

## Secondary outcomes

| | Question-only | Revised |
|---|---|---|
| Uncodable | 2 (1 %) | 2 (1 %) |
| Statements per answer | 1.90 | 1.95 |
| Values added during encoding | 9 (4.5 per 100) | 6 (3.0 per 100) |

Re-encoding agreement: Krippendorff α, MASI distance, 100 of the 200 answers, frozen vocabulary, with 95 % bootstrap intervals over answers.

| Facet | Question-only | Revised |
|---|---|---|
| kind of fault | 0.70 (0.62–0.78) | stance 0.73 (0.62–0.82) · conduct 0.72 (0.62–0.81) |
| target | 0.55 (0.42–0.67) | 0.68 (0.51–0.80) |
| issue area | 0.88 (0.80–0.95) | 0.93 (0.87–0.98) |
| group served or harmed | not in schema | 0.78 (0.67–0.89) |

- **Agreement:** it did not get worse with five facets. Every revised facet is at or above the 0.667 flag.
- **Target:** it moved up from 0.55, but its interval is wide and overlaps the old one.

## What the revised schema still misses

The auditors' recurring points on the revised schema were:
- complaints aimed at **both parties or all politicians**, not this party;
- **praise or concessions** inside a dislike answer;
- **comparison with the other party**;
- **crime and public safety**, housing, voting rights and elections as issue areas;
- **rejection of evidence or science**;
- **style and tone** (immaturity, negativity);
- **change over time** ("not what it used to be").

[reader note] Several of these match ANES's 1984–2004 master-code headings:
- *party characteristics*, for comparison and "both parties";
- *events* and *government management*, for change over time and style.

A second review round would likely add a "comparison or scope" facet. The plan allows one revision, so that is a decision for a later run.

## Descriptive: what each party is disliked for (revised schema, 200 held-out answers)

The answers are 108 about the Republican Party and 92 about the Democratic Party. Each comparison uses Fisher's exact test, with Benjamini–Hochberg at q = 0.1 over the 29 values used by at least 5 respondents. These are descriptive shares on 200 answers, not survey estimates (no weights).

| Value | Republican Party | Democratic Party | BH significant |
|---|---|---|---|
| issue: health care and social programs | 7 % | 27 % | yes |
| conduct: subservient to a leader or faction | 19 % | 3 % | yes |
| group: favours the wealthy, corporations or donors | 19 % | 4 % | yes |
| group: harms minorities, women or immigrants | 11 % | 1 % | yes |
| target: the party as an organisation or image | 72 % | 88 % | yes |
| stance: too extreme | 7 % | 20 % | yes |
| conduct: divisive, hostile or arrogant | 27 % | 12 % | yes |
| stance: opposes its policy positions | 28 % | 39 % | no |

**Group served or harmed.** The facet added by the review carries two of the clearest party differences: "favours the wealthy" and "harms minorities" for the Republican Party. The question-only schema had no place for either.

## Cost

Steps A–E took 55 Haiku agent calls in all, about 5 M tokens (A–D: 23 calls; E: 32).
- Step E alone was 32 calls, about 3 M tokens (16 encoding, 8 audit, 8 re-encoding).
- Most of that is fixed agent overhead (about 90 k tokens per call). Batching more answers per call is the obvious saving.

## What this supports

- **Better on held-out answers.** On held-out answers, one data-driven revision of a question-derived schema expresses significantly more of what respondents said. It does so without losing coder agreement.
- **The question-only schema found the core.** Fault and target were in all five replicates.
- **The review found the dimension ANES's own coders use.** That is group connections, and the question-only schema missed it.
- **No baseline comparison yet.** No graph-vs-flat claim is made. The CLAUDE.md baseline comparison (H8 flat codebook, edge reproducibility) is still to do.
