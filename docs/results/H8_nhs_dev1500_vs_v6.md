# NHS run 1 compared with the human v6 framework (exploratory, dev split)

Run 2026-12-04: `INDUCE_DATASET=nhs python -m induce.score --run 1 --split dev`. Full numbers are in `H8_nhs_dev1500_vs_v6.json`.

**This is not the pre-stated test.** The plan fixes the term-to-category matching on `map` and scores on `test`; neither split is tagged yet. Here, each human label is matched to its best induced term on the same 1,500 dev answers it is scored on, so the scores are optimistic. A permutation null controls for that. It shuffles the induced tags across answers and applies the same matching: 20 shuffles recovered 0 labels and gave a mean F1 of 0.11 (labels) and 0.17 (categories). So the agreement below is not an artefact of the matching.

The reference is one labeller per comment, so there is no human-human ceiling. The human framework was itself built inductively, by an analyst reading comments and making categories as they appeared.

## Headline

| | Induced codebook (49 terms) | Permutation null |
|---|---|---|
| v6 labels recovered (best induced term or subtree has F1 >= 0.5) | **11 of 45** with cases in dev | 0 |
| ... labels with >= 1 % prevalence | 6 of 23 | 0 |
| ... labels under 1 % | 5 of 22 | 0 |
| Final-framework categories recovered | **6 of 10** | 0 |
| Mean best F1, labels / categories | 0.36 / 0.51 | 0.11 / 0.17 |
| Adjusted mutual information: primary induced tag vs first human label | 0.44 | |
| ... induced top-level term vs first human category | 0.34 | |

The final framework groups labels into 10 categories. The package's grouping is for a later framework version, so it covers 29 of the 50 v6 labels directly. Six more are mapped by name to the label the final framework merged them into, for example "Number & deployment of staff" and "Staff responsiveness" to "Staffing levels & responsiveness". The other 15 are left out of the category level (listed in the JSON).

## Where the two codebooks agree

| Human label | Best induced term | F1 | Precision | Recall |
|---|---|---|---|---|
| Funding & use of financial resources | Funding, pay and recognition | 0.82 | 0.82 | 0.82 |
| Labelling not possible | Question left unanswered | 0.81 | 0.98 | 0.69 |
| Activities & access to fresh air | Activities and things to do | 0.77 | 0.86 | 0.69 |
| Staff manner & personal attributes | Praise for staff manner | 0.70 | 0.77 | 0.64 |
| Food & drink provision & facilities | Facilities and environment | 0.64 | 0.47 | 1.00 |
| Positive experience & gratitude | No comment or no answer | 0.57 | 0.75 | 0.46 |
| Staff continuity | Continuity of named clinician | 0.56 | 0.71 | 0.46 |
| Timeliness of care | Waiting and access (subtree) | 0.55 | 0.56 | 0.54 |
| Mental Health Act | Mental health detention and leave | 0.53 | 1.00 | 0.36 |
| Interaction with family/ carers | Involving family in care | 0.53 | 0.67 | 0.44 |
| Electronic entertainment | Internet and device access | 1.00 | (2 cases) | |

At category level, the recovered categories are Activities (0.73), Environment, equipment & catering (0.72), Access to medical care & support (0.64), Staff (0.63), General (0.56) and Mental Health specifics (0.53).

## Where they differ, and why

1. **"Nothing" means different things to the two codebooks.** In answer to "How could we improve?", the human labeller usually coded "Nothing." as *Positive experience & gratitude*, meaning nothing to improve. The builder coded it as *No comment or no answer*. That term's best human match is the positive label, with precision 0.75. Our split of "no suggestion" into "no comment" and "praise" therefore cuts across one human label. This is a judgement about what the answer means, not a tagging error, and the induced tree records it explicitly. It is also the largest single source of disagreement.
2. **The human framework codes topic and sentiment separately; ours nests sentiment inside topics.** Humans tag a comment like "Prompt, lovely driver" with *Positive experience* plus topic labels (*Timeliness of care*, *Staff manner*, *Transport*). The builder made a praise subtree: Praise for punctuality, Praise for staff manner, and so on. "Praise for punctuality" has precision 0.87 for *Timeliness of care*, but it sits outside the *Waiting and access* subtree. So no single induced subtree matches *Timeliness* or *Transport* well (0.55 and 0.32). A flat "topic" reading of our tree would score higher. Neither structure is wrong, but they answer different questions.
3. **Access is one theme for us, four for them.** Our "Waiting and access" covers what the framework splits into *Timeliness of care*, *Contacting services*, *Appointment arrangements* and *Appointment method*. All four pick our term as their best match, each with low precision (0.15–0.56). The builder never split this term: it was never flagged, because the split detector needs a clean two-way split in the embeddings.
4. **Topics the builder missed or blurred:**
   - *Organisation & efficiency* (F1 0.07)
   - *Cleanliness, tidiness & infection control* (0.19)
   - *Staff responsiveness* (0.18)
   - *Information provision & guidance* (0.17)
   - *Care plans* (0.11)
   - *Referrals & continuity of care* (0.21)
   - *Impact of treatment/ care* (0.23)

   Some of these have 15–33 cases in dev, enough that a theme should have formed. Two parts of the induced codebook are too coarse for them: "Staff and care quality" (167 answers, best match only 0.41) and "Information and communication".
5. **Themes the builder found that the framework lacks.** Several induced terms are specific and precise but have no single human counterpart:
   - *Repeated or scripted questions* (its best human match is *Diagnosis & triage*, F1 0.44, precision 0.62; humans file call-handling questions under triage);
   - *Handover and hospital transfer delays* (ambulances waiting at A&E);
   - *Passed between services without help*;
   - *Help getting on and off vehicles*;
   - *Keep agreed plans and promises*;
   - *Too early to comment*.

   These are candidates for the "theme the reference lumped together" list in plan section 7, to review rather than count as errors.
6. **Recall is lower than precision almost everywhere.** Humans give 1.31 labels per comment on these answers (21 % have more than one); the builder gives 1.11 (17 %). Many answers carry a human topic label that the builder's 1–3 tags leave out.
7. **Rare labels.** 22 labels have fewer than 15 cases in dev (under 1 %), and 5 of them are recovered. With one or two cases, F1 of 1.0 is cheap. Five labels have no case in dev at all.

## What this does and does not show

- The induced codebook clearly tracks the human one: AMI 0.44, 6 of 10 categories recovered, and the null gives 0. Its biggest disagreements come from different design choices (what "nothing" means, sentiment as a separate axis) more than from wrong tags.
- It is not yet evidence for or against H8. H8 needs the matching fixed on `map`, scores on `test`, and the same numbers for baselines B1 (one-shot LLM codebook) and B2 (embedding clustering). In-sample numbers cannot rank methods.
- One fixable choice would change the scores a lot: whether sentiment is a separate axis. The framework has a separate sentiment column. The plan did not specify this, and changing it now, after seeing these results, would be fitting to the reference. If it is changed, it must be logged as a deviation and tested on a fresh dataset.
