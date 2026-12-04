"""H9 builder: question -> facet schema -> per-answer statements -> weighted relational graph.

Plan: docs/plan_question_graph.md. LLM steps are done by fresh sub-agents through files, as in H8:

    INDUCE_DATASET=nhs python -m qgraph.build schema-request          # writes the schema request
    INDUCE_DATASET=nhs python -m qgraph.build schema-apply REPLY      # validates, writes docs/results/H9_schema_<ds>.json
    INDUCE_DATASET=nhs python -m qgraph.build init 1 --limit 300
    INDUCE_DATASET=nhs python -m qgraph.build next 1                  # writes the next request, prints its path
    INDUCE_DATASET=nhs python -m qgraph.build apply 1 REPLY
    INDUCE_DATASET=nhs python -m qgraph.build status 1

Only answer id, respondent and text are read (induce.data.load_builder); never reference codes.
"""
import argparse, json, os, re, sys
from collections import Counter

import numpy as np

from induce.codebook import Codebook, Refused, ROOT_ID
from induce.data import CACHE, DATASET, QUESTION, ROOT, load_builder, norm_text, splits
from .prompts import ENCODE, ENCODE_V1, ENCODE_V3, SCHEMA, SCHEMA_V1, SCHEMA_V3

def schema_path(version="v2", rep=None):
    """rep: replicate number for the schema-stability step (plan section 10); None is the schema a run uses."""
    v = "" if version == "v1" else "_" + version
    return os.path.join(ROOT, "docs", "results", f"H9_schema_{DATASET}{v}{'' if rep is None else f'_r{rep}'}.json")
WORK = os.path.join(CACHE, "qgraph")
UNCODABLE = "UNCODABLE"
# BES: add the survey context every respondent saw, as the NHS question already does (plan section 3).
Q = QUESTION if DATASET != "bes" else QUESTION + " (Asked in the British Election Study internet panel; respondents live in Great Britain.)"
PROMOTE_AT = 3      # respondents


def parse_reply(raw):
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())
    i, j = s.find("{"), s.rfind("}")
    if i < 0 or j < 0:
        raise ValueError("no JSON object in reply")
    return json.loads(s[i:j + 1])


# ------------------------------------------------------------------ schema
def validate_schema(s):
    errs = []
    fac = s.get("facets") or []
    ids = [f.get("id") for f in fac]
    if not 2 <= len(fac) <= 6:
        errs.append(f"need 2-6 facets, got {len(fac)}")
    if len(set(ids)) != len(ids) or not all(ids):
        errs.append("facet ids must be unique and non-empty")
    for f in fac:
        for k in ("name", "captures", "distinct_test"):
            if not str(f.get(k, "")).strip():
                errs.append(f"facet {f.get('id')}: missing {k}")
        if f.get("cardinality") not in ("one", "optional"):
            errs.append(f"facet {f.get('id')}: cardinality must be one|optional")
        if len(f.get("starter_values") or []) > 6:
            errs.append(f"facet {f.get('id')}: more than 6 starter values")
    rel = s.get("relations") or []
    if len(rel) > 6:
        errs.append("more than 6 relations")
    for r in rel:
        if r.get("from") not in ids or r.get("to") not in ids:
            errs.append(f"relation {r.get('id')}: must join existing facets")
        if r.get("from") == r.get("to") and s.get("schema_version") not in (None, "v3"):
            errs.append(f"relation {r.get('id')}: a within-facet relation needs schema v3")
        if not str(r.get("name", "")).strip():
            errs.append(f"relation {r.get('id')}: missing name")
    if not str(s.get("statement_rule", "")).strip() or not str(s.get("intent", "")).strip():
        errs.append("missing intent or statement_rule")
    return errs


def schema_request(out_dir, version="v2", rep=None):
    os.makedirs(out_dir, exist_ok=True)
    p = os.path.join(out_dir, f"schema_request{'' if version == 'v1' else '_' + version}{'' if rep is None else f'_r{rep}'}.txt")
    open(p, "w").write((SCHEMA_V1 if version == "v1" else SCHEMA_V3 if version == "v3" else SCHEMA).format(q=Q))
    return p


def schema_apply(path, version="v2", rep=None):
    raw = open(path).read()
    s = parse_reply(raw)
    if version != "v3":
        s["schema_version"] = version
    errs = validate_schema(s)
    s.pop("schema_version", None)
    if errs:
        raise SystemExit("schema refused:\n- " + "\n- ".join(errs))
    s = dict(dataset=DATASET, schema_version=version, question=Q, derived_from="question text only (docs/plan_question_graph.md section 3)", **s)
    if rep is not None:
        s["replicate"] = rep
    json.dump(s, open(schema_path(version, rep), "w"), indent=1, ensure_ascii=False)
    return schema_path(version, rep)


# ------------------------------------------------------------------ run state
class Run:
    def __init__(self, n):
        self.dir = os.path.join(WORK, f"run_{n}")
        self.req_dir, self.rsp_dir = os.path.join(self.dir, "requests"), os.path.join(self.dir, "replies")

    def load(self):
        st = json.load(open(os.path.join(self.dir, "state.json")))
        self.state = st
        _SPLIT[0] = st.get("split", "dev")
        self.schema = st["schema"]
        self.cbs = {}
        for fid, d in st["codebooks"].items():
            cb = Codebook(QUESTION)
            cb.__dict__.update(d)
            self.cbs[fid] = cb
        return self

    def save(self):
        self.state["codebooks"] = {fid: cb.__dict__ for fid, cb in self.cbs.items()}
        json.dump(self.state, open(os.path.join(self.dir, "state.json"), "w"), indent=1, ensure_ascii=False)


_SPLIT = ["dev"]     # the split of the run being worked on; set by init() and Run.load()
_CACHE = {}


def _dev():
    """Answers of the current run's split (dev unless the run was initialised with --split)."""
    sp = _SPLIT[0]
    if sp not in _CACHE:
        df = load_builder()
        s = splits(df)
        _CACHE[sp] = df[s.loc[df.aid].to_numpy() == sp].reset_index(drop=True)
    return _CACHE[sp]


def _new_cb(f):
    cb = Codebook(QUESTION)
    cb.terms[ROOT_ID].update(label=f["name"], definition=f["captures"])
    return cb


def init(n, limit, batch, version="v2", order_seed=None, split="dev"):
    _SPLIT[0] = split
    schema = json.load(open(schema_path(version)))
    run = Run(n)
    os.makedirs(run.req_dir, exist_ok=True)
    os.makedirs(run.rsp_dir, exist_ok=True)
    dev = _dev()
    order = dev.aid.to_numpy()[np.random.default_rng(n if order_seed is None else order_seed).permutation(len(dev))].tolist()[:limit]
    run.schema = schema
    run.cbs = {f["id"]: _new_cb(f) for f in schema["facets"]}
    events = []
    for f in schema["facets"]:          # starter values, audited like any proposal
        cb, refs = run.cbs[f["id"]], {}
        for sv in f.get("starter_values") or []:
            near = [refs[x] for x in sv.get("nearest", []) if x in refs]
            p = dict(sv, nearest=near, distinct_test=sv.get("distinct_test") or ("first value" if not refs else ""))
            try:
                refs[sv["label"]] = cb.add(p, introduced_by="schema")
            except Refused as e:
                events.append(dict(facet=f["id"], label=sv.get("label"), refused=str(e)))
        cb.bump("schema") if hasattr(cb, "bump") else None
    run.state = dict(run=n, order_seed=n if order_seed is None else order_seed, schema_version=version, split=split, schema=schema, order=order, pos=0, step=0, batch=batch, pending=None,
                     text_enc={}, enc={}, retry=[], usage=[], schema_events=events)
    run.save()
    print(f"run {n}: {len(order)} {split} answers, batch {batch} distinct texts; starter refusals: {len(events)}")


def extend(n, src, limit, batch):
    """Run n = run src continued: same schema, codebook and answer order (same seed), order lengthened to `limit`.
    The first answers are the ones src already encoded, so they are kept, not encoded again."""
    old = Run(src).load()
    st = json.loads(json.dumps(old.state))
    dev = _dev()
    order = dev.aid.to_numpy()[np.random.default_rng(st["order_seed"]).permutation(len(dev))].tolist()[:limit]
    assert order[:len(st["order"])] == st["order"], "order prefix differs from the source run"
    assert not st["pending"], "source run has a pending request"
    run = Run(n)
    os.makedirs(run.req_dir, exist_ok=True)
    os.makedirs(run.rsp_dir, exist_ok=True)
    run.schema, run.cbs = old.schema, old.cbs
    st.update(run=n, extended_from=src, order=order, batch=batch)
    run.state = st
    run.save()
    print(f"run {n}: run {src} continued, {len(order)} {st['split']} answers ({st['pos']} already encoded), batch {batch}")


# ------------------------------------------------------------------ requests
def _fid(run, x, facet):
    """External id 'facet:T001' or bare 'T001' -> (facet, tid) resolved through merges."""
    if not isinstance(x, str):
        return None
    f, _, t = x.partition(":") if ":" in x else (facet, None, x)
    if f != facet or f not in run.cbs:
        return None
    r = run.cbs[f].resolve(t)
    return r if r and r != ROOT_ID else None


def _vocab_text(run):
    out = []
    for f in run.schema["facets"]:
        cb = run.cbs[f["id"]]
        out.append(f"[{f['id']}]")
        live = cb.live()
        if not live:
            out.append("  (no values yet)")
        for t in live:
            out.append(f"  {f['id']}:{t['id']} {t['label']}: {t['definition']} | include: {t['include']} | exclude: {t['exclude']}")
    return "\n".join(out)


def is_link(r):
    """A within-facet relation: a link between two statements of one answer (plan section 15)."""
    return r.get("from") == r.get("to")


def rel_text(schema):
    rs = schema.get("relations") or []
    if not any(is_link(r) for r in rs):
        return "\n".join(f"- {r['from']} --{r['name']}--> {r['to']}: {r['meaning']}" for r in rs) or "(none)"
    return "\n".join(f"- [{r['id']}] {r['from']} --{r['name']}--> {r['to']}: {r['meaning']}"
                     + (" (LINK between two statements)" if is_link(r) else "") for r in rs)


def links_of(run, enc, raw):
    """Validated links of one answer: [[i, j, relation id]] (1-based statement numbers), both statements filling
    the relation's facet with different values."""
    if not isinstance(raw, list) or enc == UNCODABLE:
        return []
    rel = {r["id"]: r for r in run.schema.get("relations") or [] if is_link(r)}
    out = []
    for x in raw:
        if not isinstance(x, dict):
            continue
        try:
            i, j, rid = int(x.get("from")), int(x.get("to")), str(x.get("relation", "")).strip()
        except (TypeError, ValueError):
            continue
        if rid not in rel or not (1 <= i <= len(enc) and 1 <= j <= len(enc)) or i == j:
            continue
        f = rel[rid]["from"]
        if f in enc[i - 1] and f in enc[j - 1] and [i, j, rid] not in out:
            out.append([i, j, rid])
    return out


def _prompt(run, items):
    s = run.schema
    fac = "\n".join(f"- {f['id']} ({f['cardinality']}): {f['name']}. {f['captures']} Test: {f['distinct_test']}" for f in s["facets"])
    rel = rel_text(s)
    ans = "\n".join(f"{lid}: {json.dumps(t, ensure_ascii=False)}" for lid, t in items)
    v = run.state.get("schema_version", "v1")
    return (ENCODE_V1 if v == "v1" else ENCODE_V3 if v == "v3" else ENCODE).format(q=Q, intent=s["intent"], statement_rule=s["statement_rule"], facets=fac,
                         relations=rel, vocab=_vocab_text(run), answers=ans)


def next_request(run):
    st = run.state
    if st["pending"]:
        return os.path.join(run.req_dir, st["pending"]["name"] + ".txt")
    text = dict(zip(*[_dev()[c] for c in ("aid", "text")]))
    keys = []
    for k in st["retry"]:
        if k not in keys and len(keys) < st["batch"]:
            keys.append(k)
    pos = st["pos"]
    while pos < len(st["order"]) and len(keys) < st["batch"]:
        a = st["order"][pos]
        k = norm_text(text[a])
        if k not in st["text_enc"] and k not in keys:
            keys.append(k)
        pos += 1
    st["pos"] = pos
    _assign_cached(run, text)
    if not keys:
        run.save()
        return None
    first = {}
    for a in st["order"][:pos]:
        first.setdefault(norm_text(text[a]), text[a])
    for k in st["retry"]:
        first.setdefault(k, next(text[a] for a in st["order"] if norm_text(text[a]) == k))
    local = {f"A{i + 1}": k for i, k in enumerate(keys)}
    st["step"] += 1
    name = f"{st['step']:03d}_encode"
    open(os.path.join(run.req_dir, name + ".txt"), "w").write(_prompt(run, [(l, first[k]) for l, k in local.items()]))
    st["pending"] = dict(name=name, local=local)
    run.save()
    return os.path.join(run.req_dir, name + ".txt")


def _assign_cached(run, text):
    st = run.state
    for a in st["order"][:st["pos"]]:
        k = norm_text(text[a])
        if k in st["text_enc"]:
            st["enc"][a] = st["text_enc"][k]
            if k in st.get("text_links", {}):
                st.setdefault("links", {})[a] = st["text_links"][k]


# ------------------------------------------------------------------ applying replies
def _add_new_values(run, new, name, events):
    refmap, queue = {}, list(new)
    for p in queue:
        f = p.get("facet")
        if f not in run.cbs:
            events.append(dict(event="refused", ref=p.get("ref"), why=f"unknown facet {f}"))
            continue
        cb = run.cbs[f]
        near = [r for r in (_fid(run, x, f) or refmap.get(x, (None, None))[1] for x in p.get("nearest", [])) if r]
        q = dict(p, nearest=near[:3], parent=ROOT_ID, aliases=[])
        try:
            tid = cb.add(q, introduced_by=name)
            refmap[p.get("ref")] = (f, tid)
            events.append(dict(event="added", facet=f, ref=p.get("ref"), term=tid, label=p.get("label")))
        except Refused as e:
            owner = cb._label_owner(p.get("label", "")) if p.get("label") else None
            fb = owner or (near[0] if near else None)
            refmap[p.get("ref")] = (f, cb.resolve(fb) if fb else None)
            cb._log("refused", label=p.get("label"), why=str(e), mapped_to=refmap[p.get("ref")][1], introduced_by=name)
            events.append(dict(event="refused", facet=f, ref=p.get("ref"), label=p.get("label"), why=str(e),
                               mapped_to=refmap[p.get("ref")][1]))
    return refmap


def _code(run, refmap, x, f):
    """One facet value from a reply. Besides "T001", "facet:T001" and "NEWn", accepts two forms the CLI encoder
    sometimes writes (2026-12-04, plan deviation 5): "facet:NEWn", and a value's exact label instead of its id
    (only if exactly one live value in the facet has that label)."""
    if not isinstance(x, str):
        return _fid(run, x, f)
    y = x.partition(":")[2] if x.partition(":")[0] == f else x
    if y.upper().startswith("NEW"):
        return refmap.get(y, (None, None))[1]
    r = _fid(run, x, f)
    if r or f not in run.cbs:
        return r
    hits = [t["id"] for t in run.cbs[f].live() if t["label"] == x.strip()]
    return run.cbs[f].resolve(hits[0]) if len(hits) == 1 else None


def replay(n):
    """Rebuild run n from its saved requests and replies with the current parser; no model calls. The old state is
    kept as state_before_replay.json. A later reply does not re-code an answer an earlier reply already coded (a
    retry request only happened because the earlier reply's codes were not understood)."""
    old_run = Run(n).load()
    old = old_run.state
    import shutil
    shutil.copy(os.path.join(old_run.dir, "state.json"), os.path.join(old_run.dir, "state_before_replay.json"))
    init(n, len(old["order"]), old["batch"], old["schema_version"], old["order_seed"], old["split"])
    run = Run(n).load()
    st = run.state
    assert st["order"] == old["order"]
    text = dict(zip(*[_dev()[c] for c in ("aid", "text")]))
    first_pos = {}
    for i, a in enumerate(st["order"]):
        first_pos.setdefault(norm_text(text[a]), i)
    for name in sorted(f[:-4] for f in os.listdir(run.req_dir) if f.endswith("_encode.txt")):
        local = {}
        for line in open(os.path.join(run.req_dir, name + ".txt")):
            m = re.match(r"^(A\d+): (\".*\")\s*$", line)
            if m:
                k = norm_text(json.loads(m.group(2)))
                if k not in st["text_enc"]:
                    local[m.group(1)] = k
        st["pos"] = max(st["pos"], 1 + max((first_pos[k] for k in local.values()), default=-1))
        st["step"] = int(name[:3])
        st["pending"] = dict(name=name, local=local)
        apply_reply(run, open(os.path.join(run.rsp_dir, name + ".txt")).read())
    st["pos"] = len(st["order"])
    _assign_cached(run, text)
    run.save()
    return dict(encoded=len(st["enc"]), retry=len(st["retry"]), old_encoded=len(old["enc"]))


def apply_reply(run, raw):
    st = run.state
    pend = st["pending"]
    if not pend:
        raise SystemExit("nothing pending")
    open(os.path.join(run.rsp_dir, pend["name"] + ".txt"), "w").write(raw)
    data = parse_reply(raw)
    events = []
    refmap = _add_new_values(run, data.get("new_values") or [], pend["name"], events)
    facets = {f["id"]: f for f in run.schema["facets"]}
    out = data.get("answers") or {}
    for lid, key in pend["local"].items():
        stmts = out.get(lid)
        if stmts is None:
            events.append(dict(event="missing", answer=lid))
            if key not in st["retry"]:
                st["retry"].append(key)
            continue
        if stmts == UNCODABLE or (isinstance(stmts, list) and stmts and stmts[0] == UNCODABLE):
            st["text_enc"][key] = UNCODABLE
        else:
            enc = []
            for s in stmts if isinstance(stmts, list) else [stmts]:
                if not isinstance(s, dict):
                    continue
                vals = {}
                for f, x in s.items():
                    if f not in facets or x in (None, "", "null"):
                        continue
                    r = _code(run, refmap, x, f)
                    if r:
                        vals[f] = r
                    else:
                        events.append(dict(event="bad_value", answer=lid, facet=f, value=x))
                if vals:
                    enc.append(vals)
            if not enc:
                events.append(dict(event="empty", answer=lid))
                if key not in st["retry"]:
                    st["retry"].append(key)
                continue
            st["text_enc"][key] = enc
            lk = links_of(run, enc, (data.get("links") or {}).get(lid))
            if lk:
                st.setdefault("text_links", {})[key] = lk
            elif key in st.get("text_links", {}):
                del st["text_links"][key]
        if key in st["retry"]:
            st["retry"].remove(key)
    text = dict(zip(*[_dev()[c] for c in ("aid", "text")]))
    _assign_cached(run, text)
    _promote(run, events)
    st["usage"].append(dict(step=pend["name"], events=len(events)))
    json.dump(events, open(os.path.join(run.rsp_dir, pend["name"] + "_events.json"), "w"), indent=1)
    st["pending"] = None
    run.save()
    return events


def _uses(run):
    """respondents per (facet, term)."""
    resp = dict(zip(*[_dev()[c] for c in ("aid", "respondent")]))
    seen = {}
    for a, enc in run.state["enc"].items():
        if enc == UNCODABLE:
            continue
        for s in enc:
            for f, t in s.items():
                t = run.cbs[f].resolve(t)
                if t:
                    seen.setdefault((f, t), set()).add(resp[a])
    return {k: len(v) for k, v in seen.items()}


def _promote(run, events):
    for (f, t), n in _uses(run).items():
        if n >= PROMOTE_AT and run.cbs[f].terms[t]["status"] == "provisional":
            run.cbs[f].promote(t, evidence=dict(respondents=n))
            events.append(dict(event="promoted", facet=f, term=t, respondents=n))


# ------------------------------------------------------------------ graph
GROUP = {"anes": ("Party asked about", lambda aid: "Republican Party" if aid.endswith("_rep") else "Democratic Party")}


def graph(run):
    """Weighted graph. Where the question itself splits answers into groups (ANES: the party asked about), every
    node and edge also carries respondents per group ("by_group"). The group comes from the question asked, not
    from coding."""
    st, s = run.state, run.schema
    resp = dict(zip(*[_dev()[c] for c in ("aid", "respondent")]))
    gname, gof = GROUP.get(DATASET, (None, None))
    node, edge = {}, {}
    rels = s.get("relations", [])
    n_unc = 0
    for a, enc in st["enc"].items():
        if enc == UNCODABLE:
            n_unc += 1
            continue
        for stt in enc:
            v = {f: run.cbs[f].resolve(t) for f, t in stt.items()}
            v = {f: t for f, t in v.items() if t}
            for f, t in v.items():
                node.setdefault((f, t), set()).add((resp[a], gof(a) if gof else None))
            for r in rels:
                if not is_link(r) and r["from"] in v and r["to"] in v:
                    edge.setdefault((r["id"], v[r["from"]], v[r["to"]]), set()).add((resp[a], gof(a) if gof else None))
        rmap = {r["id"]: r for r in rels}
        for i, j, rid in st.get("links", {}).get(a, []):
            f = rmap[rid]["from"]
            x, y = run.cbs[f].resolve(enc[i - 1][f]), run.cbs[f].resolve(enc[j - 1][f])
            if x and y and x != y:
                edge.setdefault((rid, x, y), set()).add((resp[a], gof(a) if gof else None))
    lab = lambda f, t: run.cbs[f].terms[t]["label"]
    nresp = lambda r: len({x for x, _ in r})                    # respondents, whatever the group
    bygrp = lambda r: dict(Counter(g for _, g in r)) if gof else None
    nodes = [dict(facet=f, term=t, label=lab(f, t), status=run.cbs[f].terms[t]["status"], respondents=nresp(r),
                  **({"by_group": bygrp(r)} if gof else {})) for (f, t), r in node.items()]
    rel = {r["id"]: r for r in rels}
    edges = [dict(relation=k, name=rel[k]["name"], source=f"{rel[k]['from']}:{a}", target=f"{rel[k]['to']}:{b}",
                  source_label=lab(rel[k]["from"], a), target_label=lab(rel[k]["to"], b), respondents=nresp(r),
                  **({"by_group": bygrp(r)} if gof else {})) for (k, a, b), r in edge.items()]
    groups = None
    if gof:
        groups = dict(name=gname, answers=dict(Counter(gof(a) for a in st["enc"])))
    return dict(answers=len(st["enc"]), uncodable=n_unc, groups=groups,
                statements=sum(len(e) for e in st["enc"].values() if e != UNCODABLE),
                nodes=sorted(nodes, key=lambda x: (x["facet"], -x["respondents"])),
                edges=sorted(edges, key=lambda x: -x["respondents"]))


def status(run):
    st = run.state
    g = graph(run)
    print(json.dumps(dict(pos=st["pos"], of=len(st["order"]), encoded=len(st["enc"]), retry=len(st["retry"]),
                          pending=bool(st["pending"]), statements=g["statements"], uncodable=g["uncodable"],
                          values={f: len(cb.live()) for f, cb in run.cbs.items()},
                          active={f: sum(t["status"] == "active" for t in cb.live()) for f, cb in run.cbs.items()},
                          edges=len(g["edges"])), indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["schema-request", "schema-apply", "init", "extend", "replay", "next", "apply", "status"])
    ap.add_argument("arg", nargs="?")
    ap.add_argument("arg2", nargs="?")
    ap.add_argument("--limit", type=int, default=300)
    ap.add_argument("--batch", type=int, default=25)
    ap.add_argument("--schema", default="v2", choices=["v1", "v2", "v2_rev", "v3"])
    ap.add_argument("--split", default="dev", choices=["dev", "test"])
    ap.add_argument("--rep", type=int, default=None, help="schema replicate number (stability step)")
    ap.add_argument("--from", dest="src", type=int, default=None, help="extend: the run to continue")
    ap.add_argument("--order-seed", type=int, default=None, help="answer order seed (default: the run number)")
    a = ap.parse_args(argv)
    if a.cmd == "schema-request":
        print(schema_request(a.arg, a.schema, a.rep))
    elif a.cmd == "schema-apply":
        print(schema_apply(a.arg, a.schema, a.rep))
    elif a.cmd == "init":
        init(int(a.arg), a.limit, a.batch, a.schema, a.order_seed, a.split)
    elif a.cmd == "extend":
        extend(int(a.arg), a.src, a.limit, a.batch)
    elif a.cmd == "replay":
        print(json.dumps(replay(int(a.arg))))
    elif a.cmd == "next":
        p = next_request(Run(int(a.arg)).load())
        print(p or "DONE")
    elif a.cmd == "apply":
        run = Run(int(a.arg)).load()
        ev = apply_reply(run, open(a.arg2).read())
        print(json.dumps(Counter(e["event"] for e in ev)))
    elif a.cmd == "status":
        status(Run(int(a.arg)).load())


if __name__ == "__main__":
    main()
