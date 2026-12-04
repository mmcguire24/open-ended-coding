# H9 on CFPB student-loan complaints: schema stability, 200 dev narratives, facet review

Run 2026-12-04 under `docs/plan_question_graph.md` section 12, which was written and pushed before any model call on these texts. Steps A–C only; no revision and no held-out comparison yet.

**Data:**
- **Source:** CFPB complaint narratives, product "Student loan", received November–December 2024 (export 8 of the CFPB narratives archive).
- **Size:** 1,227 complaints. The 69 over 600 words were excluded, leaving 1,158.
- **Splits:** dev 500, map 200, test 458.
- **Length:** median 158 words, about ten times the ANES "most important problem" answers.

**What the models saw:** the narrative text only, under the question "What happened?" with the CFPB context. They never saw the consumer's own sub-product, issue or sub-issue choices, or the company. Those sit in a separate reference file that no step read, and I checked that no request contains the form's issue labels.

**Encoder:** every step used the tool-less Haiku call through the headless CLI.

**Files:**
- `H9_schema_cfpb_sl_v2_r1..r5.json`, `H9_cfpb_sl_schema_stability.json`;
- `H9_schema_cfpb_sl_v2.json` (the medoid, r1);
- `H9_cfpb_sl_dev200.json` (vocabularies, graph, examples), shown on the site under "Question graph";
- `H9_cfpb_sl_review_dev200.json`.

## A. Five schemas from the same question

| Replicate | Facets | Relations |
|---|---|---|
| **r1 (medoid, used)** | **issue type · responsible party · consequence · prior contact** | issue → party; issue → consequence; prior contact → consequence |
| r2 | problem type · responsible party · reported harm · borrower response | party → problem; problem → harm; problem → response |
| r3 | problem type · responsible party · consequence · prior contact | problem → party; problem → consequence |
| r4 | problem type · responsible party · consequence | problem → consequence; party → problem |
| r5 | problem type · responsible party · consequence · consumer action | party → problem; problem → consequence; problem → action |

- **Medoid scores** (mean matched similarity): 0.88, 0.85, 0.87, 0.86, 0.84.
- **Retry:** r4's first reply was not valid JSON (a control character inside a string). One fresh call replaced it.

[reader note] This is the most stable of the three questions so far:
- **The shared core:** all five schemas have the same three-part core: what went wrong, who is responsible, and what it cost the consumer.
- **The fourth facet:** four of the five add one about what the consumer did, such as contacting the company or escalating.
- **Starter values:** the starters for "what went wrong" cover much the same ground as the CFPB form's own issue list (payments, balance or interest, programme eligibility, records, credit reporting). They were derived from the question alone.

## B. 200 dev narratives under the question-only schema

- **Encoding:** 20 calls of 10 distinct texts gave 349 statements (1.75 per answer).
  - 89 answers have one statement and 87 have two; 24 have three or more.
  - [reader note] That is fewer statements per answer than the 16-word MIP answers (3.4), even though these texts are ten times longer. The statement rule splits on distinct problems, and a complaint usually tells one problem at length.
- **Uncodable:** 0 answers.
- **New values during encoding:** 13.
  - 12 in `issue_type`: unauthorized use of payment or personal data; third-party loan-relief scam; school misrepresentation at origination; servicer communication conduct; fraudulent account opened; servicer unreachable or unresponsive; unsolicited outreach requesting personal data; no advance delinquency notice; predatory origination; communications not accessible; misadvice into forbearance; hardship postponement refused.
  - 1 in `responsible_party`: private lender.
  - [reader note] Several of these are fine-grained splits of starter values. For example, "servicer communication conduct", "servicer unreachable" and "communications not accessible" overlap.
- **Unresolved code:** one `NEW1` reference in batch 3 could not be resolved and was dropped.
- **Cost:** 377 k tokens over 20 calls, about 1,900 per answer.

## C. Facet review

| Facet | Share of statements | α (re-encoding, MASI) | Flag |
|---|---|---|---|
| issue_type | 100 % | **0.62** | α below 0.667 |
| responsible_party | 92 % | **0.66** | α below 0.667 |
| consequence | 79 % | **0.64** | α below 0.667 |
| prior_contact | 72 % | 0.69 | |

- **Redundancy:** no pair of facets exceeds NMI 0.8; the highest is issue type and consequence, at 0.25.
- **Relation support:** every relation has edges with at least 5 complaints. The strongest:
  - "contacted company, unresolved" *compounds* financial cost: 61;
  - account status or records *is attributed to* the loan servicer: 55;
  - balance or interest *leads to* financial cost: 47.
- **Reliability is lower than on the survey questions:** three of four facets are just under 0.667.
  - [reader note] A likely reason is that long narratives give room for more than one reasonable reading. Is a balance error "balance or interest" or "account records"? Is the cost "financial" or "time and distress"? The 12 issue values added during encoding also give the re-encoder more near-synonyms to choose between.
- **Missed points:** 34 of 50 narratives (68 %) had a point the encoding did not express, against 40 % for the MIP dev check. Recurring kinds named by the checker:
  - the court-order or injunction context, i.e. the SAVE litigation (5 narratives);
  - lost forgiveness or PSLF credit (4);
  - a cited settlement or regulator enforcement (4);
  - contradictory statements from the servicer (4);
  - the remedy the consumer asks for, such as a refund, a fee waiver or cancellation (3);
  - a legal claim or statute the consumer cites (3).
- [reader note] The most common missed point, what the consumer wants done, is one that two of the five replicates had as a facet ("borrower response", "consumer action") and r1 did not. The schema prompt's rule that a question asking for an action gets a "what should be done" facet did not fire, because "What happened?" does not ask for one.

## Cost, steps A–C

| Step | Calls | Tokens |
|---|---|---|
| A. Five schemas (one retry) | 6 | 52 k |
| B. Encode 200 dev narratives | 20 | 377 k |
| C. Re-encode 100, missed points on 50 | 5 | 169 k |
| **Total** | **31** | **598 k** |

## Not done

- **Revision and held-out comparison:** the revision (D) and the held-out comparison (E) need a go-ahead and outcomes written first (plan 12.3).
- **Reference labels:** the consumer's own issue and sub-issue labels are untouched. A later, pre-registered check could ask how the induced issue values line up with them.
