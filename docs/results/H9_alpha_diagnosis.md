# Why some H9 facets code unreliably: a decomposition of the disagreement

Run 2026-12-04, no model calls. This is option 1 of item 3 in `docs/analysis_2026-12-04.md`.
- **Code:** `qgraph/alphadiag.py`.
- **Input:** every existing re-encode, in which the same answers were coded twice with the vocabulary frozen.
- **Full table:** `H9_alpha_diagnosis.json` (all runs). It includes presence α and value α with 95 % percentile bootstrap intervals over answers (1,000 resamples), and the most common swapped pairs.

Each disagreement on a facet is one of three kinds:
- **presence:** one coding fills the facet and the other leaves it empty;
- **extra value:** both fill it, and one adds a value the other lacks;
- **swap:** both fill it, with different values.

| Facet (run) | α | Disagreements per 100 answers: presence / extra / swap | Value α when both fill it |
|---|---|---|---|
| ANES `target` (2,000 scale-up) | 0.58 | 7 / 7 / 4 | 0.73 (0.57–0.86) |
| MIP `problem_direction` (run 1) | 0.49 | **19 / 21 / 0** | 0.70 |
| CFPB `issue_type` | 0.62 | 0 / **23 / 21** | 0.62 (0.53–0.71) |
| CFPB `consequence` | 0.64 | 13 / 12 / 7 | 0.77 |
| CFPB `responsible_party` | 0.66 | 4 / 3 / **7** | 0.67 |
| CFPB `prior_contact` | 0.69 | **13** / 4 / 2 | 0.87 |
| *Reliable, for comparison:* inflation `causal_factor` | 0.80 | 0 / 18 / 8 | 0.80 |
| *Reliable, for comparison:* inflation `responsible_party` | 0.94 | 2 / 4 / 0 | 0.94 |

## Findings [reader note]

1. **No single cause; there are three kinds of failure.**
   - **Whether the facet is filled at all:** MIP direction, CFPB consequence and CFPB prior contact. Values are almost never swapped. MIP direction has 0 swaps in 100 answers: the coders agree *which* direction when both give one, and disagree on *whether* the answer states one.
   - **How many values to give:** "extra value" is the largest kind almost everywhere, even for the reliable `causal_factor`. Facets that take several values lose agreement whenever one coding adds a second, marginal value.
   - **Overlapping values:** CFPB `issue_type` (21 swaps, the largest pair being *account records* vs *servicer unresponsive*) and CFPB `responsible_party` (all 7 swaps are *loan servicer* vs *private lender*). For ANES `target`, swaps are few (4) and spread across pairs.
2. **The presence α for ANES `target` (about 0) is an artefact, not a finding.** The facet is filled in about 93 % of answers, so α on filled-or-empty collapses even though only 7 answers disagree. The counts are the better guide there.

## What this implies for the fixes

| Fix (from item 3) | Targets | Facets it should help |
|---|---|---|
| Require a quoted phrase, or leave the facet empty | presence | MIP direction, CFPB consequence and prior contact |
| One primary value, with any others as secondary (or score the primary only) | extra value | all multi-valued facets, ANES `target` |
| Merge or sharpen named pairs (servicer vs lender; records vs unresponsive) | swap | CFPB `issue_type`, `responsible_party` |

**A cheap next check (no model calls):** recompute α on the first value only. If extra values drive most of the gap, that alone should lift the flagged facets.
