# Instructions for agents working in this repo

Read `README.md`, then `docs/assessment.md` and `docs/hypotheses.md` before any work.

- All research must be provable mathematically, computationally or theoretically. Use existing public or permissioned data only. No new surveys, no new human coding studies.
- Never commit survey response text, respondent covariates or codes from restricted or permissioned data. Commit only code, aggregate results, and pointers to where the data can be obtained. Public data may be fetched by script into `data/raw/` (gitignored).
- Every hypothesis must name its strongest non-graph baseline (`docs/hypotheses.md`). A graph component counts as a result only if it beats that baseline on a pre-stated outcome.
- Keep discovery, prompt-development and test splits separate. Write the split and the primary outcome down before running.
- Check every formula numerically before reporting it. Report category-level results and uncertainty intervals, not accuracy alone.
- Literature: add papers to `lit/papers.json` only after checking them (DOI resolves, title and authors match). Reading records go in `lit/records/<id>.md` from `lit/TEMPLATE.md`; paraphrase only, mark your own judgments `[reader note]`.
- Mark novelty `partly_done` when the maths is textbook and only the application is new.
