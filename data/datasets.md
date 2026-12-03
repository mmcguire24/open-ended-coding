# Candidate datasets

Needed for H2-H5: open-ended text, at least two independent human codes (or codes plus adjudication), ideally respondent covariates and survey weights, enough cases per category.

Searched 2026-12-03 (web search only; none of the data pages could be opened from the cloud session, whose network blocks these hosts). Details below come from search-result summaries of the catalogue records and must be checked on the record itself before use.

## Ranked candidates

| Rank | Dataset | What it has | Access | Fits | Status |
|---|---|---|---|---|---|
| 1 (in use) | **Mellon et al. (2024) replication package**, Harvard Dataverse, doi:10.7910/DVN/8H0WTT (Breckwoldt, Mellon, Bailey, Scott, Miori, Schmedeman; 2023-12-21) | Replication data for the BES "most important issue" LLM study. The paper compares six LLMs, supervised models and a **second human coder** on 50 categories. Confirmed: response text, original human code, second-coder codes (3,000 answers), model predictions. | Harvard Dataverse, open download, CC0 | H1, H2, H3; no covariates beyond wave | Fetched 2026-12-03, CC0. 81,549 answers W21-23 with original code + 5 LLMs + 6 supervised models; 3 x 1,000 answers with a second human coder |
| 1b (next for H8) | **NHS patient-experience feedback, pxtextmining** (The Strategy Unit / NHS England; github.com/The-Strategy-Unit/pxtextmining, `datasets/v6framework_230831.csv`, commit ba6c0a2, 2025-01-27) | 7,908 Friends and Family Test comments from 2 trusts (4,466 respondents), with the real question text per comment ("How could we improve?", "What could we do better?", "What was good?", "FFT Why?", NHS 111). Median 6 words, mean 12, 90th percentile 28 (BES: median 1). 5,414 distinct texts. Multi-label human codes on the v6 qualitative framework (one-hot; 1-9 labels per comment, 22 % have more than one); the package's `params.py` groups 32 minor categories into 10 major ones, so there is a two-level reference. Plus a labeller sentiment score. Phase 1 file (10,334 comments, 9 labels x 44 subcategories) has anonymised questions, so it cannot be seeded from the question. | Public on GitHub; repo MIT. The dataset README marks Care Opinion data (phase 1 `co*.csv` only) as CC BY-NC-SA 4.0 | H8 on longer answers; H1 multi-label. Single coder only, so no H2 | Checked 2026-12-03: file, columns, lengths and grouping confirmed; licence of the trust files to be confirmed against the README before publishing anything beyond aggregates |
| 2 | **Patient Joe (open-ended question)**, Schonlau 2022, GESIS doi:10.7802/2474 | "What should Joe do?" answers; **two coders' codes** into 4 ordered classes (destructive, passive, somewhat proactive, proactive); codebook supplied. Not linked to other variables. | GESIS, free with registration, CC BY 4.0 | H2, H3 (error prediction with double coding: the He & Schonlau setting). No covariates, so no H5 | Needs manual download (login) |
| 3 | **Patient Joe, LISS archive** (study unit 971) | Same item from the LISS panel: coder 1, coder 2 and final code; 1,823 responses. LISS variables can be merged in (covariates). | LISS archive, free for researchers after registration and a signed statement | H2, H3, H5 | Needs manual download (login) |
| 4 | **BES Internet Panel** "most important issue", all waves | Text in the "Strings" files; codes `mii_cat` (50 categories) and `small_mii_cat` (12). Large N, weights, covariates. **Caution:** the 2024 provisional codebook says wave 26 was coded with GPT-4o, so recent waves are not human-coded. Earlier waves partly coded by a trained SVM. | britishelectionstudy.com, free with registration | H1, H5, H6 (waves). Only one code per response, so not for H2 | Check which waves are human-coded |
| 5 | **ANES 2008 Open-Ended Coding Project** and later Time Series open-ends | First ANES release of verbatim open-ends with codes (MIP, office recognition, likes/dislikes). From 2020 the text is in a separate redacted file. 2024 coded MIP not yet released. | electionstudies.org, free with registration | H1, H5 (weights, covariates). Double-coding data unconfirmed | Check documentation |
| 6 | **GESIS Panel survey motivation** (Haensch et al. 2022; von der Heyde et al. 2025) | About 25,000 German answers; 5,000 hand-coded into 22 categories; 20 % double-coded (kappa 0.91), expert adjudication. | Public release not confirmed | Non-English check of H1-H3 | Ask authors / check GESIS catalogue |

Rejected for now: Glazier et al. (2021) self-coding data (no replication deposit found); Harvard Dataverse "journal quality" coded open-ends (10.7910/DVN/2FNDXL; not a survey-methods setting, coder count unknown).

## Plan

1. Rank 1 first: if the package holds human code 1, human code 2 and LLM codes for the same responses, every estimator in `sim/prevalence.py` can be run on it straight away, treating one human coder as gold and the other as a second opinion.
2. Rank 2 or 3 for the double-coded error-prediction tests (H2, H3) against He & Schonlau.
3. Rank 4 or 5 when weights and subgroups are needed (H1 weighted, H5).

## Getting the files

The cloud session cannot reach dataverse.harvard.edu, GESIS, LISS, BES or ANES. Either allow `dataverse.harvard.edu` and `dvn-cloud.s3.amazonaws.com` for Rank 1 in the environment's network settings, or download the files yourself and upload them. Registration-only archives (Ranks 2-5) need a manual download in any case. Put files in `data/raw/` (gitignored); commit only fetch scripts and aggregate results.
