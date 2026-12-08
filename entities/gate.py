"""E5 gate: Krippendorff alpha (MASI) over per-answer QID sets, run A (e1_dev) vs run B (e1_gate), 1,000 dev answers."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from qgraph.review import kalpha, masi
from entities.data import OUT
from entities.link import key

def qsets(run, aids, kind=None):
    m = json.load(open(os.path.join(OUT, run, "mentions.json"))); l = json.load(open(os.path.join(OUT, run, "links.json")))
    return {a: frozenset(l[key(n)] for n, k in m[a] if l.get(key(n), "NIL") != "NIL" and (kind is None or k == kind)) for a in aids}

def alpha(A, B, aids):
    return kalpha([[A[a], B[a]] for a in aids], masi)

def boot(A, B, aids, n=1000, seed=1):
    r = np.random.default_rng(seed); aids = list(aids)
    v = [alpha(A, B, [aids[i] for i in r.integers(0, len(aids), len(aids))]) for _ in range(n)]
    return [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))]

if __name__ == "__main__":
    aids = [l.strip() for l in open(os.path.join(OUT, "aids_gate.txt"))]
    A, B = qsets("e1_dev", aids), qsets("e1_gate", aids)
    res = {"n_answers": len(aids), "alpha": alpha(A, B, aids), "ci": boot(A, B, aids),
           "answers_with_entity_A": sum(bool(A[a]) for a in aids), "answers_with_entity_B": sum(bool(B[a]) for a in aids),
           "exact_set_agreement": float(np.mean([A[a] == B[a] for a in aids]))}
    nz = [a for a in aids if A[a] or B[a]]
    res["alpha_nonempty_units"] = alpha(A, B, nz); res["n_nonempty_units"] = len(nz)
    res["by_kind"] = {}
    for k in ("person", "organisation", "law_or_policy", "event", "media", "place", "other_named"):
        a2, b2 = qsets("e1_dev", aids, k), qsets("e1_gate", aids, k)
        if sum(bool(a2[a]) or bool(b2[a]) for a in aids) >= 5:
            res["by_kind"][k] = {"alpha": alpha(a2, b2, aids), "units_with_any": sum(bool(a2[a]) or bool(b2[a]) for a in aids)}
    res["pass"] = res["alpha"] >= 0.80
    json.dump(res, open(os.path.join(OUT, "gate.json"), "w"), indent=1); print(json.dumps(res, indent=1))
