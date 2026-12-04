# Does scoring only the first value fix the weak facets?

Run 2026-12-04. No model calls. It follows `H9_alpha_diagnosis.md`. Code: `qgraph/alphafirst.py`; numbers: `H9_alpha_first.json`.

**Method.** Both codings of each existing re-encode check were rebuilt with their value order intact: the first coding from the run's state, the second from the saved replies.
- **Check that the rebuild is right:** recomputed full-set α equals the reported α to 3 decimals for all 21 facets.
- **First-value α:** nominal α on the value in the first statement that fills the facet. Empty counts as a value.
- **Filled-first α:** the same, on answers where both codings fill the facet.
- **Intervals:** 95 % percentile bootstrap over answers, 1,000 resamples.
- These five checks are the ones whose reply files could be matched unambiguously. They cover every flagged facet.

| Facet | Reported α (all values) | First value only (95 % CI) | First value, both filled |
|---|---|---|---|
| ANES `target` (scale-up, check 2) | 0.58 | 0.53 (0.28–0.73) | 0.70 |
| ANES `target` (check at 1,301) | 0.63 | 0.64 (0.45–0.79) | 0.83 |
| MIP `problem_direction` | 0.49 | 0.43 (0.24–0.61) | 0.73 |
| CFPB `consequence` | 0.64 | 0.69 (0.57–0.79) | 0.83 |
| CFPB `prior_contact` | 0.69 | 0.69 (0.56–0.81) | 0.88 |
| CFPB `responsible_party` | 0.66 | 0.68 (0.49–0.83) | 0.69 |
| CFPB `issue_type` | 0.62 | **0.73** (0.62–0.82) | 0.73 |
| ANES `conduct_fault` | 0.76 | 0.80 (0.71–0.89) | 0.81 |
| MIP `problem_domain` | 0.86 | **0.95** (0.90–0.99) | 0.95 |
| Inflation `causal_factor` | 0.80 | **0.91** (0.84–0.97) | 0.91 |

## Findings [reader note]

1. **Scoring the first value helps topic facets, not the weak role and evaluation facets.**
   - Facets where most answers carry several values gain 0.05–0.11: CFPB issue type, MIP domain, inflation cause, ANES conduct.
   - The weak facets barely move. ANES target goes 0.58 → 0.53 and 0.63 → 0.64; MIP direction 0.49 → 0.43; CFPB consequence 0.64 → 0.69; prior contact 0.69 → 0.69.
2. **The weak facets fail on whether the facet is filled, not on which value.**
   - Where both codings fill the facet, first-value agreement is 0.70–0.88 for target, direction, consequence and prior contact.
   - Over all answers it is 0.43–0.69. The difference is answers where one coding fills the facet and the other leaves it empty.
3. **CFPB `responsible_party` is the exception.** It stays at about 0.69 even when both fill it. Its problem is the *loan servicer* vs *private lender* overlap, which needs a sharper definition or a merge.

## What this means for the fixes

- **One primary value:** worth adopting for topic facets (+0.05 to +0.11 here). It does not rescue the weak facets.
- **For the weak facets,** the fix to test is one aimed at whether the facet is filled at all: a required quoted phrase, or a stated "the answer says nothing about this" option. Where both codings fill these facets, the values already agree acceptably.
- **Caveat:** first-value α is a nominal α on one value, while the reported α is MASI on sets, so the two are not strictly the same measure. Statement order also decides which value counts as first.
