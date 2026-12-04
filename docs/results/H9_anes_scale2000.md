# H9 ANES "dislike about the party": the revised schema at 1,301 answers

Run 2026-12-04 under `docs/plan_question_graph.md` section 10.5. Run 4 is run 3 (the revised schema, 200 held-out `test` answers) continued along the same answer order with the cheaper CLI encoder.
- **Where it stopped:** first at 301 answers. It then resumed at the user's request for 1,000 more and stopped at **1,301** (plan 10.5, "stop and resume"). Answers 1,302–2,000 are not encoded.
- **Status:** descriptive. Nothing here changes the step E outcome.

**Files:**
- `H9_anes_test1301.json`: graph, vocabularies and examples; on the site under "ANES party dislikes";
- `H9_anes_scale1301.json`: per-party shares with intervals, contrasts and reliability.

(This file keeps its earlier name, `H9_anes_scale2000.md`, so links to it still work.)

## Run

| | |
|---|---|
| Answers | 1,301 (646 about the Republican Party, 655 about the Democratic Party), from 1,224 respondents |
| Statements | 2,465 (1.9 per answer) |
| Uncodable answers | 8 |
| Dropped codes (parser) | 0 |
| Values at the end | stance 6, conduct 15, target 4, issue 11, group 7 |
| Encoding cost, answers 302–1,301 | 645 k tokens over 20 calls (about 650 per answer) |

## Gate 3: reliability at scale

The same CLI encoder re-encoded 100 answers drawn at random from answers 201 onward (seed 20261204), with the vocabulary frozen. α is Krippendorff's α with MASI distance. Run 3's column is from step E (agent encoder, 100 answers).

| Facet | Run 4, gate 3 α | Exact agreement | Run 3 α (95 % CI) |
|---|---|---|---|
| stance_fault | 0.81 | 85 % | 0.73 (0.62–0.82) |
| conduct_fault | 0.75 | 76 % | 0.72 (0.62–0.81) |
| target | **0.63** | 81 % | 0.68 (0.51–0.80) |
| issue_area | 0.89 | 92 % | 0.93 (0.87–0.98) |
| group_served_or_harmed | 0.82 | 87 % | 0.78 (0.67–0.89) |

`target` (the party itself, its leaders, its supporters, or the party as an organisation) is flagged below 0.667, as it was at gate 2. [reader note] Its exact agreement is 81 %, and its values are few and dominated by one ("party as an organisation", in 73–83 % of answers). With a dominant value, α penalises the remaining disagreements heavily. Shares involving `target` should be read with that in mind.

## Republican vs Democratic answers

Contrasts are exploratory: Fisher exact tests on features used by at least 5 answers, Benjamini–Hochberg at q = 0.1. **40 of 115 contrasts pass.** The share is the share of that party's answers using the value or edge.

| Feature | About Republicans | About Democrats | p |
|---|---|---|---|
| subservient to a leader or faction | 18.7 % | 1.5 % | 4e-28 |
| party leaders or candidates *criticized as* subservient to a leader or faction | 9.4 % | 0.0 % | 6e-20 |
| group served: the wealthy, corporations or donors | 16.2 % | 2.8 % | 6e-18 |
| too extreme | 7.0 % | 22.4 % | 1e-15 |
| the wealthy, corporations or donors *criticized as* dishonest, corrupt or incompetent | 10.1 % | 2.6 % | 2e-08 |
| target: party leaders or candidates | 20.0 % | 10.5 % | 2e-06 |
| target: party as an organisation or image | 72.6 % | 82.8 % | 1e-05 |
| group: minorities, women or immigrants | 9.3 % | 3.5 % | 2e-05 |
| indifferent or uncaring toward people | 11.0 % | 4.7 % | 3e-05 |
| group: evangelical or religious Christians | 1.9 % | 0.0 % | 2e-04 |
| guns and gun control *criticized as* opposes its policy positions | 1.7 % | 5.2 % | 7e-04 |
| group: party supporters or voters | 6.2 % | 2.4 % | 9e-04 |

Per-value and per-edge shares with 95 % respondent-bootstrap intervals (2,000 resamples) are in `H9_anes_scale1301.json` and in the site's detail panel.

[reader note] How the two parties differ:
- **Republican Party:** dislikes are relational. They name *who the party serves or is beholden to* (a leader or faction, the wealthy and donors) and *how it treats people* (uncaring).
- **Democratic Party:** dislikes are about *position*: too extreme, too far left. They are also somewhat more about specific policy areas such as guns.

This is the pattern the relations in the schema were meant to make visible. A flat list of complaint topics would show "corruption" for both parties without saying who is said to benefit.

## Not claimed

- No graph-vs-flat result: the H8 baseline comparison is still open.
- The contrasts are exploratory, because the vocabulary grew during the run (conduct went from 9 to 15 values).
