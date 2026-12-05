"""H9 facet review and one schema revision (docs/plan_question_graph.md section 10.3 C-D).

    python -m qgraph.review metrics RUN                    # use, overflow, NMI, relation support
    python -m qgraph.review reencode-requests RUN          # 100 answers, frozen vocabulary, batches of 25
    python -m qgraph.review reencode-apply RUN REPLY...    # -> Krippendorff alpha (MASI) per facet
    python -m qgraph.review missing-request RUN            # 50 answers next to their encodings
    python -m qgraph.review missing-apply RUN REPLY
    python -m qgraph.review report RUN --out STEM          # review JSON + markdown block for the reviser
    python -m qgraph.review revise-request RUN             # the reviser's request
    python -m qgraph.review revise-apply REPLY             # validates, freezes H9_schema_<ds>_v2_rev.json

Thresholds are the plan's (fixed before the run). A flag is information for the reviser, not a change.
"""
import argparse, itertools, json, os
from collections import Counter, defaultdict

import numpy as np

from .build import Q, Run, UNCODABLE, _dev, _vocab_text, parse_reply, schema_path, validate_schema, rel_text, links_of, is_link
from .prompts import MISSING, REENCODE, REENCODE_V3, REVISE
from induce.data import ROOT, norm_text

USE_MIN, NMI_MAX, REL_MIN, ALPHA_MIN = 0.05, 0.8, 5, 0.667
N_REENCODE, N_MISSING, BATCH = 100, 50, 25


# ------------------------------------------------------------------ maths
def masi(a, b):
    """MASI distance between two sets (Passonneau 2006): 1 - Jaccard * monotonicity."""
    a, b = set(a), set(b)
    if not a and not b:
        return 0.0
    j = len(a & b) / len(a | b)
    m = 1 if a == b else 2 / 3 if (a <= b or b <= a) else 1 / 3 if a & b else 0
    return 1 - j * m


def kalpha(units, dist):
    """Krippendorff's alpha. units: list of lists of values (one list per unit, values from the coders
    that coded it). Units with fewer than 2 values are dropped. Pairs within a unit are weighted 1/(m_u - 1)."""
    units = [u for u in units if len(u) >= 2]
    vals = Counter(v for u in units for v in u)
    n = sum(vals.values())
    if n < 2:
        return float("nan")
    do = sum(sum(dist(x, y) for x, y in itertools.permutations(u, 2)) / (len(u) - 1) for u in units) / n
    kinds = list(vals)                         # expected disagreement from value counts (same as all pairs)
    de = sum(vals[x] * vals[y] * dist(x, y) for x in kinds for y in kinds if x != y) / (n * (n - 1))
    return 1.0 if de == 0 else 1 - do / de


def nmi(x, y):
    """Normalised mutual information (arithmetic-mean normalisation) between two label lists."""
    n = len(x)
    if n == 0:
        return float("nan")
    cx, cy, cxy = Counter(x), Counter(y), Counter(zip(x, y))
    hx = -sum(c / n * np.log(c / n) for c in cx.values())
    hy = -sum(c / n * np.log(c / n) for c in cy.values())
    mi = sum(c / n * np.log(c * n / (cx[a] * cy[b])) for (a, b), c in cxy.items())
    return 0.0 if hx + hy == 0 else float(2 * mi / (hx + hy))


# ------------------------------------------------------------------ helpers
def _review_dir(run):
    d = os.path.join(run.dir, "review")
    os.makedirs(d, exist_ok=True)
    return d


def _label(run, f, t):
    return run.cbs[f].terms[run.cbs[f].resolve(t)]["label"]


def _sets(run, enc):
    """Answer encoding -> {facet: set of resolved values}."""
    out = {f["id"]: set() for f in run.schema["facets"]}
    if enc != UNCODABLE:
        for s in enc:
            for f, t in s.items():
                r = run.cbs[f].resolve(t)
                if r:
                    out[f].add(r)
    return out


def _sample(run, n, seed):
    aids = sorted(run.state["enc"])
    return [aids[i] for i in np.random.default_rng(seed).permutation(len(aids))[:n]]


def _render(run, enc):
    if enc == UNCODABLE:
        return "UNCODABLE"
    return " || ".join("; ".join(f"{f}={_label(run, f, t)}" for f, t in s.items()) for s in enc)


# ------------------------------------------------------------------ C: metrics
def metrics(run):
    st, facets = run.state, [f["id"] for f in run.schema["facets"]]
    resp = dict(zip(*[_dev()[c] for c in ("aid", "respondent")]))
    stm = [s for e in st["enc"].values() if e != UNCODABLE for s in e]
    use = {f: sum(f in s for s in stm) / len(stm) for f in facets}
    added = Counter(e["facet"] for name in sorted(os.listdir(run.rsp_dir)) if name.endswith("_events.json")
                    for e in json.load(open(os.path.join(run.rsp_dir, name))) if e.get("event") == "added")
    unc = [a for a, e in st["enc"].items() if e == UNCODABLE]
    text = dict(zip(*[_dev()[c] for c in ("aid", "text")]))
    red = {}
    for a, b in itertools.combinations(facets, 2):
        both = [s for s in stm if a in s and b in s]
        red[f"{a}~{b}"] = dict(statements=len(both), nmi=round(nmi([run.cbs[a].resolve(s[a]) for s in both],
                                                                    [run.cbs[b].resolve(s[b]) for s in both]), 3))
    rel = {}
    for r in run.schema.get("relations") or []:
        edges = defaultdict(set)
        for a, e in st["enc"].items():
            if e == UNCODABLE:
                continue
            for s in e:
                if r["from"] in s and r["to"] in s:
                    edges[(_label(run, r["from"], s[r["from"]]), _label(run, r["to"], s[r["to"]]))].add(resp[a])
        top = sorted(((len(v), k) for k, v in edges.items()), reverse=True)
        rel[r["id"]] = dict(name=f"{r['from']} -{r['name']}-> {r['to']}", edges=len(edges),
                            max_respondents=top[0][0] if top else 0,
                            top=[dict(pair=list(k), respondents=n) for n, k in top[:5]])
    flags = [f"facet {f}: used in {use[f]:.0%} of statements (< {USE_MIN:.0%})" for f in facets if use[f] < USE_MIN]
    flags += [f"facets {k}: NMI {v['nmi']} (> {NMI_MAX})" for k, v in red.items() if v["nmi"] > NMI_MAX]
    flags += [f"relation {k}: strongest edge has {v['max_respondents']} respondents (< {REL_MIN})"
              for k, v in rel.items() if v["max_respondents"] < REL_MIN]
    return dict(answers=len(st["enc"]), statements=len(stm), use={f: round(v, 3) for f, v in use.items()},
                values_added_during_encoding=dict(added), values_per_facet={f: len(run.cbs[f].live()) for f in facets},
                uncodable=dict(n=len(unc), texts=Counter(text[a] for a in unc).most_common(10)),
                redundancy=red, relations=rel, flags=flags)


# ------------------------------------------------------------------ C: reliability (re-encode, frozen vocabulary)
def reencode_requests(run, out_dir, n=N_REENCODE, seed=1, tag="", skip=0):
    """Re-encode a sample with the vocabulary frozen. `tag` keeps a second check's files apart (plan 10.5)."""
    text = dict(zip(*[_dev()[c] for c in ("aid", "text")]))
    enc = run.state["enc"] if encs is None else encs      # plan 18: audit frozen encodings of fresh answers
    if encs is not None:
        aids = list(encs)
    elif skip:      # sample only answers after the first `skip` of the run's order (plan 10.5, gate 3: new answers only)
        old = set(run.state["order"][:skip])
        pool = sorted(a for a in run.state["enc"] if a not in old)
        aids = [pool[i] for i in np.random.default_rng(seed).permutation(len(pool))[:n]]
    else:
        aids = _sample(run, n, seed=seed)
    keys = list(dict.fromkeys(norm_text(text[a]) for a in aids))
    first = {}
    for a in aids:
        first.setdefault(norm_text(text[a]), text[a])
    s = run.schema
    fac = "\n".join(f"- {f['id']} ({f['cardinality']}): {f['name']}. {f['captures']} Test: {f['distinct_test']}" for f in s["facets"])
    rel = rel_text(s)
    P = REENCODE_V3 if run.state.get("schema_version") == "v3" else REENCODE
    meta, paths = dict(aids=aids, batches=[]), []
    for b in range(0, len(keys), BATCH):
        local = {f"A{i + 1}": k for i, k in enumerate(keys[b:b + BATCH])}
        ans = "\n".join(f"{l}: {json.dumps(first[k], ensure_ascii=False)}" for l, k in local.items())
        p = os.path.join(out_dir, f"reencode_{len(paths) + 1:03d}.txt")
        open(p, "w").write(P.format(q=Q, intent=s["intent"], statement_rule=s["statement_rule"], facets=fac,
                                    relations=rel, vocab=_vocab_text(run), answers=ans))
        meta["batches"].append(local)
        paths.append(p)
    json.dump(meta, open(os.path.join(_review_dir(run), f"reencode_meta{tag}.json"), "w"), indent=1)
    return paths


def _by_label(cb, t):
    """A reply that gives a value's exact label instead of its id (seen 2026-12-04 in two MIP re-encode batches):
    accept it only if exactly one live value in the facet has that label."""
    hits = [x["id"] for x in cb.live() if x["label"] == t.strip()]
    return cb.resolve(hits[0]) if len(hits) == 1 else None


def reencode_apply(run, replies, tag=""):
    meta = json.load(open(os.path.join(_review_dir(run), f"reencode_meta{tag}.json")))
    text = dict(zip(*[_dev()[c] for c in ("aid", "text")]))
    second, bad, links2 = {}, 0, {}
    for local, path in zip(meta["batches"], replies):
        whole = parse_reply(open(path).read())
        data = whole.get("answers") or {}
        for l, k in local.items():
            x = data.get(l)
            if x is None:
                bad += 1
                continue
            if x == UNCODABLE or (isinstance(x, list) and x and x[0] == UNCODABLE):
                second[k] = UNCODABLE
                continue
            enc = []
            for s in x if isinstance(x, list) else [x]:
                if isinstance(s, dict):
                    v = {}
                    for f, t in s.items():
                        if f in run.cbs and isinstance(t, str):
                            r = run.cbs[f].resolve(t.partition(":")[2] if ":" in t else t) or _by_label(run.cbs[f], t)
                            if r:
                                v[f] = r
                            else:
                                bad += 1
                    if v:
                        enc.append(v)
            second[k] = enc or UNCODABLE
            links2[k] = links_of(run, second[k], (whole.get("links") or {}).get(l))
    out = dict(answers=0, missing_or_invalid=bad, alpha={}, exact_agreement={})
    pairs = [(_sets(run, run.state["enc"][a]), _sets(run, second[norm_text(text[a])]))
             for a in meta["aids"] if norm_text(text[a]) in second]
    out["answers"] = len(pairs)
    json.dump({f: [[sorted(p[0][f]), sorted(p[1][f])] for p in pairs] for f in run.cbs},
              open(os.path.join(_review_dir(run), f"reliability_pairs{tag}.json"), "w"))
    for f in run.cbs:
        units = [[frozenset(p[0][f]), frozenset(p[1][f])] for p in pairs]
        out["alpha"][f] = round(kalpha(units, masi), 3)
        out["exact_agreement"][f] = round(np.mean([u[0] == u[1] for u in units]), 3)
    if any(is_link(r) for r in run.schema.get("relations") or []):     # plan section 15: link reliability
        def lset(enc, lk):
            if enc == UNCODABLE:
                return frozenset()
            res = set()
            for i, j, rid in lk:
                f = next(r for r in run.schema["relations"] if r["id"] == rid)["from"]
                x, y = run.cbs[f].resolve(enc[i - 1][f]), run.cbs[f].resolve(enc[j - 1][f])
                if x and y and x != y:
                    res.add((rid, x, y))
            return frozenset(res)
        lu = [[lset(run.state["enc"][a], run.state.get("links", {}).get(a, [])),
               lset(second[norm_text(text[a])], links2.get(norm_text(text[a]), []))]
              for a in meta["aids"] if norm_text(text[a]) in second]
        out["links"] = dict(alpha=round(kalpha(lu, masi), 3), exact_agreement=round(np.mean([u[0] == u[1] for u in lu]), 3),
                            answers_with_link=[sum(bool(u[0]) for u in lu), sum(bool(u[1]) for u in lu)])
        rng, bs = np.random.default_rng(1), []                         # plan 17: interval over answers
        for _ in range(2000):
            bs.append(kalpha([lu[i] for i in rng.integers(0, len(lu), len(lu))], masi))
        bs = [b for b in bs if b == b]
        out["links"]["ci"] = [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
        out["alpha"]["_links"] = out["links"]["alpha"]
    out["flags"] = [f"facet {f}: alpha {a} (< {ALPHA_MIN})" for f, a in out["alpha"].items() if a < ALPHA_MIN]
    json.dump(out, open(os.path.join(_review_dir(run), f"reliability{tag}.json"), "w"), indent=1)
    return out


# ------------------------------------------------------------------ C: missing points
def missing_request(run, out_dir, n=N_MISSING, chunk=50, seed=2, skip=0, tag="", encs=None):
    """Missed-point audit. Dev review: 50 answers (seed 2). Held-out outcome (plan 10.4): n=None audits every
    encoded answer, in chunks of `chunk`, one fresh agent per chunk. `skip` samples only after the first `skip`
    answers of the run's order, and `tag` keeps a second audit's files apart (plan 10.5, completion to 2,000)."""
    text = dict(zip(*[_dev()[c] for c in ("aid", "text")]))
    enc = run.state["enc"] if encs is None else encs      # plan 18: audit frozen encodings of fresh answers
    if encs is not None:
        aids = list(encs)
    elif skip:
        old = set(run.state["order"][:skip])
        pool = sorted(a for a in run.state["enc"] if a not in old)
        aids = [pool[i] for i in np.random.default_rng(seed).permutation(len(pool))[:n]]
    else:
        aids = _sample(run, len(run.state["enc"]) if n is None else n, seed=seed)
    s = run.schema
    fac = "\n".join(f"- {f['id']}: {f['name']}. {f['captures']}" for f in s["facets"])
    chunks, paths = [aids[i:i + chunk] for i in range(0, len(aids), chunk)], []
    for c, part in enumerate(chunks):
        items = "\n".join(f"M{i + 1}: {json.dumps(text[a], ensure_ascii=False)}\n    ENCODED AS: {_render(run, enc[a])}"
                          for i, a in enumerate(part))
        p = os.path.join(out_dir, f"missing{tag}_{c + 1:03d}.txt")
        open(p, "w").write(MISSING.format(q=Q, intent=s["intent"], facets=fac, vocab=_vocab_text(run), items=items))
        paths.append(p)
    json.dump(dict(aids=aids, chunks=chunks, seed=seed, skip=skip, frozen=encs is not None), open(os.path.join(_review_dir(run), f"missing_meta{tag}.json"), "w"))
    return paths


def missing_apply(run, replies, tag=""):
    meta = json.load(open(os.path.join(_review_dir(run), f"missing_meta{tag}.json")))
    chunks = meta.get("chunks") or [meta["aids"]]
    per, recurring = {}, []
    for part, reply in zip(chunks, replies):
        d = parse_reply(open(reply).read())
        got = d.get("answers") or {}
        for i, a in enumerate(part):
            per[a] = got.get(f"M{i + 1}")
        recurring += d.get("recurring") or []
    n_miss = sum(bool(v) for v in per.values())
    out = dict(answers=len(per), answers_with_missed_point=n_miss, not_returned=sum(v is None for v in per.values()),
               per_answer=per, recurring=recurring)
    json.dump(out, open(os.path.join(_review_dir(run), f"missing{tag}.json"), "w"), indent=1, ensure_ascii=False)
    return out


# ------------------------------------------------------------------ report and revision
def report(run, stem):
    rd = _review_dir(run)
    out = dict(run=run.state["run"], thresholds=dict(use_min=USE_MIN, nmi_max=NMI_MAX, relation_min=REL_MIN, alpha_min=ALPHA_MIN),
               metrics=metrics(run), reliability=json.load(open(os.path.join(rd, "reliability.json"))),
               missing=json.load(open(os.path.join(rd, "missing.json"))))
    json.dump(out, open(stem + ".json", "w"), indent=1, ensure_ascii=False)
    return out


def _report_text(r):
    m, rel, mis = r["metrics"], r["reliability"], r["missing"]
    L = [f"Answers encoded: {m['answers']}; statements: {m['statements']}; uncodable: {m['uncodable']['n']}.",
         "Share of statements that fill each facet: " + ", ".join(f"{f} {v:.0%}" for f, v in m["use"].items()) + ".",
         "Values added during encoding, per facet: " + (", ".join(f"{f} {v}" for f, v in m["values_added_during_encoding"].items()) or "none") + ".",
         "Redundancy (NMI between two facets' values, statements filling both): " + ", ".join(f"{k} {v['nmi']} (n={v['statements']})" for k, v in m["redundancy"].items()) + ".",
         "Relations (strongest edges, respondents):"]
    for k, v in m["relations"].items():
        L.append(f"  {v['name']}: " + "; ".join(f"{p['pair'][0]} -> {p['pair'][1]} ({p['respondents']})" for p in v["top"]))
    L.append("Re-encoding agreement (Krippendorff alpha, MASI) per facet: " + ", ".join(f"{f} {a}" for f, a in rel["alpha"].items()) + ".")
    L.append(f"Missing-points check: {mis['answers_with_missed_point']} of {mis['answers']} answers had a point the encoding did not express.")
    L.append("Recurring missing points named by the checker:")
    L += [f"  - {x}" for x in mis["recurring"]] or ["  (none)"]
    L.append("FLAGS: " + ("; ".join(m["flags"] + rel["flags"]) or "none"))
    return "\n".join(L)


def revise_request(run, out_dir):
    rd = _review_dir(run)
    r = dict(metrics=metrics(run), reliability=json.load(open(os.path.join(rd, "reliability.json"))),
             missing=json.load(open(os.path.join(rd, "missing.json"))))
    text = dict(zip(*[_dev()[c] for c in ("aid", "text")]))
    aids = json.load(open(os.path.join(rd, "missing_meta.json")))["aids"][:N_MISSING]
    items = "\n".join(f"M{i + 1}: {json.dumps(text[a], ensure_ascii=False)}\n    ENCODED AS: {_render(run, enc[a])}"
                      for i, a in enumerate(aids))
    sch = {k: run.schema[k] for k in ("intent", "facets", "relations", "statement_rule")}
    p = os.path.join(out_dir, "revise_001.txt")
    open(p, "w").write(REVISE.format(q=Q, schema=json.dumps(sch, indent=1, ensure_ascii=False), report=_report_text(r), items=items))
    return p


def revise_apply(reply):
    s = parse_reply(open(reply).read())
    errs = validate_schema(s)
    if errs:
        raise SystemExit("schema refused:\n- " + "\n- ".join(errs))
    from induce.data import DATASET
    s = dict(dataset=DATASET, schema_version="v2_rev", question=Q,
             derived_from="question-only schema revised once after the dev facet review (plan section 10.3 D)", **s)
    p = os.path.join(ROOT, "docs", "results", f"H9_schema_{DATASET}_v2_rev.json")
    json.dump(s, open(p, "w"), indent=1, ensure_ascii=False)
    return p


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["metrics", "reencode-requests", "reencode-apply", "missing-request", "missing-apply",
                                    "report", "revise-request", "revise-apply"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--out")
    ap.add_argument("--n", type=int, default=N_REENCODE, help="reencode-requests: sample size")
    ap.add_argument("--seed", type=int, default=None, help="reencode-requests (default 1), missing-request (default 2): sample seed")
    ap.add_argument("--skip", type=int, default=0, help="reencode-requests: sample only after the first SKIP answers of the order")
    ap.add_argument("--tag", default="", help="reencode-*: suffix that keeps a second check's files apart")
    ap.add_argument("--all", action="store_true", help="missing-request: audit every encoded answer")
    a = ap.parse_args(argv)
    if a.cmd == "revise-apply":
        print(revise_apply(a.args[0]))
        return
    run = Run(int(a.args[0])).load()
    if a.cmd == "metrics":
        print(json.dumps(metrics(run), indent=1, ensure_ascii=False))
    elif a.cmd == "reencode-requests":
        print("\n".join(reencode_requests(run, a.out, a.n, 1 if a.seed is None else a.seed, a.tag, a.skip)))
    elif a.cmd == "reencode-apply":
        print(json.dumps(reencode_apply(run, a.args[1:], a.tag), indent=1))
    elif a.cmd == "missing-request":
        print("\n".join(missing_request(run, a.out, None if a.all else N_MISSING, seed=2 if a.seed is None else a.seed,
                                         skip=a.skip, tag=a.tag)))
    elif a.cmd == "missing-apply":
        r = missing_apply(run, a.args[1:], a.tag)
        print(json.dumps({k: r[k] for k in ("answers", "answers_with_missed_point", "not_returned")}))
    elif a.cmd == "report":
        r = report(run, a.out)
        print(_report_text(r))
    elif a.cmd == "revise-request":
        print(revise_request(run, a.out))


if __name__ == "__main__":
    main()
