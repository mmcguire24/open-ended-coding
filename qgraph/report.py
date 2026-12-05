"""Summarise an H9 run: schema, per-facet vocabularies, weighted graph, governance events, examples.

    INDUCE_DATASET=nhs python -m qgraph.report --run 1 --out docs/results/H9_nhs_pilot300

Writes <out>.json. Examples follow the rule and filters of analysis/h8_examples.py (both datasets public):
distinct texts whose FIRST statement uses the value, ranked by frequency, then shorter, at most 40 words,
with the same name / sensitive-content / safeguarding filters.
"""
import argparse, json, os, sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from analysis.h8_examples import MAX_WORDS, SENSITIVE, possible_name, unpublishable_ids  # noqa: E402
import re  # noqa: E402
from analysis.h8_examples import ALLOWED_CAPS  # noqa: E402

# ANES: answers carry a "[Democratic Party] " prefix and routinely name national parties, politicians and
# institutions. Those public names may appear in an example; any other capitalised word mid-sentence still
# excludes the answer (it could be a private person or place).
# Caveat: the ANES text in the Hobbs & Green release is lower-cased, so this check catches little. The ANES
# examples published so far (test runs 2 and 3) were read by hand before publishing (2026-12-04).
# Since 2026-12-04 (user decision) ANES examples are not filtered for names at all; NHS examples still are.
ANES_PREFIX = re.compile(r"^\[(Democratic|Republican) Party\]\s*")
ANES_PUBLIC = {
    "Democrat", "Democrats", "Democratic", "Dem", "Dems", "Republican", "Republicans", "GOP", "Party", "Parties",
    "Trump", "Donald", "Biden", "Joe", "Harris", "Kamala", "Obama", "Barack", "Clinton", "Hillary", "Bill", "Pelosi",
    "Nancy", "McConnell", "Mitch", "Schumer", "Sanders", "Bernie", "AOC", "Ocasio-Cortez", "Cheney", "Romney", "Bush",
    "Reagan", "Congress", "Senate", "House", "Supreme", "Court", "Constitution", "Amendment", "President",
    "America", "American", "Americans", "United", "States", "US", "USA", "Washington", "Wall", "Street",
    "Medicare", "Medicaid", "Obamacare", "Social", "Security", "Covid", "COVID", "Coronavirus", "God", "Christian",
    "Christians", "Black", "White", "Hispanic", "Hispanics", "Latino", "Latinos", "Mexican", "Mexico", "China",
    "Chinese", "Russia", "Russian", "Ukraine", "Israel", "Iran", "Muslim", "Muslims", "Jewish", "MAGA", "BLM",
    "Antifa", "Green", "New", "Deal", "Socialism", "Socialist", "Socialists", "Communist", "Communism", "Liberal",
    "Liberals", "Conservative", "Conservatives", "Fox", "CNN", "Tea", "QAnon", "Capitol", "January"}


def _possible_name(raw, anes_names=False):
    if os.environ.get("INDUCE_DATASET") == "cfpb_sl":   # the CFPB redacts personal names before publishing (XXXX)
        return False
    if os.environ.get("INDUCE_DATASET") not in ("anes", "anes_mip", "narr"):
        return possible_name(raw)
    if anes_names and os.environ.get("INDUCE_DATASET") != "narr":   # narr: public figures pass, other names drop          # user decision 2026-12-04: ANES examples keep names (public figures; ANES redacts PII)
        return False
    for sent in re.split(r"(?<=[.!?])\s+|\n", ANES_PREFIX.sub("", raw)):
        for w in re.findall(r"[A-Za-z][A-Za-z'&-]*", sent)[1:]:
            w = re.sub(r"'s$", "", w)
            if w[0].isupper() and w not in ALLOWED_CAPS and w not in ANES_PUBLIC and not w.isupper():
                return True
    return False
from induce.data import norm_text  # noqa: E402
from .build import UNCODABLE, Run, _dev, graph  # noqa: E402

PER_VALUE = 3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run = Run(a.run).load()
    st = run.state
    dev = _dev()
    text = dict(zip(dev.aid, dev.text))
    bad = unpublishable_ids()
    g = graph(run)

    # examples: first statement of the answer uses the value
    from .edge_examples import banned as _banned
    banned = _banned()
    cand = {}
    for aid, enc in st["enc"].items():
        if enc == UNCODABLE or aid in bad:
            continue
        raw = str(text[aid]).strip()
        if len(raw.split()) > (80 if os.environ.get("INDUCE_DATASET") == "cfpb_sl" else MAX_WORDS) or _possible_name(raw, anes_names=True) or SENSITIVE.search(raw):
            continue
        if any(raw.startswith(b) for b in banned):      # quotes that failed a hand read (qgraph/edge_examples_banned.txt)
            continue
        for f, t in enc[0].items():
            t = run.cbs[f].resolve(t)
            if t:
                cand.setdefault((f, t), Counter())[raw] += 1
    examples = {f"{f}:{t}": [x for x, _ in sorted(c.items(), key=lambda kv: (-kv[1], len(kv[0]), kv[0]))[:PER_VALUE]]
                for (f, t), c in cand.items()}

    unc = Counter(norm_text(text[a]) for a, e in st["enc"].items() if e == UNCODABLE)
    vocab = {}
    for f, cb in run.cbs.items():
        vocab[f] = [dict(id=f"{f}:{t['id']}", label=t["label"], definition=t["definition"], include=t["include"],
                         exclude=t["exclude"], status=t["status"], introduced_by=t["introduced_by"], nearest=t["nearest"],
                         distinct_test=t["distinct_test"]) for t in cb.live()]
    log = [dict(facet=f, **e) for f, cb in run.cbs.items() for e in cb.log]
    n_stmt = Counter(len(e) for e in st["enc"].values() if e != UNCODABLE)
    out = dict(dataset=os.environ.get("INDUCE_DATASET", "bes"), run=a.run, answers=len(st["enc"]),
               schema=run.schema, vocab=vocab, graph=g, examples=examples,
               uncodable_top=[dict(text=k, n=v) for k, v in unc.most_common(15) if len(k.split()) <= 6],
               statements_per_answer=dict(sorted(n_stmt.items())), governance_log=log,
               steps=len(st["usage"]))
    json.dump(out, open(a.out + ".json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps(dict(answers=out["answers"], uncodable=g["uncodable"], statements=g["statements"],
                          per_answer=out["statements_per_answer"], log=Counter(e["action"] for e in log)), indent=1))


if __name__ == "__main__":
    main()
