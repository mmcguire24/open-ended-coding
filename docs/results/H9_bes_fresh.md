# H9 with a split review, retested on fresh BES data

Run 2026-12-04 under `docs/plan_inductive_codebook.md` section 13. The method and the rule were written before any code or call; the run notes there were written before any fresh-sample tag or score. Scores are in `H9_bes_fresh.json`.

**Fresh data:** 10,000 answers drawn at random from BES `rest` (seed 20261205), from 9,110 respondents. `rest` shares no respondent with `dev`, `map` or `test`, and had not been used before. 46 of the 47 detailed categories occur in it.

## 1. The split review split nothing

| Arm | Which values were reviewed | Decisions |
|---|---|---|
| **H9s** (pre-stated) | Values with ≥ 40 answers whose answers split cleanly in two (silhouette ≥ 0.25): energy_supply, external_events, worsening | 3 × keep |
| **H9sx** (exploratory) | Every issue value with ≥ 5 % of dev answers, whatever the silhouette. This includes `cost_of_living_economy` (1,492 answers). | 5 × keep |

- **The embedding found the right split, but the rule did not pass it on.** The two clusters inside `cost_of_living_economy` are exactly "economy" against "cost of living", the line BES draws. But their silhouette is 0.148, below the 0.25 cut.
- **The model then declined the split.** When the value was sent for review anyway (H9sx), the model judged that "cost of living" and "inflation / the economy" differ only in wording, not in issue.
- So both arms leave H9 run 1's vocabulary unchanged, and H9 = H9s = H9sx.
- **Under the pre-stated rule, the split review does not work: it changes nothing.**
- Cost: 32 k tokens for the 8 review calls.

## 2. Replication: H9 against B1 on fresh data (pre-stated as "also reported")

Both methods used their section 12 frozen tags for texts they had already tagged. Only the 1,689 new distinct texts were tagged (H9: 582 k tokens; B1: 136 k). No text was left untagged. The mapping is fixed on `map`. Intervals are point ± 1.96 bootstrap SD, resampling respondents.

**47-category level (46 present)**

| Method | Recovered (F1 ≥ 0.5) | Rare (< 1 %) recovered | AMI |
|---|---|---|---|
| **H9** issue facet | **24 / 46**, 0.52 (0.46–0.58) | **10 / 31** | 0.843 (0.837–0.849) |
| **B1** one-shot | 16 / 46, 0.35 (0.31–0.39) | 2 / 31 | **0.881** (0.875–0.887) |
| **H9 − B1** | **+0.17 (+0.11 to +0.24)** | | **−0.038 (−0.043 to −0.033)** |

**13-category level**
- Recovery: 9 / 13 each.
- AMI: H9 0.851, B1 0.815, so H9 − B1 = **+0.036** (+0.030 to +0.042).

**Section 12 on `test`, for comparison:**
- H9 − B1 recovery: +0.14 (+0.08 to +0.20);
- AMI at 47 categories: −0.041;
- AMI at 13 categories: +0.028.

**The pattern replicates on unused data.** H9 recovers clearly more categories, mostly the rare ones. B1 has clearly higher AMI at the detailed level. H9 has higher AMI at the broad level.

**Why** [reader note]: the cause is the same as in section 12.
- B1 separates *living costs* (F1 0.91) from *economy-general* (0.94).
- H9's merged value reaches only 0.63 and 0.51 on them.
- Every other large category is equal: coronavirus, immigration, environment and politics-negative are all within 0.01.

**Human ceiling** (343 double-coded fresh answers): AMI 0.87, and 31 of 35 categories recovered.

## What this shows [reader note]

1. **H9's recall advantage is real.** It replicated on 10,000 answers that played no part in any choice, with a similar margin (+0.17 against +0.14; the intervals overlap).
2. **Its AMI deficit is one merge, and neither tool tried here fixes it.**
   - The label-free embedding rule saw the split but judged it too weak.
   - The model judged it not worth making.
   - Splitting *cost of living* from *the economy* is a convention of the BES coders, not something the answers force. A method that learns categories from the answers alone has no reason to draw that line. B1 drew it, either from its 500 answers or from prior knowledge of UK issue categories; this run cannot tell which.
3. **The pre-stated prediction failed:** H9s does not close the AMI gap. A split step that would draw that line needs either a lower silhouette cut or a reviewer told to prefer finer values. Either is a new method, and would need new fresh data to test.
