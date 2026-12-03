# Candidate datasets

Needed for H2-H5: open-ended text, at least two independent human codes (or adjudicated codes), respondent covariates, survey weights, enough cases per category. None below is confirmed yet. For each, check and record: where to get it, licence and access level, whether text is released, number of coders, codebook availability, weights.

| Candidate | Why | Known from | To verify |
|---|---|---|---|
| British Election Study "most important issue" coded responses | Large, 50-category codebook, used by Mellon et al. (2024) | Mellon et al. 2024 | Text release, number of coders, access terms |
| ANES open-ended coding (most important problem, party/candidate likes-dislikes) | US benchmark survey; coded open-ends released with documentation | ANES documentation | Which years have text, double coding, redaction |
| German survey-motivation responses | Non-English; used for LLM comparison | von der Heyde et al. 2025 | Whether GESIS shares text and codes |
| Self-coding replication data | Respondent self-codes alongside researcher codes (semantic validity, subgroup bias) | Glazier et al. 2021 | Replication archive contents |
| Double-coded open-ends used by He & Schonlau | Built for error detection; double coding | He & Schonlau 2020, 2021, 2022 | Data source (panel), access terms |

Rules: raw data goes in `data/raw/` (gitignored). Commit only fetch scripts, aggregate results and this table. Never commit response text from data that is not openly licensed.
