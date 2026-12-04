"""Plan 10.5, gate 2b: paired comparison of two re-encoders on the same answers.

Each pairs file holds, per facet, [run-3 code, re-encoder code] for the same answers in the same order. The
outcome is alpha(B) - alpha(A) per facet with a paired bootstrap 95 % interval over answers.

    INDUCE_DATASET=anes python -m qgraph.gate2b RUN_DIR/review/reliability_pairs.json \
        RUN_DIR/review/reliability_pairs_cli100.json --out docs/results/H9_anes_gate2b.json
"""
import argparse, json, math
import numpy as np
from .review import kalpha, masi


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("a"), ap.add_argument("b"), ap.add_argument("--out")
    ap.add_argument("--B", type=int, default=2000), ap.add_argument("--seed", type=int, default=20261204)
    x = ap.parse_args(argv)
    A, Bp = json.load(open(x.a)), json.load(open(x.b))
    rng, out = np.random.default_rng(x.seed), {}
    for f in A:
        ua = [[frozenset(p), frozenset(q)] for p, q in A[f]]
        ub = [[frozenset(p), frozenset(q)] for p, q in Bp[f]]
        assert len(ua) == len(ub) and all(p[0] == q[0] for p, q in zip(ua, ub)), f"{f}: answers not aligned"
        n = len(ua)
        uab = [[p[1], q[1]] for p, q in zip(ua, ub)]          # the two re-encoders against each other
        diffs, la, lb = [], [], []
        for _ in range(x.B):
            i = rng.integers(0, n, n)
            a_, b_ = kalpha([ua[k] for k in i], masi), kalpha([ub[k] for k in i], masi)
            if not (math.isnan(a_) or math.isnan(b_)):
                diffs.append(b_ - a_), la.append(a_), lb.append(b_)
        ci = lambda v: [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]
        a0, b0 = kalpha(ua, masi), kalpha(ub, masi)
        out[f] = dict(n=n, alpha_a=round(a0, 3), ci_a=ci(la), alpha_b=round(b0, 3), ci_b=ci(lb),
                      diff=round(b0 - a0, 3), ci_diff=ci(diffs), alpha_a_vs_b=round(kalpha(uab, masi), 3),
                      clearly_worse=bool(np.percentile(diffs, 97.5) < 0))
    res = dict(a=x.a, b=x.b, resamples=x.B, seed=x.seed, facets=out,
               stop=any(v["clearly_worse"] for v in out.values()),
               low_reliability=[f for f, v in out.items() if v["alpha_b"] < 0.667])
    if x.out:
        json.dump(res, open(x.out, "w"), indent=1)
    for f, v in out.items():
        print(f"{f:24s} A {v['alpha_a']:.3f} {v['ci_a']}  B {v['alpha_b']:.3f} {v['ci_b']}  B-A {v['diff']:+.3f} {v['ci_diff']}  A~B {v['alpha_a_vs_b']:.3f}")
    print("stop:", res["stop"], "| low reliability (B < 0.667):", res["low_reliability"])


if __name__ == "__main__":
    main()
