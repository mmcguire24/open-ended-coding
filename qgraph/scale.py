"""Plan 10.5 outputs (descriptive): per-party shares of values and relation edges with respondent-bootstrap
intervals, and exploratory Republican-vs-Democratic contrasts.

A share is (answers about that party whose coding uses the value or edge) / (answers about that party). Each
respondent gives at most one answer per party. The bootstrap resamples respondents, so a respondent's two answers
stay together.

    INDUCE_DATASET=anes python -m qgraph.scale --run 4 --out docs/results/H9_anes_scale2000
"""
import argparse, json, os
from collections import defaultdict
import numpy as np
from scipy.stats import fisher_exact
from .build import UNCODABLE, Run, _dev, graph
from .heldout import bh

PARTIES = ("Republican Party", "Democratic Party")
MIN_K = 5            # contrasts only for features used by at least 5 answers, as in step E


def features(run):
    """Per answer: party, respondent, and the set of value ids and edge ids its coding uses (as graph() counts)."""
    resp = dict(zip(*[_dev()[c] for c in ("aid", "respondent")]))
    rels = run.schema.get("relations", [])
    rows = []
    for a, enc in run.state["enc"].items():
        feats = set()
        if enc != UNCODABLE:
            for stt in enc:
                v = {f: run.cbs[f].resolve(t) for f, t in stt.items()}
                v = {f: t for f, t in v.items() if t}
                feats |= {f"{f}:{t}" for f, t in v.items()}
                feats |= {f"{r['id']}|{r['from']}:{v[r['from']]}|{r['to']}:{v[r['to']]}" for r in rels
                          if r["from"] in v and r["to"] in v}
        rows.append(dict(aid=a, resp=resp[a], party=PARTIES[0] if a.endswith("_rep") else PARTIES[1],
                         uncodable=enc == UNCODABLE, feats=feats))
    return rows


def shares(rows, B=2000, seed=20261204):
    feats = sorted({x for r in rows for x in r["feats"]})
    fi = {x: i for i, x in enumerate(feats)}
    resps = sorted({r["resp"] for r in rows})
    ri = {x: i for i, x in enumerate(resps)}
    # per respondent and party: answers (0/1) and feature use (0/1)
    N = np.zeros((len(resps), 2)); K = np.zeros((len(resps), 2, len(feats)))
    for r in rows:
        p = PARTIES.index(r["party"])
        N[ri[r["resp"]], p] += 1
        for x in r["feats"]:
            K[ri[r["resp"]], p, fi[x]] = 1
    rng = np.random.default_rng(seed)
    boot = np.empty((B, 2, len(feats)))
    for b in range(B):
        i = rng.integers(0, len(resps), len(resps))
        with np.errstate(invalid="ignore", divide="ignore"):      # a resample with no answers about a party
            boot[b] = K[i].sum(0) / N[i].sum(0)[:, None]
    k, n = K.sum(0), N.sum(0)
    lo, hi = np.nanpercentile(boot, 2.5, axis=0), np.nanpercentile(boot, 97.5, axis=0)   # such resamples are skipped
    out = {}
    for x, j in fi.items():
        out[x] = {p: dict(k=int(k[q, j]), n=int(n[q]), share=round(float(k[q, j] / n[q]), 4),
                          ci=[round(float(lo[q, j]), 4), round(float(hi[q, j]), 4)]) for q, p in enumerate(PARTIES)}
    return out, dict(respondents=len(resps), answers={p: int(n[q]) for q, p in enumerate(PARTIES)})


def contrasts(sh, labels, q=0.1):
    rows = []
    for x, d in sh.items():
        a, b = d[PARTIES[0]], d[PARTIES[1]]
        if a["k"] + b["k"] < MIN_K:
            continue
        p = fisher_exact([[a["k"], a["n"] - a["k"]], [b["k"], b["n"] - b["k"]]])[1]
        rows.append(dict(id=x, label=labels.get(x, x), kind="edge" if "|" in x else "value",
                         republican=a["share"], democratic=b["share"], p=float(p)))
    for r, rej in zip(rows, bh([r["p"] for r in rows], q)):
        r["bh_reject"] = bool(rej)
    return sorted(rows, key=lambda r: r["p"])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=int, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    run = Run(a.run).load()
    rows = features(run)
    sh, meta = shares(rows)
    g = graph(run)
    labels = {f"{n['facet']}:{n['term']}": n["label"] for n in g["nodes"]}
    rel = {r["id"]: r["name"] for r in run.schema.get("relations", [])}
    for x in sh:
        if "|" in x:
            k, s, t = x.split("|")
            labels[x] = f"{labels.get(s, s)} {rel.get(k, k)} {labels.get(t, t)}"
    con = contrasts(sh, labels)
    rel_f = os.path.join(run.dir, "review", "reliability_scale.json")      # gate 3, if run
    reliability = json.load(open(rel_f))["alpha"] if os.path.exists(rel_f) else None
    res = dict(run=a.run, **meta, encoded=len(rows), uncodable=sum(r["uncodable"] for r in rows),
               bootstrap=dict(unit="respondent", resamples=2000, seed=20261204), reliability=reliability, shares=sh, labels=labels,
               contrasts=con, contrasts_note="exploratory: Fisher exact, Benjamini-Hochberg q = 0.1, features used by >= 5 answers")
    json.dump(res, open(a.out + ".json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps(dict(meta, encoded=res["encoded"], uncodable=res["uncodable"], features=len(sh),
                          tested=len(con), bh_rejected=sum(r["bh_reject"] for r in con))))
    for r in con[:15]:
        print(f"  {'*' if r['bh_reject'] else ' '} {r['kind']:5s} R {r['republican']:.3f} D {r['democratic']:.3f} p {r['p']:.1e}  {r['label']}")


if __name__ == "__main__":
    main()
