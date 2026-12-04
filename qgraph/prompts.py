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

# ---- facet review and one revision (docs/plan_question_graph.md section 10.3 C-D)
def _frozen(t):
    a, b = t.index("3. Only if no existing value fits"), t.index("4. If an answer says")
    return (t[:a] + "3. The vocabulary is FROZEN: do not propose new values, and leave \"new_values\" as []. If no existing value\n"
            "   of a facet fits a statement, leave that facet out of the statement.\n" + t[b:]).replace(
        "Instructions:\n", "Instructions (this is a second, independent encoding used to measure agreement):\n")


REENCODE = _frozen(ENCODE)

MISSING = """You are checking whether a coding scheme can express what survey respondents said.

QUESTION:
{q}

WHAT THE QUESTION IS TRYING TO DETERMINE: {intent}

FACETS OF THE SCHEME:
{facets}

VALUES CURRENTLY IN EACH FACET:
{vocab}

Below, each answer is followed by how it was encoded (statements separated by ||, each statement giving facet=value).

{items}

Task: for each answer, list the points the respondent made that the encoding does NOT express, either because
no facet captures that kind of point or because no value fits. Do not list points that a different choice of an
existing value would express; only points the scheme cannot express. Use [] if nothing is missing. Be brief
(a few words per point). Then list up to 6 RECURRING kinds of missing point across answers, each with the
answer ids that show it, phrased as a dimension a researcher might want (a short noun phrase naming the kind of
point, not a quotation from an answer).

Reply with ONE JSON object and nothing else:
{{"answers": {{"M1": ["missing point", ...], "M2": []}},
 "recurring": ["kind of missing point (M3, M7, M12)"]}}
"""

# Until 2026-12-04 (ANES dev review and held-out audits, plan section 10) MISSING ended its example list with
# (for example "which group the party is said to serve"), an example written from the ANES answers; see plan
# deviation 4. It was replaced by the content-free wording above before the ANES "most important problem" run.

REVISE = """You are revising, once, the coding scheme for ONE open-ended survey question. The scheme was first
designed from the question alone; it has now been used to encode answers, and a review measured how it works.

QUESTION:
{q}

CURRENT SCHEME (JSON):
{schema}

REVIEW OF THE CURRENT SCHEME:
{report}

SAMPLE OF ANSWERS WITH THEIR ENCODINGS:
{items}

Task: produce a revised scheme in the same format. Change only what the review gives a reason to change: add a
facet for a recurring kind of point the scheme cannot express, drop or merge a facet that is rarely used or
redundant, sharpen a facet coders disagree on, adjust relations. Keep what works. All the rules of the original
design still hold:
- 2 to 6 facets, each answering a different sub-question, each with a one-line distinctness test against every
  other facet; cardinality "one" only for a facet every statement speaks to, otherwise "optional".
- answers that say there is nothing to report must have a place.
- up to 6 starter values per facet, each with label, definition, include, exclude, and (after the first) "nearest"
  (1-3 earlier starter labels in the same facet) and "distinct_test". You may now draw starter values from the
  answers shown.
- 0 to 6 relations, each joining two different facets.
- a statement_rule.
Add "changes": a list of {{"change": "...", "reason": "..."}}, one per change, citing the review.

Reply with ONE JSON object and nothing else:
{{"intent": "...", "facets": [...], "relations": [...], "statement_rule": "...",
 "changes": [{{"change": "...", "reason": "..."}}]}}
"""


# ---- chains: within-facet links between statements (docs/plan_question_graph.md section 15)
def _schema_v3(t):
    a = t.index("- 0 to 6 relations.")
    b = t.index("- statement_rule:")
    rel = ("- 0 to 6 relations. Each joins two facets: {{\"id\",\"from\",\"to\",\"name\",\"meaning\"}}, where \"name\" is a\n"
           "  short verb phrase read as \"<from value> <name> <to value>\". A relation may join a facet to ITSELF (a\n"
           "  within-facet relation, \"from\" = \"to\") when one value of that facet can cause, lead to, or be compared\n"
           "  with another value of the same facet within one answer. Declare one only if the question invites such\n"
           "  links; it then joins two statements of the same answer, not two facets of one statement.\n")
    return t[:a] + rel + t[b:]


SCHEMA_V3 = _schema_v3(SCHEMA)


def _encode_v3(t):
    t = t.replace("RELATIONS (they hold automatically between two values in the SAME statement; you do not tag them):\n{relations}",
                  "RELATIONS between two DIFFERENT facets hold automatically between two values in the SAME statement; you do not\n"
                  "tag them. Relations from a facet to ITSELF are LINKS between two statements of one answer; you tag those:\n{relations}")
    a = t.index("5. Every answer id must appear")
    links = ("5. LINKS: for a relation from a facet to itself, add a link {{\"from\": i, \"to\": j, \"relation\": \"relation id\"}}\n"
             "   between statement i and statement j of the same answer (statements numbered 1, 2, ... in the order you\n"
             "   list them), both of which fill that facet. Link ONLY where the answer itself states the connection in\n"
             "   words (\"because\", \"caused\", \"led to\", \"due to\", \"which made\", \"so\", or a comparison word for a comparison\n"
             "   relation). Never link values that are only listed together. Most answers have no links.\n")
    t = t[:a] + links + t[a:].replace("5. Every answer id must appear", "6. Every answer id must appear", 1)
    return t.replace(''' "answers": {{"A1": [{{"facet_id": "value id or NEWn", "other_facet_id": "..."}}], "A2": "UNCODABLE"}}}}''',
                     ''' "answers": {{"A1": [{{"facet_id": "value id or NEWn", "other_facet_id": "..."}}], "A2": "UNCODABLE"}},
 "links": {{"A1": [{{"from": 1, "to": 2, "relation": "relation id"}}]}}}}''')


ENCODE_V3 = _encode_v3(ENCODE)
REENCODE_V3 = _frozen(ENCODE_V3)
