# H8 milestone 2 pilot: seed, first 500 dev answers, first review (run 1)

Run 2026-12-03. Run 1, answer order seed 1, dev split only. **No scoring was done:** BES codes were not loaded, and the builder ran unchanged from milestone 1 apart from `induce/build.py` (the request/apply loop). The frozen codebook is in `H8_m2_pilot_codebook_v2.json` (terms, rules and the full change log; no answer text).

## How the LLM steps were run (deviation 4)

The plan (section 9) calls for Claude Opus 5.5 through the API. No API key was set, so the pilot used **fresh Claude Haiku sub-agents, one per step**, with a file-based protocol:

- `python -m induce.build next` writes the request (prompt + codebook + answers) to a file;
- a new sub-agent with no prior context reads only that file and writes one JSON reply;
- the run discarded any agent that made more than two tool calls (none had to be discarded);
- `python -m induce.build apply` checks and applies the reply (`induce/pilot_step.sh`).

The orchestrating session never wrote a tag, a term or a review decision. It had seen BES category labels while working on H1, so it is barred from the LLM steps.

## What happened

| Step | Kind | Unique texts | Result |
|---|---|---|---|
| 001 | seed (question only) | 0 | 5 top-level terms |
| 002 | tag | 100 | 10 terms added, 1 refused (see bug below) |
| 003 | tag | 100 | 2 terms added |
| 004 | tag | 6 | 0 added (the other 494 answers repeated texts already tagged) |
| 005 | review at 500 | – | 8 terms auto-promoted; 2 parent groups flagged, 1 accepted |

500 answers were covered by 206 distinct texts. 20 answers have more than one tag and 2 are `UNCODABLE`. The codebook is now v2, with 13 active and 5 provisional terms, of which 7 sit below the root.

Primary-tag counts over the first 500 answers:

| Term | n |
|---|---|
| Covid-19 pandemic | 176 |
| Economy and jobs | 128 |
| Social welfare and health | 30 |
| Climate and environment | 29 |
| Immigration | 29 |
| Government and politics | 22 |
| Ukraine war and Russia (under Security) | 15 |
| Energy prices and bills (under Economy) | 15 |
| Government corruption and dishonesty (under Government) | 13 |
| Brexit and UK union | 12 |
| Security and foreign affairs | 11 |
| Economic recovery and growth (under Economy) | 10 |
| Inequality and unfair distribution | 3 |
| Don't know or no answer | 2 |
| Moral and social decline; Injustice and unfairness; Everything or too many problems | 1 each |

The review created one parent, "No single problem named", over "Don't know" and "Everything or too many problems". It kept a nine-term group at the root. No merge, split or uncovered cluster passed its threshold.

## Findings

1. **The seed is US-centric.** The question says "the country" without naming it, so the seed includes Medicare, Congress and the president. It has no pandemic, Brexit or environment terms. The answers fixed this in the first batch (Covid, Brexit and Climate were all added in batch 002). This supports the plan's design: the vocabulary has to come from the answers. It also means seed quality depends on how the question is worded, and the BES wording is still unverified (`QUESTION_VERIFIED = False`).
2. **Builder bug (fixed after the pilot; deviation 5).** In batch 002, "Cost of living and inflation" was refused because its `nearest` list pointed to a term proposed later in the same reply. Its answers went to "Economy and jobs". Proposals now wait until their references exist (`_add_proposals`, test `test_forward_and_cyclic_refs_within_one_reply`). The pilot itself was not re-run, so this run has no cost-of-living child term. Two other rules still refer to that label.
3. **Rule text can name terms that do not exist.** The seed's Immigration rule says to send some answers to "Social and cultural values", and the Economic-recovery and Energy rules name "Cost of living and inflation". Neither term exists. The governance checks look at ids, not at labels quoted inside rule text. Proposed check: the review flags any quoted label that matches no live term.
4. **The parent threshold is too loose for centroids.** The threshold of 0.67 is calibrated on pairs of single answers. Centroids are averages, so they sit closer together, and 9 of the 13 root terms fell into one flagged group. Haiku rightly kept them separate, but the flag carries no information. Proposed fix: calibrate the parent threshold on centroid pairs from shuffled tag assignments, or flag only groups of 2–4 terms.
5. **Saturation is far off:** 13 new active terms per 500 answers is 26 per 1,000, against the stopping rule of fewer than 2.
6. **Measured cost.**
   - All five requests total 35.8 KB, about 9k input tokens. All replies total 16.4 KB, about 4k output tokens.
   - At Opus 5.5 API prices ($4 / $20 per million) that is about $0.12 per 500 answers before thinking tokens. Dev has 1,249 distinct texts, so a full build should cost well under the $15 in plan section 9, even with thinking.
   - Sub-agent route: each fresh agent used 70k–84k tokens. Nearly all of that is fixed per-agent overhead, not the request. That is about 0.4M Haiku tokens per 500 answers, so this route costs far more than the API.

## Before milestone 3 (needs a go-ahead)

- Decide which LLM runs the full builds: the API (needs a key; plan as written) or sub-agents (Haiku or another model, logged as a deviation).
- Apply the fixes for findings 3 and 4, or decide to keep them as they are.
- Verify the BES question wording for waves 21–23.
- Then start runs 1–3 from scratch, so that all three use the same code.
