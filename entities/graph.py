"""E3/E4: linked mentions, level-1 parents and the respondent graph.

Level-1 parent (fixed on dev, before any test outcome):
  human with a current party (P102, no end date) Democratic/Republican -> "Democratic politician"/"Republican politician";
  other human holding any office (P39) or with occupation politician -> "other politician";
  other human -> "person: <first occupation>";
  non-human -> first P31 class label (else first P279 label, else "other").
Excluded everywhere: Q30 (United States), which answers use for "the country" in general.
NIL names: clustered by exact normalised name (E3); NIL clusters with < 5 respondents are dropped.
"""
import json, os
from collections import defaultdict
from .data import OUT, DEM, REP
from .link import key

EXCLUDE = {"Q30"}
NOT_ENTITY = {"Q4167410", "Q15407973"}   # Wikimedia disambiguation page, set index article: treated as NIL
POLITICIAN = "Q82955"


def kb():
    return json.load(open(os.path.join(OUT, "kb.json")))


def parent(q, KB):
    r = KB.get(q)
    if r is None:
        return "other"
    if any(x[0] == "Q5" for x in r["P31"]):
        parties = [x[0] for x in r["P102"]]
        if DEM in parties and REP not in parties:
            return "Democratic politician"
        if REP in parties and DEM not in parties:
            return "Republican politician"
        if r["P39"] or any(x[0] == POLITICIAN for x in r["P106"]) or DEM in parties or REP in parties:
            return "other politician"
        return "person: " + (r["P106"][0][1] if r["P106"] else "other")
    if r["P31"]:
        return r["P31"][0][1]
    if r["P279"]:
        return r["P279"][0][1]
    return "other"


def linked(runs, min_nil_resp=5):
    """{aid: [(entity id, kind)]} over the given runs; entity id is a QID or 'NIL:<name>' (clusters >= 5 resp)."""
    out, nilresp, KB = {}, defaultdict(set), kb()
    for run in runs:
        m = json.load(open(os.path.join(OUT, run, "mentions.json")))
        l = json.load(open(os.path.join(OUT, run, "links.json")))
        for aid, v in m.items():
            ents = []
            for n, k in v:
                q = l.get(key(n), "NIL")
                if q != "NIL" and any(x[0] in NOT_ENTITY for x in KB.get(q, {}).get("P31", [])):
                    q = "NIL"
                e = "NIL:" + key(n) if q == "NIL" else q
                if e in EXCLUDE or any(e == x for x, _ in ents):
                    continue
                ents.append((e, k))
                if q == "NIL":
                    nilresp[e].add("_".join(aid.split("_")[:2]))
            out[aid] = ents
    keep = {e for e, s in nilresp.items() if len(s) >= min_nil_resp}
    return {a: [(e, k) for e, k in v if not e.startswith("NIL:") or e in keep] for a, v in out.items()}


def label(e, KB):
    return e[4:] if e.startswith("NIL:") else KB.get(e, {}).get("label", e)
