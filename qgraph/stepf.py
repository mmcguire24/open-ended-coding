"""Step F (plan_question_graph 13.4): edge recovery of H9's induced graph against the hand-coded causal graphs of
the inflation narratives, compared with the star baseline.

    INDUCE_DATASET=narr python -m qgraph.stepf request RUN OUTDIR TAG    # alignment request (no answers in it)
    INDUCE_DATASET=narr python -m qgraph.stepf score RUN REPLY [REPLY2] --out STEM

The alignment call sees the run's vocabulary (labels, definitions), the schema relations and the reference node
names only. It never sees an answer or a reference code. Its map is published with the result.
"""
import argparse, json, os, re
import numpy as np
import pandas as pd
from induce.data import ROOT
from .build import UNCODABLE, Q, Run, parse_reply

NODES = dict(pol="politics / government", c19="Covid-19", ukr="war in Ukraine", govspend="government spending",
             monpol="monetary policy", pudem="pent-up demand", demshift="demand shift", demand="demand in general",
             supchain="supply chains", labshort="labour shortage", energy="energy prices", supply="supply in general",
             exp="inflation expectations", base="base effects", debt="government debt", tax="taxes",
             profits="profits or greed", pi="price increase / inflation")
DIRS = ("cause_to_effect", "effect_to_cause", "not_causal")
B = 2000

ALIGN = """Survey question: {q}

A coding scheme was built for answers to this question. It has facets, each with values, and relations between
facets. Below are all its values and relations. Separately, there is a fixed list of nodes from a causal model of
inflation. You see no answers.

Facets and values (facet id, value id, label: definition):
{vocab}

Relations (id: from-facet --name--> to-facet: meaning):
{rels}

Causal-model nodes (id: name):
{nodes}

Task.
1. Map each value to the ONE node whose meaning it matches, or to "none" if no node matches. Do not map a value to
   "pi" unless it means the price increase itself. A value about an actor (who is responsible) maps to the node for
   that actor's domain only if the node names it (e.g. government -> pol); otherwise "none".
2. For each relation, say what it means causally when both its facets are filled in one statement:
   "cause_to_effect" (the from-value causes the to-value), "effect_to_cause" (the to-value causes the from-value),
   or "not_causal".

Reply format: {{"map": {{"<value id>": "<node id or none>", ...}}, "relations": {{"<relation id>": "<one of {dirs}>"}}}}
Every value id and relation id above must appear.
"""


def _vocab(run):
    return "\n".join(f"{f}, {t['id']}, {t['label']}: {t['definition']}" for f, cb in run.cbs.items() for t in cb.live())


def request(run, out, tag):
    rel = "\n".join(f"{r['id']}: {r['from']} --{r['name']}--> {r['to']}: {r['meaning']}" for r in run.schema["relations"])
    p = os.path.join(out, f"stepf_align_{tag}.txt")
    open(p, "w").write(ALIGN.format(q=Q, vocab=_vocab(run), rels=rel, dirs=", ".join(DIRS),
                                    nodes="\n".join(f"{k}: {v}" for k, v in NODES.items())))
    return p


def load_align(run, path):
    """Values are keyed "facet:id" (ids repeat across facets). A bare id in the reply is accepted only where it is
    unique across facets."""
    a = parse_reply(open(path).read())
    ids = {f"{f}:{t['id']}" for f, cb in run.cbs.items() for t in cb.live()}
    bare = {}
    for k in ids:
        bare.setdefault(k.split(":")[1], []).append(k)
    m = {}
    for k, v in (a.get("map") or {}).items():
        k = re.sub(r"[\s/,.|]+", ":", k.strip(), count=1) if ":" not in k else k.strip()   # "facet/T001", "facet, T001"
        k = k if k in ids else (bare[k][0] if len(bare.get(k, [])) == 1 else None)
        if k:
            m[k] = v if v in NODES else "none"
    missing = sorted(ids - set(m))
    m.update({k: "none" for k in missing})
    rels = {r["id"]: (a.get("relations") or {}).get(r["id"], "not_causal") for r in run.schema["relations"]}
    rels = {k: (v if v in DIRS else "not_causal") for k, v in rels.items()}
    return dict(map=m, relations=rels, unanswered=missing)


def graphs(run, al):
    """Per answer: (induced edge set, star edge set, node set)."""
    rel = {r["id"]: r for r in run.schema["relations"]}
    out = {}
    for a, enc in run.state["enc"].items():
        nodes, edges = set(), set()
        if enc != UNCODABLE:
            for s in enc:
                v = {f: run.cbs[f].resolve(t) for f, t in s.items()}
                n = {f: al["map"].get(f"{f}:{t}", "none") for f, t in v.items() if t}
                nodes |= {x for x in n.values() if x not in ("none", "pi")}
                for rid, d in al["relations"].items():
                    r = rel[rid]
                    if d == "not_causal" or r["from"] not in n or r["to"] not in n:
                        continue
                    c, e = (n[r["from"]], n[r["to"]]) if d == "cause_to_effect" else (n[r["to"]], n[r["from"]])
                    if "none" not in (c, e) and c != e and c != "pi":
                        edges.add((c, e))
        src = {c for c, _ in edges}
        ind = edges | {(x, "pi") for x in nodes if x not in src}
        star = {(x, "pi") for x in nodes}
        out[a] = (ind, star, nodes)
    return out


def reference(aids):
    r = pd.read_csv(os.path.join(ROOT, "data", "raw", "narr", "reference.csv"))
    d = dict(zip("narr_" + r.rid, r.dag_code))
    ref = {}
    for a in aids:
        code = d.get(a)
        es = set()
        if isinstance(code, str) and code.strip():
            for e in code.split(","):
                x = e.strip().split("+")
                if len(x) == 2:
                    es.add((x[0].strip(), x[1].strip()))
        ref[a] = es
    return ref


def _counts(pred, ref, aids):
    """tp, fp, fn per answer, as arrays."""
    return np.array([[len(pred[a] & ref[a]), len(pred[a] - ref[a]), len(ref[a] - pred[a])] for a in aids], float)


def _f1(c):
    tp, fp, fn = c.sum(0)
    return 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0.0


def _prf(c):
    tp, fp, fn = c.sum(0)
    return dict(precision=tp / (tp + fp) if tp + fp else None, recall=tp / (tp + fn) if tp + fn else None, f1=_f1(c))


def score(run, align_paths, out):
    al = load_align(run, align_paths[0])
    g = graphs(run, al)
    aids = sorted(g)
    ref = reference(aids)
    ind = {a: g[a][0] for a in aids}
    star = {a: g[a][1] for a in aids}
    ci, cs = _counts(ind, ref, aids), _counts(star, ref, aids)
    rng = np.random.default_rng(1)
    diffs, fi, fs = [], [], []
    for _ in range(B):
        w = np.bincount(rng.integers(0, len(aids), len(aids)), minlength=len(aids))[:, None]
        a, b = _f1(ci * w), _f1(cs * w)
        fi.append(a), fs.append(b), diffs.append(a - b)
    pct = lambda x: [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]
    # secondary
    refn = {a: {x for e in ref[a] for x in e} - {"pi"} for a in aids}
    nc = np.array([[len(g[a][2] & refn[a]), len(g[a][2] - refn[a]), len(refn[a] - g[a][2])] for a in aids], float)
    chain_ref = {a: {e for e in ref[a] if e[1] != "pi"} for a in aids}
    chain = np.array([[len(ind[a] & chain_ref[a]), len(chain_ref[a])] for a in aids], float).sum(0)
    ind_chain = sum(len({e for e in ind[a] if e[1] != "pi"}) for a in aids)
    vals = al["map"]
    res = dict(run=run.state["run"], answers=len(aids), with_reference_edges=sum(bool(ref[a]) for a in aids),
               uncodable=sum(run.state["enc"][a] == UNCODABLE for a in aids),
               reference_edges=int(sum(len(ref[a]) for a in aids)),
               reference_chain_edges=int(sum(len(chain_ref[a]) for a in aids)),
               relations=al["relations"], alignment_unanswered=al["unanswered"],
               induced=dict(**_prf(ci), ci=pct(fi)), star=dict(**_prf(cs), ci=pct(fs)),
               difference=dict(point=_f1(ci) - _f1(cs), ci=pct(diffs), resamples=B,
                               counts=bool(np.percentile(diffs, 2.5) > 0)),
               nodes=_prf(nc), chain_recall=dict(hit=int(chain[0]), of=int(chain[1]),
                                                 recall=chain[0] / chain[1] if chain[1] else None),
               induced_chain_edges=ind_chain,
               values=len(vals), values_to_none=sum(v == "none" for v in vals.values()),
               map={f"{f}:{t['id']}": dict(label=t["label"], node=vals.get(f"{f}:{t['id']}", "none"))
                    for f, cb in run.cbs.items() for t in cb.live()})
    if len(align_paths) > 1:
        al2 = load_align(run, align_paths[1])
        same = sum(al["map"][k] == al2["map"].get(k) for k in al["map"])
        g2 = graphs(run, al2)
        c2 = _counts({a: g2[a][0] for a in aids}, ref, aids)
        s2 = _counts({a: g2[a][1] for a in aids}, ref, aids)
        res["second_alignment"] = dict(map_agreement=same / len(al["map"]), relations=al2["relations"],
                                       induced_f1=_f1(c2), star_f1=_f1(s2), difference=_f1(c2) - _f1(s2))
    json.dump(res, open(out + ".json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in res.items() if k != "map"}, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["request", "score"])
    ap.add_argument("run", type=int)
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    run = Run(a.run).load()
    if a.cmd == "request":
        print(request(run, a.rest[0], a.rest[1]))
    else:
        score(run, a.rest, a.out)


if __name__ == "__main__":
    main()
