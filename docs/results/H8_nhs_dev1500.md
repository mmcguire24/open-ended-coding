# H8 on NHS patient feedback: run 1 over the whole dev split (1,500 answers)

Run 2026-12-03. This continues `H8_nhs_m2_pilot.md` (answers 1–500) through all 1,500 dev answers: 1,187 distinct texts, with reviews at 500, 1,000 and 1,500. Fresh Claude Haiku sub-agents did every LLM step, one agent per step (22 steps). Every agent made exactly two tool calls. **Nothing was scored:** the reference labels were not loaded.

Files:
- `H8_nhs_dev1500_codebook.json`: the final codebook (v4), with terms, rules and the full log;
- `H8_nhs_dev1500_counts.json`: aggregate tag counts;
- `H8_nhs_examples.json` and `H8_bes_examples.json`: example answers per term (selection rule below).

## Result

The final codebook (v4) has 49 live terms: 36 active and 13 provisional. 22 of them sit under a parent. 256 of the 1,500 answers (17 %) carry more than one tag.

| Theme (primary tag) | Answers | Examples (count if repeated) |
|---|---|---|
| Praise without a suggestion | 303 | "Very good." (5) · "Very helpful." (4) |
| ↳ Praise for staff manner | 174 | "Brilliant staff." · "Staff very caring." |
| ↳ Praise for punctuality | 68 | "Prompt." · "On time." |
| ↳ Praise for clear communication | 9 | "Got all my answers." · "111 service gave calm clear advice." |
| ↳ Praise for reliability and consistency | 6 | "Regular and reliable." |
| No comment or no answer | 268 | "Nothing." (127 in two spellings) · "Did not answer" (45) · "Can't think of anything" |
| ↳ Too early to comment | 2 | "After only one visit I can't comment." |
| Waiting and access | 153 | "Came sooner" (2) · "Waiting time" |
| ↳ Transport timing and journey | 32 | "Be on time." · "Stop noisy shaky ambulances." |
| ↳ ↳ Help getting on and off vehicles | 6 | "I am disabled and need help to get on and off the ambulance." |
| ↳ Passed between services without help | 10 | "Took nearly 2 hours for my call to be answered to be told to call my gp" |
| ↳ Handover and hospital transfer delays | 7 | "Waiting times in A&E hold up calls to help public." |
| Staff and care quality | 109 | "More staff." (2) · "Being honest." |
| ↳ Follow-up and discharge decisions | 10 | "To be seen more often." · "Let me out sooner." |
| ↳ Staff training and education | 5 | "Some training for bank staff." (2) · "More mental health training" |
| Question left unanswered | 100 | "Did not answer" (98) |
| Information and communication | 39 | "Communication." · "Keeping in touch more." |
| ↳ Accessible communication support | 5 | "Operators found difficult to talk to me as I am partially deaf…" |
| Unrelated or out-of-scope comment | 29 | "I had a bad fall." · "Terrible tooth ache" |
| Facilities and environment | 28 | "Parking" · "Bigger meals." · "More hot drinks" |
| Keep the service as it is | 18 | "Keep doing what you're doing." |
| Activities and things to do | 15 | "More activities and games." |
| Service rules and restrictions | 13 | "Allow friends/family in the room." · "COVID restrictions." |
| ↳ Mental health detention and leave | 3 | "More leave." · "Let me go home." |
| Repeated or scripted questions | 11 | "Having to go through the same questions a few times…" |
| Funding, pay and recognition | 8 | "Pay the staff more!" · "Add more funding." |
| 22 further terms | 1–8 each | e.g. Joined-up working with other services; Face-to-face rather than video contact; Keep agreed plans and promises |
| Uncodable | 6 | "N/a" (3) · "w" |

All 46 terms with publishable examples, up to 5 examples each, are in `H8_nhs_examples.json` and on the site.

## Findings

1. **No saturation.** Each 500-answer window added 13, 11 and 12 active terms, so there is no slowdown at all; the stopping rule needs fewer than 2 per 1,000. With 1,187 distinct texts in 1,500 answers, the dev split ran out long before the codebook settled. A full NHS build needs either a larger dev split (the "could improve" pool has 3,384 answers in all) or a rule that stops proposing terms for single answers.
2. **On an "improve" question, 37 % of answers are praise.** After the review at 1,000 split "No suggestion or praise" in two, the re-tag gave praise its own subtree: staff manner, punctuality, communication, reliability. That is a real feature of FFT data: the follow-up comes after a rating, and many people explain the rating. Whether the human framework also separates praise themes will show in scoring.
3. **Builder bugs found and fixed during the run.** Each fix comes with a test, and there are 22 tests in all.
   - **Review proposals could not refer to each other (fixed mid-run).** At the review at 1,000:
     - the accepted split of "No suggestion or praise" was refused, because its two parts named each other by temporary reference;
     - a new "Question left unanswered" term was refused for the same reason, and the fallback rule then sent its 99 answers to "Information and communication".
     After the fix, the run was rebuilt by replaying all 12 saved agent replies through the fixed code. Every regenerated request was checked to be byte-identical to the original, so no agent had to be re-run. Only the review at 1,000 changed. The original state is kept locally as `run_1_orig`.
   - **A refused new term no longer sends answers to a fallback term.** This applies to uncovered clusters and new parents. Those answers now stay where they were.
   - **Re-tags go in batches** of 100 distinct texts. Before this fix, the 414 texts from the split went into one request, which was withdrawn before any agent saw it.
   - **Fixed after the run; it affects this run's numbers.** When a review assigns a cluster of answers, the cache that gives identical texts the same tag was not updated. Later copies of "Did not answer" therefore came back uncodable, and the review at 1,500 put them under "No comment or no answer". As a result, the same text sits under two terms: 98 answers in "Question left unanswered" and 45 in "No comment or no answer". Those two terms also overlap in meaning, and a merge review should have caught that.
   - **Fixed after the run; it affects one answer.** An answer the agent left out of its reply was set to uncodable; it was a clear praise answer. Such answers now go back on the re-tag queue.
4. **The reviewer's intent and the split operation differ.** The reviewer said the old term "is kept as the parent of both parts". The split operation instead retires the old term and puts both parts at its level. If parent-keeping splits are wanted, `split` needs a mode for it.
5. **A sound term was refused for listing four nearest terms where three are allowed** ("Simpler, less burdensome processes"). Truncating to three would be more useful than refusing.
6. **The merge and parent flags stayed uninformative.** Each review had the maximum 10 merge flags, all kept, plus a parent group covering nearly every top-level term. This matches pilot finding 4; calibrating on term centroids is still the open fix.
7. **Cost.**
   - About 150k input tokens and 20k output tokens over 22 steps, roughly $1.00 at Opus 5.5 API prices before thinking. Long example answers in the review requests are a large share of the input.
   - The sub-agents used about 2.0M tokens: 610k for answers 1–500 and 1.38M for answers 501–1,500.

## How the examples were chosen (`analysis/h8_examples.py`)

Both datasets are public: the BES Mellon et al. package is CC0, and the NHS data was published by NHS England on GitHub under MIT. Examples are picked by a fixed rule, not by hand:
- only dev answers whose *primary* tag is the term;
- distinct texts ranked by how many answers gave them, then shorter first;
- at most 40 words.

For NHS, the script also skips:
- answers the labellers flagged for a safeguarding concern (the personal-information column is empty in this file);
- any answer with a capitalised word mid-sentence outside a short allowlist, because it could be a name (60 answers skipped);
- any answer that mentions self-harm, suicide, or a named mental-health symptom or test (6 skipped).

The selected examples were then read in full before publishing. No answer text appears anywhere else in the repository.

## Before scoring and the next runs

1. Calibrate merge and parent thresholds on term centroids (finding 6).
2. Decide how to stop single-answer terms (finding 1).
3. Truncate over-long `nearest` lists instead of refusing (finding 5).
4. Write the multi-label scoring module, then score this run against the v6 framework, alongside baselines B1 and B2.
