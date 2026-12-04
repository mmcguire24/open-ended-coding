"""Prompts for H9 (docs/plan_question_graph.md). The schema prompt sees the question only."""

SCHEMA_V1 = """You are designing how a survey researcher will analyse the answers to ONE open-ended survey question.
You will NOT see any answers. Work only from the question and general knowledge of its domain.

QUESTION:
{q}

Task: decide what this question is trying to determine, and break that into FACETS: separate dimensions
along which a single point made by a respondent can be described. Then name the RELATIONS between facets
that a researcher would want to count (for example "a problem would be fixed by a change").

Rules:
- 2 to 6 facets. Each facet must answer a different sub-question of what the question is trying to find out.
- Each facet gets a one-line distinctness test that separates it from EVERY other facet
  (for example: "if you can change X without changing Y, they are different facets").
- Keep evaluation (good/bad, wants more/less) in its own facet if the question invites it; do not mix it
  into a topic facet.
- cardinality: "one" (every statement has exactly one value) or "optional" (zero or one value).
- Up to 6 starter values per facet, from general domain knowledge only. Each starter value needs a label,
  a definition, an include rule, an exclude rule, and (for every starter after the first in that facet)
  "nearest": 1-3 labels of earlier starters in the same facet plus "distinct_test": one line separating it
  from them. Starter values are optional; leave a facet empty rather than guess.
- 0 to 6 relations. Each joins two different facets: {{"id","from","to","name","meaning"}}, where "name" is a
  short verb phrase read as "<from value> <name> <to value>".
- statement_rule: one or two sentences saying what counts as one statement, so that an answer making two
  separate points becomes two statements.

Reply with ONE JSON object and nothing else:
{{"intent": "one sentence: what the question is trying to determine",
 "facets": [{{"id": "short_snake_case", "name": "...", "captures": "...", "distinct_test": "...",
             "cardinality": "one|optional",
             "starter_values": [{{"label": "...", "definition": "...", "include": "...", "exclude": "...",
                                 "nearest": ["label of an earlier starter"], "distinct_test": "..."}}]}}],
 "relations": [{{"id": "...", "from": "facet_id", "to": "facet_id", "name": "...", "meaning": "..."}}],
 "statement_rule": "..."}}
"""

# v2 (deviation 1 in docs/plan_question_graph.md): nothing-to-report answers and the content of a requested change.
SCHEMA = """You are designing how a survey researcher will analyse the answers to ONE open-ended survey question.
You will NOT see any answers. Work only from the question and general knowledge of its domain.

QUESTION:
{q}

Task: decide what this question is trying to determine, and break that into FACETS: separate dimensions
along which a single point made by a respondent can be described. Then name the RELATIONS between facets
that a researcher would want to count (for example "a problem would be fixed by a change").

Rules:
- 2 to 6 facets. Each facet must answer a different sub-question of what the question is trying to find out.
- Each facet gets a one-line distinctness test that separates it from EVERY other facet
  (for example: "if you can change X without changing Y, they are different facets").
- Keep evaluation (good/bad, wants more/less) in its own facet if the question invites it; do not mix it
  into a topic facet.
- cardinality: "one" (every statement has exactly one value) or "optional" (zero or one value). Use "one" only
  for a facet that EVERY statement speaks to, including approving or empty answers; otherwise "optional".
- REQUIRED: many respondents say there is nothing to report (for an improvement question: "nothing", "can't
  think of anything"; for an issue question: "don't know", "none"). These are real answers, not blanks. Give
  them a place: a starter value of a facet whose meaning covers them (for example "nothing to change").
- REQUIRED: if the question asks the respondent for an action, change or remedy, make WHAT should be done a
  facet of its own (its values are kinds of action, e.g. "more staff", "shorter waits"), separate from the
  part of the service or topic it concerns, and relate the two.
- Up to 6 starter values per facet, from general domain knowledge only. Each starter value needs a label,
  a definition, an include rule, an exclude rule, and (for every starter after the first in that facet)
  "nearest": 1-3 labels of earlier starters in the same facet plus "distinct_test": one line separating it
  from them. Starter values are optional; leave a facet empty rather than guess.
- 0 to 6 relations. Each joins two different facets: {{"id","from","to","name","meaning"}}, where "name" is a
  short verb phrase read as "<from value> <name> <to value>".
- statement_rule: one or two sentences saying what counts as one statement, so that an answer making two
  separate points becomes two statements.

Reply with ONE JSON object and nothing else:
{{"intent": "one sentence: what the question is trying to determine",
 "facets": [{{"id": "short_snake_case", "name": "...", "captures": "...", "distinct_test": "...",
             "cardinality": "one|optional",
             "starter_values": [{{"label": "...", "definition": "...", "include": "...", "exclude": "...",
                                 "nearest": ["label of an earlier starter"], "distinct_test": "..."}}]}}],
 "relations": [{{"id": "...", "from": "facet_id", "to": "facet_id", "name": "...", "meaning": "..."}}],
 "statement_rule": "..."}}
"""

ENCODE_V1 = """You are encoding open-ended survey answers into a fixed schema. Work only from the answers below.

QUESTION:
{q}

WHAT THE QUESTION IS TRYING TO DETERMINE: {intent}

STATEMENT RULE: {statement_rule}

FACETS (each statement gives at most one value per facet; facets marked "one" must be filled):
{facets}

RELATIONS (they hold automatically between two values in the SAME statement; you do not tag them):
{relations}

CURRENT VALUES PER FACET (use these ids whenever one fits):
{vocab}

ANSWERS:
{answers}

Instructions:
1. Split each answer into statements by the statement rule. Most short answers are one statement.
2. For each statement, give a value id for each facet it speaks to. Use an existing id if its definition and
   include rule fit and its exclude rule does not rule it out.
3. Only if no existing value fits, propose a new value with a reference "NEW1", "NEW2", ... and use that
   reference in the statements. A new value needs: facet, label, definition, include, exclude,
   "nearest": 1-3 EXISTING ids from the same facet (none if the facet has no values yet), and "distinct_test":
   one line separating it from those nearest values. Propose values at the level a researcher would report,
   not one per answer.
4. If an answer gives nothing codable (blank, "n/a", unreadable), mark it "UNCODABLE".
5. Every answer id must appear in "answers".

Reply with ONE JSON object and nothing else:
{{"new_values": [{{"ref": "NEW1", "facet": "...", "label": "...", "definition": "...", "include": "...",
                  "exclude": "...", "nearest": ["id"], "distinct_test": "..."}}],
 "answers": {{"A1": [{{"facet_id": "value id or NEWn", "other_facet_id": "..."}}], "A2": "UNCODABLE"}}}}
"""

ENCODE = """You are encoding open-ended survey answers into a fixed schema. Work only from the answers below.

QUESTION:
{q}

WHAT THE QUESTION IS TRYING TO DETERMINE: {intent}

STATEMENT RULE: {statement_rule}

FACETS (each statement gives at most one value per facet; facets marked "one" must be filled):
{facets}

RELATIONS (they hold automatically between two values in the SAME statement; you do not tag them):
{relations}

CURRENT VALUES PER FACET (use these ids whenever one fits):
{vocab}

ANSWERS:
{answers}

Instructions:
1. Split each answer into statements by the statement rule. Most short answers are one statement.
2. For each statement, give a value id for each facet it speaks to. Use an existing id if its definition and
   include rule fit and its exclude rule does not rule it out.
3. Only if no existing value fits, propose a new value with a reference "NEW1", "NEW2", ... and use that
   reference in the statements. A new value needs: facet, label, definition, include, exclude,
   "nearest": 1-3 EXISTING ids from the same facet (none if the facet has no values yet), and "distinct_test":
   one line separating it from those nearest values. Propose values at the level a researcher would report,
   not one per answer.
4. If an answer says there is nothing to report (e.g. "nothing", "none") and a facet value covers that, code it
   with that value. Mark "UNCODABLE" only answers that are blank, unreadable, or say nothing at all
   (e.g. "Did not answer", "n/a").
5. Every answer id must appear in "answers".

Reply with ONE JSON object and nothing else:
{{"new_values": [{{"ref": "NEW1", "facet": "...", "label": "...", "definition": "...", "include": "...",
                  "exclude": "...", "nearest": ["id"], "distinct_test": "..."}}],
 "answers": {{"A1": [{{"facet_id": "value id or NEWn", "other_facet_id": "..."}}], "A2": "UNCODABLE"}}}}
"""
