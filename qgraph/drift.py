"""Plan 10.5, completion to 2,000 (descriptive): does the later part of the run change the per-party picture?

For each party and each value, the share of answers using it in the first SPLIT answers of the run's order against
the rest. Fisher exact test per (party, value) with at least MIN_K uses in all, Benjamini-Hochberg at q = 0.1.
A value first added in the later part has share 0 before it existed, so such values are marked `added_late`:
their difference partly reflects vocabulary growth, not a change in what people said.

    INDUCE_DATASET=anes python -m qgraph.drift --run 4 --split 1301 --out docs/results/H9_anes_drift2000
"""
import argparse, json
from scipy.stats import fisher_exact
from .build import Run, graph
from .heldout import bh
from .scale import PARTIES, features

MIN_K = 5


def drift(run, split):
    early = set(run.state["order"][:split])
    rows = features(run)
    first_seen = {}
    # position at which each value is first used, along the run's order
    pos = {a: i for i, a in enumerate(run.state["order"])}
    for r in sorted(rows, key=lambda r: pos[r["aid"]]):
        for f in r["feats"]:
            if "|" not in f:
                first_seen.setdefault(f, pos[r["aid"]])
    labels = {f"{n['facet']}:{n['term']}": n["label"] for n in graph(run)["nodes"]}
    out = []
    for party in PARTIES:
        pr = [r for r in rows if r["party"] == party]
        e = [r for r in pr if r["aid"] in early]
        l = [r for r in pr if r["aid"] not in early]
        vals = sorted({f for r in pr for f in r["feats"] if "|" not in f})
        for v in vals:
            ke, kl = sum(v in r["feats"] for r in e), sum(v in r["feats"] for r in l)
            if ke + kl < MIN_K:
                continue
            p = fisher_exact([[ke, len(e) - ke], [kl, len(l) - kl]])[1]
            out.append(dict(party=party, value=v, label=labels.get(v, v),
                            early=f"{ke}/{len(e)}", late=f"{kl}/{len(l)}", share_early=round(ke / len(e), 4),
                            share_late=round(kl / len(l), 4), p=p, added_late=first_seen.get(v, 0) >= split))
    rej = bh([d["p"] for d in out], 0.1)
    for d, r in zip(out, rej):
        d["bh_q10"] = bool(r)
    return dict(split=split, n_early=len([r for r in rows if r["aid"] in early]), n_late=len([r for r in rows if r["aid"] not in early]),
                tested=len(out), passing=sum(d["bh_q10"] for d in out),
                passing_not_added_late=sum(d["bh_q10"] and not d["added_late"] for d in out),
                rows=sorted(out, key=lambda d: d["p"]))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=int, required=True)
    ap.add_argument("--split", type=int, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    r = drift(Run(a.run).load(), a.split)
    json.dump(r, open(a.out + ".json", "w"), indent=1, ensure_ascii=False)
    print({k: r[k] for k in ("n_early", "n_late", "tested", "passing", "passing_not_added_late")})
    for d in r["rows"][:15]:
        print(f"{d['party'][:3]} {d['label'][:45]:45} {d['share_early']:.3f} {d['share_late']:.3f} p={d['p']:.1e} {'BH' if d['bh_q10'] else ''} {'late' if d['added_late'] else ''}")


if __name__ == "__main__":
    main()
