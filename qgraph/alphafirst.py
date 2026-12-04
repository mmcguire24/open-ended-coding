"""Alpha on the first value only (analysis 2026-12-04, item 3; follows H9_alpha_diagnosis). No model calls.

Rebuilds both codings of a finished re-encode check with their value order intact: coding 1 from the run's state,
coding 2 from the saved re-encode replies (the reliability_pairs file keeps only sorted sets). For each facet:
  - all:   MASI alpha on full value sets (must reproduce the reported alpha, which checks the replies match);
  - first: nominal alpha on the first value (the value in the first statement that fills the facet), "" if empty;
  - filled-first: nominal alpha on the first value, only where both codings fill the facet.
95 % percentile bootstrap over answers, 1,000 resamples.

    INDUCE_DATASET=anes python -m qgraph.alphafirst RUN TAG REPLY_DIR
"""
import glob, json, os, sys
import numpy as np
from induce.data import DATASET, norm_text
from .build import UNCODABLE, Run, _dev, parse_reply
from .review import _by_label, _review_dir, _sets, kalpha, masi

nominal = lambda a, b: 0.0 if a == b else 1.0
B = 1000


def _parse(run, x):
    if x is None:
        return None
    if x == UNCODABLE or (isinstance(x, list) and x and x[0] == UNCODABLE):
        return UNCODABLE
    enc = []
    for s in x if isinstance(x, list) else [x]:
        if isinstance(s, dict):
            v = {}
            for f, t in s.items():
                if f in run.cbs and isinstance(t, str):
                    r = run.cbs[f].resolve(t.partition(":")[2] if ":" in t else t) or _by_label(run.cbs[f], t)
                    if r:
                        v[f] = r
            if v:
                enc.append(v)
    return enc or UNCODABLE


def _first(run, enc, f):
    if enc == UNCODABLE:
        return ""
    return next((run.cbs[f].resolve(s[f]) for s in enc if f in s and run.cbs[f].resolve(s[f])), "")


def _ci(units, dist, rng):
    v = []
    for _ in range(B):
        a = kalpha([units[i] for i in rng.integers(0, len(units), len(units))], dist)
        if a is not None and not np.isnan(a):
            v.append(a)
    return [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]


def main():
    n, tag, rdir = int(sys.argv[1]), sys.argv[2] if sys.argv[2] != "-" else "", sys.argv[3]
    run = Run(n).load()
    meta = json.load(open(os.path.join(_review_dir(run), f"reencode_meta{tag}.json")))
    reported = json.load(open(os.path.join(_review_dir(run), f"reliability{tag}.json")))["alpha"]
    replies = sorted(glob.glob(os.path.join(rdir, "reencode_*reply*.json")))
    second = {}
    for local, path in zip(meta["batches"], replies):
        data = parse_reply(open(path).read()).get("answers") or {}
        for l, k in local.items():
            e = _parse(run, data.get(l))
            if e is not None:
                second[k] = e
    text = dict(zip(*[_dev()[c] for c in ("aid", "text")]))
    pairs = [(run.state["enc"][a], second[norm_text(text[a])]) for a in meta["aids"] if norm_text(text[a]) in second]
    rng = np.random.default_rng(20261204)
    out = {}
    for f in run.cbs:
        full = [[frozenset(_sets(run, x)[f]), frozenset(_sets(run, y)[f])] for x, y in pairs]
        first = [[_first(run, x, f), _first(run, y, f)] for x, y in pairs]
        ff = [u for u in first if u[0] and u[1]]
        a_all, a_first = kalpha(full, masi), kalpha(first, nominal)
        a_ff = kalpha(ff, nominal) if len(ff) >= 5 else None
        out[f] = dict(answers=len(pairs), reported=reported.get(f), all=round(a_all, 3), first=round(a_first, 3),
                      first_ci=_ci(first, nominal, rng), both_filled=len(ff),
                      filled_first=None if a_ff is None else round(a_ff, 3),
                      filled_first_ci=_ci(ff, nominal, rng) if a_ff is not None else None,
                      multi_value_answers=sum(len(u[0]) > 1 or len(u[1]) > 1 for u in full))
    print(json.dumps({f"{DATASET} run_{n}{tag}": out}))


if __name__ == "__main__":
    main()
