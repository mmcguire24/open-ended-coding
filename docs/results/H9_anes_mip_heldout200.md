# H9 on ANES 2020 "most important problem", held-out: question-only schema vs schema revised after review

Run 2026-12-04. This is step E of `docs/plan_question_graph.md` section 11, with the outcomes of 10.4, fixed before the run.

**Runs.** The same 200 `test` answers, in the same order (seed 1), were encoded twice from the starter values:
- run 2: the question-only schema (`H9_schema_anes_mip_v2.json`, 5 facets);
- run 3: the schema revised once after the dev review (`H9_schema_anes_mip_v2_rev.json`, 6 facets).

Neither schema saw these answers. Steps A–D are in `H9_anes_mip_review.md`. Every model step used the tool-less Haiku call through the headless CLI. The missed-point prompt was the content-free one (plan deviation 4).

**Files:**
- `H9_anes_mip_heldout200.json`: all outcomes;
- `H9_anes_mip_test200_qonly.json` and `H9_anes_mip_test200_revised.json`: the graphs (on the site under "Question graph").

Code: `qgraph/heldout.py`, the same as for the party-dislike question.

## Primary outcome: missed-point rate

Fresh calls read each answer next to its encoding, 50 answers per call, and listed any point the encoding could not express.

| Schema | Answers with a missed point | Rate | 95 % CI (Wilson) |
|---|---|---|---|
| Question-only (5 facets) | 79 / 200 | 39.5 % | 33–46 % |
| Revised (6 facets) | 85 / 200 | 42.5 % | 36–49 % |

- **Difference (revised minus question-only):** +3 points, 95 % CI −5 to +11 (Newcombe paired interval).
- **Exact McNemar test:** p = 0.53.
- **Paired table:**
  - 51 answers missed a point under both schemas;
  - 28 under the question-only schema only;
  - 34 under the revised schema only;
  - 87 under neither.

**Result: no improvement.** The revision did not reduce the missed-point rate on held-out answers. The interval excludes a reduction larger than 5 points.

**Why, as far as the audit shows** [reader note]:
- **Many kinds of missed point:** the checker named about 20 recurring kinds under each schema, each in 2–7 answers. Examples: tone or intensity; ranking of problems; comparisons with other countries or the past; wanting to keep something unchanged; systemic causes with no actor; causal links between problems.
- **The targeted kind did not recur:** "stated consequence", the dev review's top missed point and the reason for the new facet, is not among the recurring misses under either schema on these answers. So it was not the bottleneck on new answers.
- **A ceiling for a fixed schema:** "most important problem" answers are long (3.2 statements per answer) and range widely, so any schema of 5–6 facets leaves a long tail of uncovered points.
- **A richer starting schema:** the question-only schema here was already the largest replicate (5 facets) and had a cause and a remedy facet.

**Contrast with the party-dislike question** (section 10: −18 points, p = 1 × 10⁻⁵): that audit ran with a prompt that named the facet the revision added (deviation 4). This run used the content-free prompt. The two results differ in question as well as prompt, so this run alone cannot say how much of the earlier gain came from the prompt. A re-audit of the party-dislike runs with the content-free prompt would.

**Audit noise.** Run 3 was first audited on its codings before the parser repair (deviation 5). That audit found 75 of 200; the final one finds 85 of 200. About a quarter of the answers' codings changed in the repair, so the two audits are not of the same input. Even so, a 10-answer swing is a reminder that one audit call per 50 answers is a noisy instrument. The primary outcome uses the final codings only.

## Secondary outcomes

| | Question-only | Revised |
|---|---|---|
| Uncodable answers | 0 | 0 |
| Statements per answer | 3.21 | 3.17 |
| Values added during encoding, per 100 answers | 9.0 | 7.0 |

Re-encoding agreement: 100 of the 200 answers, vocabulary frozen, Krippendorff α (MASI) with a 95 % bootstrap interval over answers.

| Facet | Question-only | Revised |
|---|---|---|
| problem_domain | 0.80 (0.73–0.86) | 0.90 (0.84–0.95) |
| problem_direction | **0.60** (0.48–0.71) | **0.63** (0.52–0.74) |
| stated_cause | 0.86 (0.77–0.95) | 0.77 (0.66–0.87) |
| stated_remedy | **0.63** (0.40–0.81) | 0.70 (0.52–0.85) |
| stated_consequence | — | 0.75 (0.55–0.89) |
| nothing_to_report | 1.00 | 1.00 |

- **`problem_direction`:** stays below 0.667 under both schemas. The revision's tie-breaks did not fix it.
- **`problem_domain`:** improves with the revision (0.80 to 0.90).

## Parser repair before the outcome (plan deviation 5)

- **What went wrong:** the CLI encoder sometimes wrote value labels instead of value ids (whole batches), and wrote new-value references as `facet:NEWn` instead of `NEWn`. The parser dropped codes it could not resolve: 155 in run 2, 171 in run 3, 21 in the dev run. Answers left with no codes were retried, which hid the problem.
- **Fix:** the parser now accepts both forms; a label counts only if exactly one value in the facet has it. All three runs were rebuilt from their saved replies with no new model calls (`qgraph.build replay`). On an unaffected run, replay reproduces the coding exactly.
- **Effect:** after the repair, one unresolvable code remains (run 3). 24 answers in run 2 and 25 in run 3 now carry their first coding rather than the retry's.
- **Audits:** both were run on the repaired codings. Run 3's earlier audit, on the broken codings, is discarded.
- **Other runs:** the party-dislike and NHS runs, all encoded by sub-agents, have no dropped codes.

## Cost, step E

| | Calls | Tokens |
|---|---|---|
| Encode 200 answers, question-only | 9 | 215 k |
| Encode 200 answers, revised | 9 | 228 k |
| Audit and re-encoding, question-only | 8 | 196 k |
| Audit and re-encoding, revised (incl. the discarded pre-repair audit) | 12 | 311 k |
| **Total** | **38** | **950 k** |

## What this does and does not show

- **Shows:** on this question, one review-and-revise cycle on 300 dev answers did not reduce missed points on new answers, by the pre-stated outcome.
- **Shows:** the schema step is stable in its core (topic, cause) here as on the party question.
- **Does not show:** anything about the graph against a flat codebook. The H8 baseline comparison is still open.
