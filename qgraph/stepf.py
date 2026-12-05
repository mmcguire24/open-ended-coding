"""Step F (plan_question_graph 13.4): edge recovery of H9's induced graph against the hand-coded causal graphs of
the inflation narratives, compared with the star baseline.

    INDUCE_DATASET=narr python -m qgraph.stepf request RUN OUTDIR TAG    # alignment request (no answers in it)
    INDUCE_DATASET=narr python -m qgraph.stepf score RUN REPLY [REPLY2] --out STEM

Plan 15 (chains): frozen encodings take --tag/--window (fresh answers 401-600 for H9c), links between statements
are scored as chain edges, and `compare2` uses the agreement alignment (two calls must agree, else none / not_causal).

The alignment call sees the run's vocabulary (labels, definitions), the schema relations and the reference node
names only. It never sees an answer or a reference code. Its map is published with the result.
"""
import argparse, json, os, re
import numpy as np
import pandas as pd
from induce.data import ROOT
from induce.data import norm_text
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

Reply format: {{"map": {{"<facet id>:<value id>": "<node id or none>", ...}}, "relations": {{"<relation id>": "<one of {dirs}>"}}}}
Every value and relation id above must appear. Value ids repeat across facets, so key each value as
"<facet id>:<value id>" (for example "cause:T001").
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


def agree_align(run, p1, p2):
    """Plan 15.2: a value maps to a node only if both alignment calls give the same node; a relation's direction
    counts only if both calls agree."""
    a, b = load_align(run, p1), load_align(run, p2)
    m = {k: (v if b["map"].get(k) == v else "none") for k, v in a["map"].items()}
    r = {k: (v if b["relations"].get(k) == v else "not_causal") for k, v in a["relations"].items()}
    return dict(map=m, relations=r, unanswered=sorted(set(a["unanswered"]) | set(b["unanswered"])),
                map_agreement=sum(a["map"][k] == b["map"].get(k) for k in a["map"]) / len(a["map"]),
                relations_agree=sum(a["relations"][k] == b["relations"].get(k) for k in a["relations"]))


def graphs(run, al, encs=None, links=None):
    """Per answer: (induced edge set, star edge set, node set, link edge set). encs: answer -> encoding (default: the
    run's own); links: answer -> [[i, j, relation id]] (plan 15: within-facet links between statements)."""
    rel = {r["id"]: r for r in run.schema["relations"]}
    links = links or {}
    out = {}
    for a, enc in (run.state["enc"] if encs is None else encs).items():
        nodes, edges, lk = set(), set(), set()
        ns = []
        if enc != UNCODABLE:
            for s in enc:
                v = {f: run.cbs[f].resolve(t) for f, t in s.items()}
                n = {f: al["map"].get(f"{f}:{t}", "none") for f, t in v.items() if t}
                ns.append(n)
                nodes |= {x for x in n.values() if x not in ("none", "pi")}
                for rid, d in al["relations"].items():
                    r = rel[rid]
                    if d == "not_causal" or r["from"] == r["to"] or r["from"] not in n or r["to"] not in n:
                        continue
                    c, e = (n[r["from"]], n[r["to"]]) if d == "cause_to_effect" else (n[r["to"]], n[r["from"]])
                    if "none" not in (c, e) and c != e and c != "pi":
                        edges.add((c, e))
            for i, j, rid in links.get(a, []):
                d, f = al["relations"].get(rid, "not_causal"), rel[rid]["from"]
                if d == "not_causal" or i > len(ns) or j > len(ns):
                    continue
                x, y = ns[i - 1].get(f, "none"), ns[j - 1].get(f, "none")
                c, e = (x, y) if d == "cause_to_effect" else (y, x)
                if "none" not in (c, e) and c != e and c != "pi":
                    edges.add((c, e)), lk.add((c, e))
        src = {c for c, _ in edges}
        ind = edges | {(x, "pi") for x in nodes if x not in src}
        star = {(x, "pi") for x in nodes}
        out[a] = (ind, star, nodes, lk)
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


def score(run, align_paths, out, frozen=False):
    encs = frozen_encs(run) if frozen else run.state["enc"]
    al = load_align(run, align_paths[0])
    g = graphs(run, al, encs)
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
               uncodable=sum(encs[a] == UNCODABLE for a in aids), frozen_fresh=frozen,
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
        g2 = graphs(run, al2, encs)
        c2 = _counts({a: g2[a][0] for a in aids}, ref, aids)
        s2 = _counts({a: g2[a][1] for a in aids}, ref, aids)
        res["second_alignment"] = dict(map_agreement=same / len(al["map"]), relations=al2["relations"],
                                       induced_f1=_f1(c2), star_f1=_f1(s2), difference=_f1(c2) - _f1(s2))
    json.dump(res, open(out + ".json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in res.items() if k != "map"}, indent=1))


def compare(run_a, al_a, run_b, al_b, out):
    """Plan 14.2: arms A and B on the same fresh answers and the same 2,000 answer resamples."""
    ga = graphs(run_a, load_align(run_a, al_a), frozen_encs(run_a))
    gb = graphs(run_b, load_align(run_b, al_b), frozen_encs(run_b))
    aids = sorted(ga)
    assert aids == sorted(gb)
    ref = reference(aids)
    C = {k: _counts({a: g[a][i] for a in aids}, ref, aids)
         for k, g, i in (("A_graph", ga, 0), ("A_star", ga, 1), ("B_graph", gb, 0), ("B_star", gb, 1))}
    rng = np.random.default_rng(1)
    pairs = dict(primary_B_graph_minus_B_star=("B_graph", "B_star"), B_graph_minus_A_graph=("B_graph", "A_graph"),
                 A_graph_minus_A_star=("A_graph", "A_star"), B_star_minus_A_star=("B_star", "A_star"))
    boot = {k: [] for k in pairs}
    for _ in range(B):
        w = np.bincount(rng.integers(0, len(aids), len(aids)), minlength=len(aids))[:, None]
        f = {k: _f1(c * w) for k, c in C.items()}
        for k, (x, y) in pairs.items():
            boot[k].append(f[x] - f[y])
    pct = lambda x: [round(float(np.percentile(x, 2.5)), 4), round(float(np.percentile(x, 97.5)), 4)]
    chain = lambda g: (sum(len({e for e in g[a][0] if e[1] != "pi"} & ref[a]) for a in aids),
                       sum(len({e for e in g[a][0] if e[1] != "pi"}) for a in aids))
    nch = sum(1 for a in aids for e in ref[a] if e[1] != "pi")
    res = dict(answers=len(aids), reference_edges=int(sum(len(ref[a]) for a in aids)), reference_chain_edges=nch,
               arms={k: _prf(c) for k, c in C.items()},
               differences={k: dict(point=round(_f1(C[x]) - _f1(C[y]), 4), ci=pct(boot[k])) for k, (x, y) in pairs.items()},
               chains={arm: dict(hit=chain(g)[0], drawn=chain(g)[1], of=nch) for arm, g in (("A", ga), ("B", gb))},
               rule=dict(counts=bool(np.percentile(boot["primary_B_graph_minus_B_star"], 2.5) > 0)))
    json.dump(res, open(out + ".json", "w"), indent=1)
    print(json.dumps(res, indent=1))


def compare2(arms, out, tag):
    """Plan 15.2: arms {name: (run, align1, align2)} on the same fresh answers (frozen encodings with `tag`),
    agreement alignment, the same 2,000 answer resamples. Primary: C graph - C star."""
    G, AL = {}, {}
    for k, (run, p1, p2) in arms.items():
        AL[k] = agree_align(run, p1, p2)
        G[k] = graphs(run, AL[k], frozen_encs(run, tag), frozen_links(run, tag))
    aids = sorted(next(iter(G.values())))
    assert all(sorted(g) == aids for g in G.values())
    ref = reference(aids)
    C = {}
    for k, g in G.items():
        C[k + "_graph"] = _counts({a: g[a][0] for a in aids}, ref, aids)
        C[k + "_star"] = _counts({a: g[a][1] for a in aids}, ref, aids)
    pairs = dict(primary_C_graph_minus_C_star=("C_graph", "C_star"), C_graph_minus_A_graph=("C_graph", "A_graph"),
                 A_graph_minus_A_star=("A_graph", "A_star"), C_star_minus_A_star=("C_star", "A_star"))
    rng = np.random.default_rng(1)
    boot = {k: [] for k in pairs}
    for _ in range(B):
        w = np.bincount(rng.integers(0, len(aids), len(aids)), minlength=len(aids))[:, None]
        f = {k: _f1(c * w) for k, c in C.items()}
        for k, (x, y) in pairs.items():
            boot[k].append(f[x] - f[y])
    pct = lambda x: [round(float(np.percentile(x, 2.5)), 4), round(float(np.percentile(x, 97.5)), 4)]
    chain_ref = {a: {e for e in ref[a] if e[1] != "pi"} for a in aids}
    nch = sum(len(v) for v in chain_ref.values())
    chains, links = {}, {}
    for k, g in G.items():
        drawn = {a: {e for e in g[a][0] if e[1] != "pi"} for a in aids}
        chains[k] = dict(hit=sum(len(drawn[a] & chain_ref[a]) for a in aids), drawn=sum(len(v) for v in drawn.values()),
                         of=nch)
        lk = {a: g[a][3] for a in aids}
        links[k] = dict(answers_with_link_edge=sum(bool(v) for v in lk.values()), link_edges=sum(len(v) for v in lk.values()),
                        match_reference_chain=sum(len(lk[a] & chain_ref[a]) for a in aids),
                        raw_links=sum(len(v) for v in frozen_links(arms[k][0], tag).values()))
    res = dict(answers=len(aids), window=json.load(open(_frozen_meta(arms["A"][0], tag))).get("window"),
               reference_edges=int(sum(len(ref[a]) for a in aids)), reference_chain_edges=nch,
               alignment={k: dict(map_agreement=round(v["map_agreement"], 3), relations=v["relations"],
                                  relations_agree=v["relations_agree"], values=len(v["map"]),
                                  values_to_none=sum(x == "none" for x in v["map"].values())) for k, v in AL.items()},
               arms={k: _prf(c) for k, c in C.items()},
               differences={k: dict(point=round(_f1(C[x]) - _f1(C[y]), 4), ci=pct(boot[k])) for k, (x, y) in pairs.items()},
               chains=chains, links=links,
               interval_above_zero=bool(np.percentile(boot["primary_C_graph_minus_C_star"], 2.5) > 0),
               map={k: {f"{f}:{t['id']}": dict(label=t["label"], node=AL[k]["map"].get(f"{f}:{t['id']}", "none"))
                        for f, cb in arms[k][0].cbs.items() for t in cb.live()} for k in arms})
    json.dump(res, open(out + ".json", "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "map"}, indent=1))


def compare_arms(arms, pairs, primary, out, tag):
    """Plan 16: any number of arms {name: (run, align1, align2)} on the same frozen answers (tag), agreement
    alignment, the same 2,000 resamples; pairs {label: (arm_x, arm_y)} with arm names like "8_graph", "6_star"."""
    G, AL = {}, {}
    for k, (run, p1, p2) in arms.items():
        AL[k] = agree_align(run, p1, p2)
        G[k] = graphs(run, AL[k], frozen_encs(run, tag), frozen_links(run, tag))
    G["8_nolinks"] = graphs(arms["8"][0], AL["8"], frozen_encs(arms["8"][0], tag), {}) if "8" in arms else None
    G = {k: v for k, v in G.items() if v is not None}
    aids = sorted(next(iter(G.values())))
    assert all(sorted(g) == aids for g in G.values())
    ref = reference(aids)
    C = {}
    for k, g in G.items():
        C[k + "_graph"] = _counts({a: g[a][0] for a in aids}, ref, aids)
        C[k + "_star"] = _counts({a: g[a][1] for a in aids}, ref, aids)
    rng = np.random.default_rng(1)
    boot = {k: [] for k in pairs}
    for _ in range(B):
        w = np.bincount(rng.integers(0, len(aids), len(aids)), minlength=len(aids))[:, None]
        f = {k: _f1(c * w) for k, c in C.items()}
        for k, (x, y) in pairs.items():
            boot[k].append(f[x] - f[y])
    pct = lambda x: [round(float(np.percentile(x, 2.5)), 4), round(float(np.percentile(x, 97.5)), 4)]
    chain_ref = {a: {e for e in ref[a] if e[1] != "pi"} for a in aids}
    nch = sum(len(v) for v in chain_ref.values())
    chains = {}
    for k, g in G.items():
        drawn = {a: {e for e in g[a][0] if e[1] != "pi"} for a in aids}
        lk = {a: g[a][3] for a in aids}
        chains[k] = dict(hit=sum(len(drawn[a] & chain_ref[a]) for a in aids), drawn=sum(len(v) for v in drawn.values()), of=nch,
                         link_edges=sum(len(v) for v in lk.values()), link_hits=sum(len(lk[a] & chain_ref[a]) for a in aids))
    res = dict(answers=len(aids), tag=tag, reference_edges=int(sum(len(ref[a]) for a in aids)), reference_chain_edges=nch,
               alignment={k: dict(map_agreement=round(v["map_agreement"], 3), relations=v["relations"],
                                  values=len(v["map"]), values_to_none=sum(x == "none" for x in v["map"].values()))
                          for k, v in AL.items()},
               arms={k: {m: (round(x, 4) if x is not None else None) for m, x in _prf(c).items()} for k, c in C.items()},
               differences={k: dict(point=round(_f1(C[x]) - _f1(C[y]), 4), ci=pct(boot[k])) for k, (x, y) in pairs.items()},
               chains=chains, primary=primary,
               primary_interval_above_zero=bool(np.percentile(boot[primary], 2.5) > 0))
    json.dump(res, open(out + ".json", "w"), indent=1)
    return res


# ------------------------------------------------------------------ frozen encoding of fresh test answers (plan 14.2)
FROZEN_BATCH = 25


def fresh_answers(lo=200, hi=400):
    """test answers lo..hi-1 in the seed-1 order of step F (run 2 took the first 200)."""
    from induce.data import load_builder, splits
    df = load_builder()
    sp = splits(df)
    t = df[(sp.loc[df.aid] == "test").to_numpy()].reset_index(drop=True)
    order = t.aid.to_numpy()[np.random.default_rng(1).permutation(len(t))].tolist()
    assert order[:200] == Run(2).load().state["order"], "order differs from step F's run 2"
    return t.set_index("aid").loc[order[lo:hi]].text


def dev_answers(lo=0, hi=300, base=4):
    """Answers lo..hi-1 continuing run `base`'s own order (its split and seed), for frozen encodings beyond the run
    (plan 16: inflation dev; plan 18: ANES test 2,001-2,200). The prefix must match the run's order."""
    from induce.data import load_builder, splits
    st = Run(base).load().state
    df = load_builder()
    sp = splits(df)
    d = df[(sp.loc[df.aid] == st.get("split", "dev")).to_numpy()].reset_index(drop=True)
    order = d.aid.to_numpy()[np.random.default_rng(st["order_seed"]).permutation(len(d))].tolist()
    assert order[:len(st["order"])] == st["order"], "order differs from the base run"
    return d.set_index("aid").loc[order[lo:hi]].text


def _frozen_meta(run, tag=""):
    return os.path.join(run.dir, f"stepf_frozen{tag}.json")


def frozen_requests(run, out, tag="", window=(200, 400), split="test"):
    from .prompts import REENCODE, REENCODE_V3
    from .build import _vocab_text, rel_text
    assert not os.path.exists(_frozen_meta(run, tag)), "frozen meta exists; use another --tag"
    txt = fresh_answers(*window) if split == "test" else dev_answers(*window)
    keys = list(dict.fromkeys(norm_text(t) for t in txt))
    first = {}
    for t in txt:
        first.setdefault(norm_text(t), t)
    sc = run.schema
    fac = "\n".join(f"- {f['id']} ({f['cardinality']}): {f['name']}. {f['captures']} Test: {f['distinct_test']}" for f in sc["facets"])
    rel = rel_text(sc)
    P = REENCODE_V3 if run.state.get("schema_version") == "v3" else REENCODE
    vocab, batches, paths = _vocab_text(run), {}, []
    for b, i in enumerate(range(0, len(keys), FROZEN_BATCH)):
        local = {f"A{j + 1}": k for j, k in enumerate(keys[i:i + FROZEN_BATCH])}
        n = f"frozen{tag}_r{run.state['run']}_{b + 1:03d}"
        p = os.path.join(out, n + ".txt")
        open(p, "w").write(P.format(q=Q, intent=sc["intent"], statement_rule=sc["statement_rule"], facets=fac,
                                           relations=rel, vocab=vocab,
                                           answers="\n".join(f"{l}: {json.dumps(first[k], ensure_ascii=False)}" for l, k in local.items())))
        batches[n], paths = local, paths + [p]
    json.dump(dict(aids=list(txt.index), keys=[norm_text(t) for t in txt], batches=batches, enc={}, links={},
                   window=list(window)), open(_frozen_meta(run, tag), "w"))
    return paths


def frozen_apply(run, replies, tag=""):
    from .review import _by_label
    from .build import links_of
    m = json.load(open(_frozen_meta(run, tag)))
    m.setdefault("links", {})
    for r in replies:
        local = m["batches"][os.path.basename(r).split("_reply")[0]]
        try:
            whole = parse_reply(open(r).read())
        except Exception:
            whole = {}
        data, raw_links = whole.get("answers") or {}, whole.get("links") or {}
        for l, k in local.items():
            x = data.get(l)
            if x is None:
                continue
            if x == UNCODABLE or (isinstance(x, list) and x and x[0] == UNCODABLE):
                m["enc"][k] = UNCODABLE
                continue
            enc, pos = [], {}
            for si, st in enumerate(x if isinstance(x, list) else [x]):
                if isinstance(st, dict):
                    v = {}
                    for f, t in st.items():
                        if f in run.cbs and isinstance(t, str):
                            res = run.cbs[f].resolve(t.partition(":")[2] if ":" in t else t) or _by_label(run.cbs[f], t)
                            if res:
                                v[f] = res
                    if v:
                        enc.append(v)
                        pos[si + 1] = len(enc)
            m["enc"][k] = enc or UNCODABLE
            rl = [dict(x, **{"from": pos.get(_int(x.get("from"))), "to": pos.get(_int(x.get("to")))})
                  for x in (raw_links.get(l) or []) if isinstance(x, dict)]
            m["links"][k] = links_of(run, m["enc"][k], [x for x in rl if x["from"] and x["to"]])
    json.dump(m, open(_frozen_meta(run, tag), "w"))
    miss = [k for k in set(m["keys"]) if k not in m["enc"]]
    print(f"run {run.state['run']}: {len(set(m['keys'])) - len(miss)} of {len(set(m['keys']))} fresh texts encoded")
    return miss


def _int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def frozen_encs(run, tag=""):
    m = json.load(open(_frozen_meta(run, tag)))
    return {a: m["enc"].get(k, UNCODABLE) for a, k in zip(m["aids"], m["keys"])}


def frozen_links(run, tag=""):
    m = json.load(open(_frozen_meta(run, tag)))
    return {a: m.get("links", {}).get(k, []) for a, k in zip(m["aids"], m["keys"])}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["request", "score", "frozen-requests", "frozen-apply", "compare", "compare2"])
    ap.add_argument("run", type=int)
    ap.add_argument("rest", nargs="*")
    ap.add_argument("--out")
    ap.add_argument("--frozen", action="store_true", help="score: the frozen encoding of fresh test answers 201-400")
    ap.add_argument("--tag", default="", help="frozen encoding set (plan 15: _h9c)")
    ap.add_argument("--window", type=int, nargs=2, default=[200, 400], help="fresh test answers lo hi")
    ap.add_argument("--split", default="test", choices=["test", "dev"], help="frozen-requests: answer source")
    a = ap.parse_args(argv)
    if a.cmd == "compare2":      # compare2 RUN_A A1 A2 RUN_C C1 C2 --tag T --out STEM
        compare2(dict(A=(Run(a.run).load(), a.rest[0], a.rest[1]), C=(Run(int(a.rest[2])).load(), a.rest[3], a.rest[4])),
                 a.out, a.tag)
        return
    if a.cmd == "compare":       # compare RUN_A ALIGN_A RUN_B ALIGN_B --out STEM
        compare(Run(a.run).load(), a.rest[0], Run(int(a.rest[1])).load(), a.rest[2], a.out)
        return
    run = Run(a.run).load()
    if a.cmd == "request":
        print(request(run, a.rest[0], a.rest[1]))
    elif a.cmd == "frozen-requests":
        print("\n".join(frozen_requests(run, a.rest[0], a.tag, tuple(a.window), a.split)))
    elif a.cmd == "frozen-apply":
        frozen_apply(run, a.rest, a.tag)
    else:
        score(run, a.rest, a.out, a.frozen)


if __name__ == "__main__":
    main()
