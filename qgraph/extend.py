"""H9x: one extension review (plan_question_graph section 14). Provisional facets and relations from missed points.

    python -m qgraph.extend propose-request SRC AUDIT_REPLY... --out DIR   # one proposal request
    python -m qgraph.extend propose-apply SRC REPLY                         # -> docs/results/H9_schema_<ds>_ext.json
    python -m qgraph.extend backfill-init SRC DST                           # DST: extended schema, SRC vocabulary, same order
    python -m qgraph.extend gates DST --reliability TAG                      # use / NMI / alpha gates -> DST/review/gates.json
    python -m qgraph.extend strip DST OUT                                    # OUT = DST without failed additions
"""
import argparse, json, os, re
from induce.data import DATASET, ROOT, norm_text
from .build import Q, UNCODABLE, Run, _dev, _new_cb, _vocab_text, parse_reply, validate_schema
from .review import _review_dir, metrics

MAX_ADD, USE_MIN, NMI_MAX, ALPHA_MIN = 3, 0.03, 0.8, 0.667

PROPOSE = """You are maintaining a coding scheme for answers to an open-ended survey question. The scheme turns each
answer into statements; each statement fills some facets with values, and relations join facets within a statement.

Survey question: {q}

What the question is trying to determine: {intent}

Current scheme (facets, relations, statement rule):
{schema}

Values currently in each facet:
{vocab}

An audit of {n} answers found that {k} of them made points the scheme cannot express. The recurring kinds of
missing point, with example answers:
{recurring}

All missed points, one answer per line:
{missed}

Task: propose AT MOST {max_add} additions to the scheme that would let it express what is missing. Each addition
is one of:
  - a new facet (with up to 6 starter values), optionally with relations joining it to other facets;
  - a new relation between two existing facets.
Rules:
  - A new facet must capture a kind of point that no existing facet captures, and must be distinguishable from every
    existing facet by a one-line test. Every new facet is optional: it is left empty when the answer does not say.
  - Propose only additions that recur across answers; do not propose one for a single answer.
  - Prefer fewer, broader additions. Propose nothing if nothing recurring is missing.
  - The whole scheme may have at most 6 facets and 6 relations.

Reply with ONE JSON object and nothing else:
{{"additions": [
  {{"why": "which recurring missing points this addresses",
    "facet": null or {{"id": "snake_case_id", "name": "...", "captures": "...", "distinct_test": "...",
                      "cardinality": "optional",
                      "starter_values": [{{"label": "...", "definition": "...", "include": "...", "exclude": "...",
                                          "nearest": ["label of an earlier starter value of this facet"], "distinct_test": "..."}}]}},
    "relations": [{{"id": "snake_case_id", "from": "facet id", "to": "facet id", "name": "verb phrase",
                    "meaning": "one sentence with an example"}}]}}
], "statement_rule_note": "one sentence to add to the statement rule, or empty"}}
"""


def _ext_path():
    return os.path.join(ROOT, "docs", "results", f"H9_schema_{DATASET}_ext.json")


def propose_request(src, audit_replies, out):
    run = Run(src).load()
    meta = json.load(open(os.path.join(_review_dir(run), "missing_meta_ext.json")))
    text = dict(zip(*[_dev()[c] for c in ("aid", "text")]))
    rec, missed, n, k = [], [], 0, 0
    for part, r in zip(meta["chunks"], audit_replies):
        d = parse_reply(open(r).read())
        got = d.get("answers") or {}
        for i, a in enumerate(part):
            n += 1
            if got.get(f"M{i + 1}"):
                k += 1
                missed.append("; ".join(got[f"M{i + 1}"]))
        for item in d.get("recurring") or []:
            ids = re.findall(r"M(\d+)", item)[:3]
            ex = [json.dumps(text[part[int(x) - 1]], ensure_ascii=False) for x in ids if int(x) <= len(part)]
            rec.append(f"- {re.sub(r'[(]M[^)]*[)]', '', item).strip()}\n" + "\n".join(f"    e.g. {e}" for e in ex))
    sch = {x: run.schema[x] for x in ("facets", "relations", "statement_rule")}
    sch["facets"] = [{y: f[y] for y in ("id", "name", "captures", "distinct_test", "cardinality")} for f in sch["facets"]]
    p = os.path.join(out, "propose_001.txt")
    open(p, "w").write(PROPOSE.format(q=Q, intent=run.schema["intent"], schema=json.dumps(sch, indent=1, ensure_ascii=False),
                                      vocab=_vocab_text(run), n=n, k=k, recurring="\n".join(rec), missed="\n".join(missed),
                                      max_add=MAX_ADD))
    return p


def propose_apply(src, reply):
    run = Run(src).load()
    d = parse_reply(open(reply).read())
    adds = (d.get("additions") or [])[:MAX_ADD]
    base = json.loads(json.dumps(run.schema))
    kept, dropped = [], []
    for i in range(len(adds), -1, -1):              # drop additions in reverse order until the schema validates
        s = json.loads(json.dumps(base))
        for a in adds[:i]:
            if a.get("facet"):
                f = dict(a["facet"], cardinality="optional", provisional=True)
                s["facets"].append(f)
            for r in a.get("relations") or []:
                s.setdefault("relations", []).append(dict(r, provisional=True))
        if adds[:i] and d.get("statement_rule_note"):
            s["statement_rule"] = s["statement_rule"].rstrip() + " " + d["statement_rule_note"].strip()
        if not validate_schema(s):
            kept, dropped = adds[:i], [dict(addition=a, why="schema would not validate") for a in adds[i:]]
            break
    s.update(schema_version="v2_ext", derived_from="question-only schema v2 plus one extension review (plan section 14)",
             additions=kept, dropped=dropped)
    json.dump(s, open(_ext_path(), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(dict(kept=[(a.get("facet") or {}).get("id") for a in kept],
                          relations=[r["id"] for a in kept for r in a.get("relations") or []], dropped=len(dropped)), indent=1))


def backfill_init(src, dst):
    """DST: the extended schema, SRC's vocabulary for old facets, starter values for new ones, SRC's order and batch."""
    from induce.codebook import Refused
    old = Run(src).load()
    s = json.load(open(_ext_path()))
    run = Run(dst)
    os.makedirs(run.req_dir, exist_ok=True)
    os.makedirs(run.rsp_dir, exist_ok=True)
    run.schema, run.cbs, events = s, {}, []
    for f in s["facets"]:
        if f["id"] in old.cbs:
            run.cbs[f["id"]] = old.cbs[f["id"]]
            continue
        cb, refs = _new_cb(f), {}
        run.cbs[f["id"]] = cb
        for sv in f.get("starter_values") or []:
            near = [refs[x] for x in sv.get("nearest", []) if x in refs]
            p = dict(sv, nearest=near, distinct_test=sv.get("distinct_test") or ("first value" if not refs else ""))
            try:
                refs[sv["label"]] = cb.add(p, introduced_by="extension")
            except Refused as e:
                events.append(dict(facet=f["id"], label=sv.get("label"), refused=str(e)))
    st = old.state
    run.state = dict(run=dst, order_seed=st["order_seed"], schema_version="v2_ext", split=st["split"], schema=s,
                     order=st["order"], pos=0, step=0, batch=st["batch"], pending=None, text_enc={}, enc={}, retry=[],
                     usage=[], schema_events=events, backfill_of=src)
    run.save()
    print(f"run {dst}: {len(st['order'])} answers to re-encode with the extended schema; starter refusals {len(events)}")


def gates(dst, tag):
    run = Run(dst).load()
    rel = json.load(open(os.path.join(_review_dir(run), f"reliability{tag}.json")))["alpha"]
    m = metrics(run)
    new = [f["id"] for f in run.schema["facets"] if f.get("provisional")]
    enc = {a: e for a, e in run.state["enc"].items()}
    n = len(enc)
    filled = lambda f: sum(e != UNCODABLE and any(f in s for s in e) for e in enc.values()) / n
    out = {}
    for f in new:
        nmi = {k: v["nmi"] for k, v in m["redundancy"].items() if f in k.split("~")}
        g = dict(use=round(filled(f), 3), max_nmi=max(nmi.values()) if nmi else 0.0, alpha=rel.get(f))
        g["pass"] = bool(g["use"] >= USE_MIN and g["max_nmi"] <= NMI_MAX and (g["alpha"] or 0) >= ALPHA_MIN)
        out[f] = g
    rels = {}
    for r in run.schema.get("relations") or []:
        if not r.get("provisional"):
            continue
        share = sum(e != UNCODABLE and any(r["from"] in s and r["to"] in s for s in e) for e in enc.values()) / n
        ends = all(out.get(x, {"pass": True})["pass"] for x in (r["from"], r["to"]))
        rels[r["id"]] = dict(edge_share=round(share, 3), ends_pass=ends, **{"pass": bool(ends and share >= USE_MIN)})
    res = dict(answers=n, thresholds=dict(use=USE_MIN, nmi=NMI_MAX, alpha=ALPHA_MIN), facets=out, relations=rels)
    json.dump(res, open(os.path.join(_review_dir(run), "gates.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


def strip(dst, out):
    """Run OUT = run DST with failed provisional facets and relations removed from schema, vocabulary and statements."""
    run = Run(dst).load()
    g = json.load(open(os.path.join(_review_dir(run), "gates.json")))
    drop_f = {f for f, v in g["facets"].items() if not v["pass"]}
    drop_r = {r for r, v in g["relations"].items() if not v["pass"]}
    st = json.loads(json.dumps(run.state))
    s = st["schema"]
    s["facets"] = [f for f in s["facets"] if f["id"] not in drop_f]
    s["relations"] = [r for r in s.get("relations") or [] if r["id"] not in drop_r]
    s["gates"] = dict(dropped_facets=sorted(drop_f), dropped_relations=sorted(drop_r))
    for a, e in st["enc"].items():
        if e != UNCODABLE:
            e = [{f: t for f, t in x.items() if f not in drop_f} for x in e]
            st["enc"][a] = [x for x in e if x] or UNCODABLE
    st["codebooks"] = {f: v for f, v in st["codebooks"].items() if f not in drop_f}
    st.update(run=out, stripped_from=dst)
    d = os.path.join(os.path.dirname(run.dir), f"run_{out}")
    os.makedirs(d, exist_ok=True)
    json.dump(st, open(os.path.join(d, "state.json"), "w"), indent=1, ensure_ascii=False)
    print(f"run {out}: dropped facets {sorted(drop_f)}, relations {sorted(drop_r)}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["propose-request", "propose-apply", "backfill-init", "gates", "strip"])
    ap.add_argument("run", type=int)
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--out")
    ap.add_argument("--reliability", default="_ext")
    a = ap.parse_args(argv)
    if a.cmd == "propose-request":
        print(propose_request(a.run, a.rest, a.out))
    elif a.cmd == "propose-apply":
        propose_apply(a.run, a.rest[0])
    elif a.cmd == "backfill-init":
        backfill_init(a.run, int(a.rest[0]))
    elif a.cmd == "gates":
        gates(a.run, a.reliability)
    else:
        strip(a.run, int(a.rest[0]))


if __name__ == "__main__":
    main()
