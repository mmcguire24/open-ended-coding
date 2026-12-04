# Reflection: what would actually help survey researchers? (2026-12-04)

This note pauses H8 after the NHS comparison (`docs/results/H8_nhs_dev1500_vs_v6.md`). It reads 28 more papers on open-question coding, thematic analysis and LLM theme discovery, and asks whether "build a codebook that recovers the human one" is the right target.

**What was read.** All 28 papers were checked in OpenAlex (title, authors and DOI match) and added to `lit/papers.json`. For 18 I read the abstract (status `abstract_read`); the other 10 are standard references and are marked `to_read`. Nothing below comes from full texts. Claims about a paper are paraphrased from its abstract, and the rest is marked [reader note]. No reading records were written, because the template asks for a full reading.

## 1. What survey researchers use open questions for

The survey-methods papers name a small set of jobs:

| Job | Source | What the researcher needs out of it |
|---|---|---|
| Find issues the closed questions missed (a "safety net") | O'Cathain & Thomas 2004; Singer & Couper 2017 | Themes not covered by the closed items, with how common each is |
| Elicit first-order concerns without priming | Ferrario & Stantcheva 2022 | The share of people raising each concern, and **gaps between groups** (they report large partisan gaps) |
| Understand how respondents read the question | Singer & Couper 2017 | Answers showing misunderstanding, by question |
| Quantify themes, representative of the population | O'Cathain & Thomas 2004 | Prevalence with sampling error, weighted |
| Depth: stories from chosen groups | O'Cathain & Thomas 2004 | Good example quotes, chosen with care |
| Measure a latent trait (knowledge, position) | DiGiuseppe & Flynn 2026 | A score per respondent, not categories |
| Infer a stable attitude behind a narrow answer | Hobbs & Green 2025 | A measure that is stable within a person over time |

O'Cathain & Thomas also note that many collected open answers are never analysed. They put this down to the answers being neither clearly qualitative nor clearly quantitative, and to the expertise needed.

[reader note] Almost none of these jobs ends with "a codebook". The codebook is a means. The ends are **prevalence, group differences, things the closed questions missed, representative quotes, and sometimes a scale**. Our pipeline already makes three of the ingredients (themes, tags, quotes). It does not yet output any of the ends.

## 2. What thematic analysis says about "recovering the human codebook"

- Braun & Clarke (2021) separate several kinds of thematic analysis that differ in philosophy and procedure. They argue that coding-reliability checks are not a universal quality standard: in their reflexive version, themes are made by the analyst, not found in the data.
- Hsieh & Shannon (2005) distinguish conventional (inductive), directed (starting from theory) and summative content analysis. MacQueen et al. (1998) and O'Connor & Joffe (2020) cover codebooks and intercoder agreement in team coding.
- [reader note] Our NHS comparison fits this. The biggest disagreements with the v6 framework were choices any analyst could make either way: what "Nothing." means, and whether sentiment is its own axis. They were not tagging errors. So F1 against one analyst's scheme measures **agreement with one reasonable interpretation**, not validity. It is still useful as a sanity check. But H8's primary outcome assumes there is one right codebook to recover, and that assumption is weak.

## 3. How close existing LLM theme-discovery tools are to H8

| Tool | What it does (from the abstract) | Overlap with H8 |
|---|---|---|
| TopicGPT (Pham et al. 2024) | LLM proposes named topics with descriptions, then assigns them. Matches human Wikipedia categories better than baselines (harmonic-mean purity 0.74 vs 0.64). Users can edit topics. | High: this is close to our baseline B1 |
| LLooM (Lam et al. 2024) | Concept induction: high-level concepts with explicit inclusion criteria, refined iteratively. Better quality and coverage than topic models. Built into a mixed-initiative tool. | High: our terms with include/exclude rules are concepts in this sense |
| TnT-LLM (Wan et al. 2024) | Phase 1: zero-shot, multi-stage taxonomy generation and refinement. Phase 2: LLM labels train a cheap classifier for scale. | High: the same two phases as our build-then-tag plan |
| Clio (Tamkin et al. 2024) | Privacy-preserving, hierarchical summaries of patterns across millions of conversations, with no human reading raw text | Medium: hierarchy and privacy matter for restricted survey data |
| D5 (Zhong et al. 2023) | Given a research goal and **two corpora**, describes in plain language how they differ. Scored on validity, relevance, novelty and significance. | Low today, but see section 5 |
| Inductive TA with LLMs (De Paoli 2024; Mathis et al. 2024) | LLMs reproduce many themes of human inductive analysis of interviews; the papers also discuss its limits | Medium |

[reader note] Iterative LLM theme building with definitions and inclusion rules is now common. What H8 adds is the **governance**: provisional terms, distinctness tests, a logged merge and split history, saturation, and an audit trail. That is closer to "transparency" (Conry-Murray 2024, already in the list) than to accuracy. Under the CLAUDE.md rule, H8's novelty is `partly_done` at most, and the claim worth testing is about stability and auditability, not recovery.

## 4. What the validity literature suggests we measure instead

1. **Do the codes lead to the same substantive conclusions?** Soria (2026), on 3,200 multi-label responses:
   - LLM coders reached 82–97% agreement per category, but reproduced the full human label set for under 60% of responses.
   - They assigned about 67% more categories per response, and agreed less well for some demographic groups.
   - Rankings of categories were largely preserved (pooled Spearman ρ = 0.75), but over-coding could still create group differences the human codes did not support.

   [reader note] This is the failure that matters to survey researchers. It is what our estimation work (H1, prediction-powered inference) is built to correct.
2. **Is the measure stable within a person?** Hobbs & Green (2025) validate on panel data, where the same people answer the same open question at several times. They use within-person correlation over time as the criterion, and their method beats hand-coding of narrow categories, topic models and LLM output on it. [reader note] This needs **no reference codebook**, and BES is a panel with repeated "most important issue" answers. That makes it a label-free, computable outcome for any discovered structure.
3. **Keep discovery and estimation apart.** Egami et al. (2022) show that learning a text representation from the same data used for inference can create an identification problem or overfit. They propose a split-sample workflow. [reader note] Our dev/map/test split already follows this. It is the theoretical reason the NHS in-sample numbers must not be reported as a result.
4. **Hand over the coding, keep the concept.** Hudde & Taflinger (2026) let researchers build the typology and give the standard coding to an LLM, which beat student assistants. Halterman & Keith (2025) find that open-weight LLMs follow real codebooks poorly zero-shot, and that instruction tuning helps. The review by von der Heyde et al. (2026) of 136 studies concludes that LLMs suit broad aggregate patterns better than nuanced individual codes.

## 5. Implication: what to build

[reader note, for discussion] The most useful thing for a survey researcher looks less like "a codebook" and more like **an analysis of an open question that they can audit**. It would deliver:

1. **A theme map.** Named themes with definitions, include and exclude rules, and example quotes. We have this; the governance log is the audit trail.
2. **Prevalence with honest uncertainty.** For each theme, the estimated share, corrected with a small human or adjudicated audit sample through prediction-powered inference, with intervals. This connects H8 to H1.
3. **Group differences.** Which themes differ by party, age or region, with tests and multiple-comparison control. This is the D5 / Ferrario & Stantcheva use, and where Soria shows LLM coding goes wrong.
4. **What the closed questions missed.** Themes with no matching closed item in the same survey (the safety-net use).
5. **Diagnostics a researcher can check.** Stability across answer orders and reruns; within-person stability over panel waves (Hobbs & Green); coverage (the share of answers left uncodable); saturation.

**Possible evaluation outcomes that do not assume one true codebook.** All are computable on public data with no new human coding.

- **Conclusion agreement.** Do theme prevalence rankings and group-difference signs from our pipeline match those from the human codes? Use BES and NHS on `test`. The baseline is a one-shot LLM codebook.
- **Test-retest stability.** Within-respondent agreement across BES waves, against topic models (STM), a one-shot LLM codebook and hand codes.
- **Order and rerun stability.** ARI between builds on shuffled answer orders. This is already a secondary H8 outcome, and the governance should help here if anywhere.
- **Recovery F1 against the human scheme.** Kept, but as a secondary sanity check.

## 6. Questions for the user before changing the plan

1. Should H8's primary outcome move from recovery F1 to conclusion agreement plus stability? This would be a logged deviation, decided before the `test` split is tagged, so it is still allowed.
2. Should the next build step be the estimation layer (prevalence with intervals, and group differences), rather than further codebook tuning?
3. Should "what the closed questions missed" be tried on BES, which has closed issue items alongside the open "most important issue" question?
