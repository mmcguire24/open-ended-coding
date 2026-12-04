# H9 ANES "dislike about the party": the revised schema at 2,000 answers, and its evaluation

Run 2026-12-04 under `docs/plan_question_graph.md` section 10.5. Run 4 is run 3 (the revised schema, 200 held-out `test` answers) continued along the same answer order with the cheaper CLI encoder. It paused at 301 and at 1,301 answers, and is now complete at the **2,000** set in the plan. The evaluation below was written into the plan before answer 1,302 was encoded ("Completion to 2,000").
- **Status:** descriptive. Nothing here changes the step E outcome.

**Files:**
- `H9_anes_test2000.json`: graph, vocabularies and examples; on the site under "ANES party dislikes";
- `H9_anes_scale2000.json`: per-party shares with intervals, contrasts and reliability;
- `H9_anes_eval2000.json`: gate 3 α with bootstrap intervals (at 1,301 and 2,000) and the missed-point audit;
- `H9_anes_drift2000.json`: answers 1–1,301 against 1,302–2,000.

The 1,301 versions (`H9_anes_test1301.json`, `H9_anes_scale1301.json`) stay in the repo.

## Run

| | |
|---|---|
| Answers | 2,000 (995 about the Republican Party, 1,005 about the Democratic Party), from 1,836 respondents |
| Statements | 3,921 (2.0 per answer) |
| Uncodable answers | 11 |
| Dropped codes (parser) | 0 |
| Values at the end | stance 6, conduct 20, target 4, issue 14, group 8 (at 1,301: 6, 15, 4, 11, 7) |
| Encoding cost, answers 1,302–2,000 | 497 k tokens over 14 calls (about 710 per answer) |
| Evaluation cost | 126 k tokens (5 calls) |

## Evaluation

### Reliability (gate 3)

The same CLI encoder re-encoded 100 answers drawn at random from answers 201–2,000 (seed 20261204), with the vocabulary frozen. α is Krippendorff's α with MASI distance. The 95 % intervals come from resampling answers (2,000 resamples). The 1,301 column is the same check run at the earlier stop, and the run 3 column is step E's.

| Facet | α at 2,000 (95 % CI) | Exact agreement | α at 1,301 (95 % CI) | Run 3 α (95 % CI) |
|---|---|---|---|---|
| stance_fault | 0.83 (0.74–0.91) | 86 % | 0.81 (0.72–0.90) | 0.73 (0.62–0.82) |
| conduct_fault | 0.76 (0.67–0.84) | 75 % | 0.75 (0.66–0.83) | 0.72 (0.62–0.81) |
| target | **0.58** (0.40–0.73) | 82 % | 0.63 (0.46–0.77) | 0.68 (0.51–0.80) |
| issue_area | 0.87 (0.79–0.93) | 88 % | 0.89 (0.80–0.95) | 0.93 (0.87–0.98) |
| group_served_or_harmed | 0.79 (0.68–0.88) | 83 % | 0.82 (0.73–0.91) | 0.78 (0.67–0.89) |

- Four facets are above 0.667 and steady across the three checks.
- `target` is flagged again (below 0.667). Its intervals overlap at every check, so the drop from 0.68 to 0.58 is not distinguishable from noise.
- [reader note] Exact agreement on `target` is 82 %. One value ("party as an organisation or image") is in 75–84 % of answers, and with a dominant value α penalises the remaining disagreements heavily. Shares involving `target` should be read with that in mind.

### Missed points (coverage)

A fresh call read 50 answers drawn at random from answers 1,302–2,000 (seed 20261204) next to their encodings, and listed what the encoding could not express.

| | Answers with a missed point | Rate | 95 % CI (Wilson) |
|---|---|---|---|
| Run 4, answers 1,302–2,000 (50 audited) | 22 / 50 | **44 %** | 31–58 % |
| Run 3, step E held-out (revised schema, 200 audited) | 90 / 200 | 45 % | 38–52 % |

- The rate on late answers is the same as on the held-out test, so coverage did not degrade as the run grew.
- **Not a like-for-like comparison:** step E's auditors were agent calls reading 50 answers each, while this one is a single CLI call. One audit of 50 answers can move by around 10 answers between runs (see the MIP review).

Recurring missed points named by the auditor, paraphrased:
1. a bare emotional reaction with no stated content (disgust, fear);
2. equal blame, or a comparison across both parties;
3. betrayal of the party's professed principles or patriotism;
4. impeachment or abuse of procedure;
5. a complaint aimed at an opposing figure;
6. a policy said to have failed over time.

[reader note] Items 1 and 2 are kinds of answer the schema has no place for: `stance_fault` "general dislike" absorbs 1 only partly, and nothing records a comparison. Item 3 is close to "inconsistent positions" but is about values, not policy.

### Drift: do the later answers change the picture?

For each party and value used by at least 5 answers, the share in answers 1–1,301 is compared with answers 1,302–2,000 (Fisher exact, Benjamini–Hochberg q = 0.1). 5 of 86 pass:

| Party | Value | 1–1,301 | 1,302–2,000 | Added late? |
|---|---|---|---|---|
| Democratic | inflexible or unwilling to compromise | 5.5 % | 11.4 % | no |
| Republican | party as an organisation or image (target) | 72.6 % | 80.5 % | no |
| Democratic | partisan media influence | 0 % | 1.7 % | yes |
| Republican | disregards science or experts | 0 % | 1.4 % | yes |
| Republican | gender equality and women's rights | 0 % | 1.4 % | yes |

- The answer order is random, so real drift is not expected. Three of the five are values first added after answer 1,301, and their "early" share is 0 by construction. This is vocabulary growth, not a change in what people said.
- **The vocabulary has not saturated.** `conduct_fault` gained 5 values in the last 699 answers, and `issue_area` gained 3. Each new value is small, below 2 % of either party.
- [reader note] The two remaining shifts are moderate and could reflect the encoder applying an existing value more readily as the run goes on. The `target` shift also matches its weak reliability.

### Cost

About 710 tokens per answer for encoding (630 at the gate 1 pilot; step E's agent encoder used about 3.7 k). All of run 4's CLI calls (the gate 1 pilot, gate 2 and encoding answers 201–2,000) cost 1.21 M tokens.

## Republican vs Democratic answers

Contrasts are exploratory: Fisher exact tests on features used by at least 5 answers, Benjamini–Hochberg at q = 0.1. **45 of 142 contrasts pass** (at 1,301: 40 of 115). The share is the share of that party's answers using the value or edge.

| Feature | About Republicans | About Democrats | p |
|---|---|---|---|
| subservient to a leader or faction | 19.0 % | 1.6 % | 8e-43 |
| party leaders or candidates *criticized as* subservient to a leader or faction | 9.6 % | 0.0 % | 1e-30 |
| too extreme | 6.5 % | 23.6 % | 1e-27 |
| group served: the wealthy, corporations or donors | 16.8 % | 3.1 % | 2e-26 |
| the wealthy, corporations or donors *criticized as* dishonest, corrupt or incompetent | 10.6 % | 2.7 % | 5e-13 |
| target: party leaders or candidates | 21.0 % | 10.7 % | 2e-10 |
| indifferent or uncaring toward people | 11.6 % | 4.3 % | 1e-09 |
| group: minorities, women or immigrants | 10.2 % | 3.5 % | 2e-09 |
| group: evangelical or religious Christians | 2.5 % | 0.1 % | 3e-07 |
| target: party as an organisation or image | 75.4 % | 83.5 % | 7e-06 |
| crime, drugs and criminal justice | 0.8 % | 3.7 % | 1e-05 |
| guns and gun control *criticized as* opposes its policy positions | 1.8 % | 4.9 % | 2e-04 |

Per-value and per-edge shares with 95 % respondent-bootstrap intervals (2,000 resamples) are in `H9_anes_scale2000.json` and in the site's detail panel. The 12 strongest contrasts at 1,301 all still pass, with the same sign and a similar size. 7 weaker ones that passed at 1,301 no longer do, for example health care and social programs, inflexible or unwilling to compromise (which rose among Democratic answers late in the run), and two edges into internally divided. So the borderline contrasts should not be read individually.

[reader note] How the two parties differ:
- **Republican Party:** dislikes are relational. They name *who the party serves or is beholden to* (a leader or faction, the wealthy and donors) and *how it treats people* (uncaring).
- **Democratic Party:** dislikes are about *position*: too extreme, too far left. They are also somewhat more about specific policy areas such as crime and guns.

## Example quotes

Examples are picked by the fixed rule in `qgraph/report.py`, not curated. All were read by hand before publishing. One is mis-coded and is kept to show the encoder's errors: "they always take the high road. do more lowly tactics" is filed under *unfair or manipulative campaigning*, but it complains that the party is not ruthless enough.

## Not claimed

- No graph-vs-flat result: the H8 baseline comparison is still open.
- The contrasts are exploratory, because the vocabulary grew during the run (conduct went from 9 to 20 values).
- The missed-point rate is descriptive and not a re-test of step E.
