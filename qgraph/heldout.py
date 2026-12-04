"""Step E outcomes (docs/plan_question_graph.md section 10.4): question-only schema (run A) vs revised (run B),
the same held-out answers.

    INDUCE_DATASET=anes python -m qgraph.heldout --a 2 --b 3 --out docs/results/H9_anes_heldout200
"""
import argparse, json, math, os
from collections import defaultdict

import numpy as np
from scipy.stats import binomtest, fisher_exact

from .build import Run, UNCODABLE, _dev
from induce.data import DATASET
from .review import _review_dir, _sets, kalpha, masi

Z = 1.959963984540054


def wilson(k, n, z=Z):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (c - h, c + h)


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p-value from the discordant counts b (A yes, B no) and c (A no, B yes)."""
    return 1.0 if b + c == 0 else float(binomtest(b, b + c, 0.5).pvalue)


def newcombe_paired(a, b, c, d, z=Z):
    """95 % interval for the difference of paired proportions p1 - p2 (Newcombe 1998, method 10).
    a: both yes, b: first yes only, c: second yes only, d: both no."""
    n = a + b + c + d
    p1, p2 = (a + b) / n, (a + c) / n
    l1, u1 = wilson(a + b, n, z)
    l2, u2 = wilson(a + c, n, z)
    num = (a + b) * (c + d) * (a + c) * (b + d)
    phi = 0.0 if num == 0 else (a * d - b * c) / math.sqrt(num)
    dd = p1 - p2
    lo = dd - math.sqrt(max(0.0, (p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2))
    hi = dd + math.sqrt(max(0.0, (u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2))
    return dd, lo, hi


def bh(pvals, q=0.1):
    """Benjamini-Hochberg: returns a list of booleans (rejected at FDR q)."""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    k = max([r + 1 for r, i in enumerate(order) if pvals[i] <= q * (r + 1) / m], default=0)
    rej = [False] * m
    for r, i in enumerate(order):
        rej[i] = r < k
    return rej


def _stats(run):
    st = run.state
    enc = st["enc"]
    n = len(enc)
    unc = sum(e == UNCODABLE for e in enc.values())
    stm = sum(len(e) for e in enc.values() if e != UNCODABLE)
    added = 0
    for name in os.listdir(run.rsp_dir):
        if name.endswith("_events.json"):
            added += sum(e.get("event") == "added" for e in json.load(open(os.path.join(run.rsp_dir, name))))
    return dict(answers=n, uncodable=unc, uncodable_rate=round(unc / n, 3), statements_per_answer=round(stm / n, 2),
                values_added=added, values_added_per_100=round(100 * added / n, 1))


def _alpha_boot(run, B=2000, seed=0):
    """Bootstrap (over answers) 95 % interval for the per-facet alpha of the re-encoding check."""
    rd = _review_dir(run)
    pairs = json.load(open(os.path.join(rd, "reliability_pairs.json")))
    rng = np.random.default_rng(seed)
    out = {}
    for f, units in pairs.items():
        units = [[frozenset(u[0]), frozenset(u[1])] for u in units]
        point = kalpha(units, masi)
        bs = [kalpha([units[i] for i in rng.integers(0, len(units), len(units))], masi) for _ in range(B)]
        bs = [x for x in bs if not math.isnan(x)]
        out[f] = dict(alpha=round(point, 3), ci=[round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)])
    return out


def contrasts(run, q=0.1):
    """Descriptive party contrasts on run B: share of respondents using each value, Republican vs Democratic Party."""
    enc = run.state["enc"]
    party = {a: ("Republican" if a.endswith("_rep") else "Democratic") for a in enc}
    n = {p: sum(v == p for v in party.values()) for p in ("Republican", "Democratic")}
    use = defaultdict(lambda: {"Republican": set(), "Democratic": set()})
    for a, e in enc.items():
        if e == UNCODABLE:
            continue
        for s in e:
            for f, t in s.items():
                r = run.cbs[f].resolve(t)
                if r:
                    use[(f, run.cbs[f].terms[r]["label"])][party[a]].add(a)
    rows = []
    for (f, lab), d in use.items():
        kr, kd = len(d["Republican"]), len(d["Democratic"])
        if kr + kd < 5:
            continue
        p = fisher_exact([[kr, n["Republican"] - kr], [kd, n["Democratic"] - kd]])[1]
        rows.append(dict(facet=f, value=lab, republican=kr, democratic=kd,
                         rep_share=round(kr / n["Republican"], 3), dem_share=round(kd / n["Democratic"], 3), p=float(p)))
    rej = bh([r["p"] for r in rows], q)
    for r, x in zip(rows, rej):
        r["bh_reject"] = x
    return dict(n=n, q=q, rows=sorted(rows, key=lambda r: r["p"]))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", type=int, required=True)
    ap.add_argument("--b", type=int, required=True)
    ap.add_argument("--out", required=True)
    x = ap.parse_args(argv)
    A, B = Run(x.a).load(), Run(x.b).load()
    assert A.state["order"] == B.state["order"], "runs must encode the same answers"
    ma = json.load(open(os.path.join(_review_dir(A), "missing.json")))["per_answer"]
    mb = json.load(open(os.path.join(_review_dir(B), "missing.json")))["per_answer"]
    ids = sorted(set(ma) & set(mb))
    ya, yb = [bool(ma[i]) for i in ids], [bool(mb[i]) for i in ids]
    a_ = sum(p and q for p, q in zip(ya, yb)); b_ = sum(p and not q for p, q in zip(ya, yb))
    c_ = sum(q and not p for p, q in zip(ya, yb)); d_ = len(ids) - a_ - b_ - c_
    dd, lo, hi = newcombe_paired(a_, b_, c_, d_)
    n = len(ids)
    primary = dict(answers=n,
                   question_only=dict(missed=sum(ya), rate=round(sum(ya) / n, 3), ci=[round(v, 3) for v in wilson(sum(ya), n)]),
                   revised=dict(missed=sum(yb), rate=round(sum(yb) / n, 3), ci=[round(v, 3) for v in wilson(sum(yb), n)]),
                   paired_table=dict(both=a_, question_only_only=b_, revised_only=c_, neither=d_),
                   difference_revised_minus_question_only=dict(estimate=round(-dd, 3), ci=[round(-hi, 3), round(-lo, 3)]),
                   mcnemar_exact_p=mcnemar_exact(b_, c_))
    out = dict(plan="docs/plan_question_graph.md section " + ("11" if DATASET == "anes_mip" else "10.4"), split=A.state["split"], runs=dict(question_only=x.a, revised=x.b),
               primary=primary,
               secondary=dict(question_only=dict(**_stats(A), alpha=_alpha_boot(A)),
                              revised=dict(**_stats(B), alpha=_alpha_boot(B))),
               recurring_missing=dict(question_only=json.load(open(os.path.join(_review_dir(A), "missing.json")))["recurring"],
                                      revised=json.load(open(os.path.join(_review_dir(B), "missing.json")))["recurring"]),
               party_contrasts_revised=contrasts(B) if DATASET == "anes" else None)   # only ANES dislikes name a party
    json.dump(out, open(x.out + ".json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps(dict(primary=primary, secondary=out["secondary"]), indent=1))


if __name__ == "__main__":
    main()
