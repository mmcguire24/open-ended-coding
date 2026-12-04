"""Where does a facet's disagreement come from? (analysis of 2026-12-04, item 3, option 1; no model calls)

Reads every reliability_pairs*.json (two codings of the same answers, frozen vocabulary) and splits each facet's
disagreement into
  - presence: one coding fills the facet, the other leaves it empty;
  - value:    both fill it, with different value sets: either one adds a value the other lacks (extra_value)
              or they choose different values (swapped_value).
Reports nominal alpha on presence (filled / empty), MASI alpha on the answers where both fill the facet, and the
most frequent confused value pairs. Intervals: 95 % percentile bootstrap over answers (1,000 resamples).

    python -m qgraph.alphadiag --out docs/results/H9_alpha_diagnosis
"""
import argparse, glob, json, os
from collections import Counter
import numpy as np
from induce.data import ROOT
from .review import kalpha, masi

B = 1000
nominal = lambda a, b: 0.0 if a == b else 1.0


def _labels(run_dir):
    st = json.load(open(os.path.join(run_dir, "state.json")))
    return {f: {k: t["label"] for k, t in cb["terms"].items()} for f, cb in st["codebooks"].items()}


def _alpha(units, dist):
    try:
        a = kalpha(units, dist)
        return None if a is None or np.isnan(a) else float(a)
    except ZeroDivisionError:
        return None


def _ci(units, dist, rng):
    if len(units) < 5:
        return None
    vals = [_alpha([units[i] for i in rng.integers(0, len(units), len(units))], dist) for _ in range(B)]
    vals = [v for v in vals if v is not None]
    return [round(float(np.percentile(vals, 2.5)), 3), round(float(np.percentile(vals, 97.5)), 3)] if vals else None


def diagnose(path, rng):
    pairs = json.load(open(path))
    lab = _labels(os.path.dirname(os.path.dirname(path)))
    out = {}
    for f, ps in pairs.items():
        ps = [(frozenset(a), frozenset(b)) for a, b in ps]
        n = len(ps)
        diff = [(a, b) for a, b in ps if a != b]
        pres = [(a, b) for a, b in diff if bool(a) != bool(b)]
        both = [(a, b) for a, b in ps if a and b]
        pu = [[bool(a), bool(b)] for a, b in ps]
        bu = [[a, b] for a, b in both]
        conf = Counter()
        for a, b in both:
            if a != b:
                for x in a - b:
                    for y in b - a:
                        conf[tuple(sorted((lab[f].get(x, x), lab[f].get(y, y))))] += 1
        out[f] = dict(answers=n, filled_share=round(np.mean([bool(a) or bool(b) for a, b in ps]), 3),
                      alpha_all=round(_alpha([list(p) for p in ps], masi) or 0, 3),
                      disagreements=len(diff), presence=len(pres),
                      extra_value=sum(1 for a, b in diff if a and b and (a < b or b < a)),
                      swapped_value=sum(1 for a, b in diff if a and b and not (a < b or b < a)),
                      presence_share=round(len(pres) / len(diff), 3) if diff else None,
                      presence_alpha=_alpha(pu, nominal), presence_alpha_ci=_ci(pu, nominal, rng),
                      both_filled=len(both), value_alpha=_alpha(bu, masi), value_alpha_ci=_ci(bu, masi, rng),
                      value_exact=round(np.mean([a == b for a, b in both]), 3) if both else None,
                      top_confusions=[dict(pair=list(k), n=v) for k, v in conf.most_common(5)])
        for k in ("presence_alpha", "value_alpha"):
            out[f][k] = None if out[f][k] is None else round(out[f][k], 3)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    rng = np.random.default_rng(20261204)
    res = {}
    for p in sorted(glob.glob(os.path.join(ROOT, "data", "raw", "induce_*", "qgraph", "run_*", "review", "reliability_pairs*.json"))):
        key = os.path.relpath(p, os.path.join(ROOT, "data", "raw")).replace("/qgraph/", " ").replace("/review/reliability_pairs", " ").replace(".json", "")
        res[key] = diagnose(p, rng)
    json.dump(res, open(a.out + ".json", "w"), indent=1, ensure_ascii=False)
    for k, v in res.items():
        for f, d in v.items():
            print(f"{k:38} {f:22} n={d['answers']:3} a={d['alpha_all']:.2f} dis={d['disagreements']:3} "
                  f"pres/extra/swap={d['presence']}/{d['extra_value']}/{d['swapped_value']} presA={d['presence_alpha']} {d['presence_alpha_ci']} "
                  f"valA={d['value_alpha']} {d['value_alpha_ci']} (both={d['both_filled']})")


if __name__ == "__main__":
    main()
