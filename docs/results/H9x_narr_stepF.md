# H9x: an extension review, retested with step F on fresh inflation answers

Run 2026-12-04 under `docs/plan_question_graph.md` section 14. The method and rule were written and pushed before any code or model call.

**Files:**
- `H9x_narr_stepF.json`: paired scores for both arms;
- `H9x_narr_stepF_armA.json`, `H9x_narr_stepF_armB.json`: per-arm scores, with alignment maps and second-alignment checks;
- `H9_schema_narr_ext.json`: the proposed extension.

## 1. The extension review

1. **Audit.** 100 of the 700 `dev` answers in run 4 were audited; 31 had a missed point. The recurring kinds were:
   - politicians' motives;
   - tariffs, sanctions and support withdrawal;
   - import dependence;
   - reopening and lockdown phases;
   - uncertainty or non-answers.

   No recurring kind was a chain of causes, because the encoder already splits chains into separate statements.
2. **Proposal.** One fresh call proposed three optional facets, all of which validated:

   | Addition | Relation | Use (700 answers) | Max NMI | α (50 answers) | Gate |
   |---|---|---|---|---|---|
   | `perceived_motive` (self-enrichment, partisan spite, incompetence, …) | motive → responsible party | 11.3 % | 0.35 | 0.87 | **pass** |
   | `policy_instrument` (tariffs, sanctions, support withdrawal, …) | instrument → causal factor, "produces" | 11.7 % | 0.69 | 0.92 | **pass** |
   | `economic_phase` (lockdown, reopening, lagged effect) | none | 7.3 % | 0.69 | **0.53** | fail, stripped |

3. **Backfill.** All 700 answers were re-encoded with the extended schema (run 5). After the gates, run 6 is the result.

## 2. Step F on fresh answers (pre-stated)

**Data:** `test` answers 201–400 in the step F order (not used before). Each arm encoded them with its vocabulary frozen.
- **Arm A:** run 4, the question-only schema, vocabulary from 700 `dev` answers.
- **Arm B:** run 6, the extended schema.
- 558 reference edges, 158 of them chains.

Edge F1, pooled; 95 % percentile bootstrap over answers, 2,000 paired resamples:

| | Precision | Recall | F1 |
|---|---|---|---|
| Arm A graph | 0.69 | 0.54 | 0.609 |
| Arm A star | 0.68 | 0.51 | 0.581 |
| Arm B graph | 0.70 | 0.55 | 0.616 |
| Arm B star | 0.69 | 0.51 | 0.587 |

| Difference | Point | 95 % CI |
|---|---|---|
| **Primary: B graph − B star** | **+0.030** | **+0.008 to +0.052** |
| B graph − A graph (what the extension adds) | +0.007 | −0.008 to +0.023 |
| A graph − A star (step F replicated on fresh answers) | +0.028 | +0.006 to +0.050 |

**Decision under the pre-stated rule: it passes.** The interval for B graph − B star lies above 0.

## 3. Why the pass should not be read as a win [reader note]

1. **The extension did not cause it.**
   - Arm A, with no extension, beats its star by the same margin (+0.028), and B − A includes 0.
   - The chain edges that match the reference come entirely from the original *cause is attributed to party* relation: government → energy prices (18 of 18 right in B) and government → government spending (19 of 32).
   - The new *instrument → factor* and *motive → party* relations drew no chain that the reference contains.
2. **One alignment choice decides the outcome.**
   - The scored alignments mapped `demand_stimulus_spending` to *government spending*. The stability alignments mapped it to *demand in general*.
   - With the second alignment, both arms' graphs lose to their stars (A −0.007, B −0.016).
   - This is the same value that sank step F, where both alignments chose *demand*. So the plan's rule (first call scored, second reported) gives a pass that a second call reverses.
3. **Why arm A now beats its star while step F's run 2 did not.** Both use the same schema. The difference is the alignment choice above, plus a vocabulary built on 700 `dev` answers rather than on the test answers themselves.

## 4. What this shows

- **The extension review works as a governed procedure.**
  - The audit found real uncaptured content.
  - The proposals were sensible and distinct (NMI ≤ 0.69).
  - Two facets coded reliably (α 0.87 and 0.92) and were kept.
  - The weakest, a facet about timing, was caught by the α gate.
- **It does not give the graph a result.** Its additions describe *why* and *by what means*, which the reference graphs do not code. What it could not supply is cause → cause chains: the audit does not see them as missed, because the encoder lists linked causes as separate statements.
- **Step F is fragile to alignment.** Any future graph test on this dataset should fix the value-to-node map by a rule decided in advance (for example, two calls must agree, otherwise "none"), or score each value under both mappings.

**Cost:** about 1.23 M Haiku tokens (backfill 734 k; audit, proposal, reliability, frozen encodings and alignments 496 k). There were no failed calls.
