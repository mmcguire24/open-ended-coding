"""Scoring induced H8 codebooks against hidden human codes (plan section 7).

This and data.py are the only induce modules allowed to read reference codes (tests/test_data.py).

    INDUCE_DATASET=nhs python -m induce.score --run 1 --split dev --out docs/results/H8_nhs_dev1500_vs_v6

`--split dev` is EXPLORATORY: the term-to-category matches are chosen on the same answers they are
scored on, so the scores are optimistic. The pre-stated outcome fixes the matching on `map` and scores
on `test` (not tagged yet). A permutation null (induced tags shuffled across answers, same matching
procedure) shows how much of the score the in-sample matching alone could produce.

Multi-label (NHS): an answer is "in" a reference label if the labeller ticked it; it is "in" an induced
term or subtree if any of its 1-3 tags is that term or one of its descendants.
"""
import argparse, ast, json, os
from collections import Counter
import numpy as np

from .data import CACHE, DATASET, ROOT, load_reference, splits

# Final-framework grouping (pxtextmining params.major_cat_dict, a later version than the v6 labels).
# v6 labels whose names the final framework merged are mapped by name; this is an assumption, listed here.
V6_MERGED = {
    "Number & deployment of staff": "Staffing levels & responsiveness",
    "Staff responsiveness": "Staffing levels & responsiveness",
    "Staff continuity": "Continuity of care",
    "Referals & continuity of care": "Continuity of care",
    "Environment & Facilities": "Environment, facilities & equipment",
    "Provision of medical equipment": "Environment, facilities & equipment",
}
F1_RECOVERED = 0.5


def major_map():
    src = open(os.path.join(ROOT, "data", "raw", "px", "repo", "pxtextmining", "params.py")).read()
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "major_cat_dict":
            d = ast.literal_eval(n.value)
    minor_to_major = {m: k for k, v in d.items() for m in v}
    return {lab: minor_to_major.get(V6_MERGED.get(lab, lab)) for lab in list(minor_to_major) + list(V6_MERGED)}


def f1(pred, y):
    tp = float((pred & y).sum())
    if tp == 0:
        return 0.0, 0.0, 0.0
    p, r = tp / pred.sum(), tp / y.sum()
    return 2 * p * r / (p + r), p, r


def best_matches(P, Y, pnames, ynames):
    """For each reference column: the predictor column with the highest F1."""
    out = []
    for j, yn in enumerate(ynames):
        y = Y[:, j]
        if y.sum() == 0:
            continue
        scores = [f1(P[:, i], y) for i in range(P.shape[1])]
        i = int(np.argmax([s[0] for s in scores]))
        out.append(dict(reference=yn, n=int(y.sum()), best=pnames[i], f1=round(scores[i][0], 3),
                        precision=round(scores[i][1], 3), recall=round(scores[i][2], 3)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--split", default="dev")
    ap.add_argument("--out", required=True)
    ap.add_argument("--perm", type=int, default=20)
    a = ap.parse_args()
    if DATASET != "nhs":
        raise SystemExit("only the multi-label NHS reference is implemented so far")
    rdir = os.path.join(CACHE, f"run_{a.run}")
    tags = json.load(open(os.path.join(rdir, "tags.json")))["tags"]
    cb = json.load(open(os.path.join(rdir, "codebook.json")))
    terms = {k: t for k, t in cb["terms"].items() if t["status"] in ("active", "provisional") and k != "ROOT"}
    ref = load_reference()
    sp = splits()
    ref = ref[ref.aid.map(sp).eq(a.split) & ref.aid.isin(tags)].reset_index(drop=True)
    aids = ref.aid.tolist()
    labels = [c for c in ref.columns if c not in ("aid", "sentiment")]
    Y = ref[labels].to_numpy().astype(bool)

    # induced predictors: every live term alone, and every term with children as a subtree
    def desc(t):
        kids = [k for k, x in terms.items() if x["parent"] == t]
        return [t] + [d for k in kids for d in desc(k)]
    preds = {f"{k} {terms[k]['label']}": {k} for k in terms}
    for k in terms:
        d = desc(k)
        if len(d) > 1:
            preds[f"{k}+ {terms[k]['label']} (subtree)"] = set(d)
    preds["UNCODABLE"] = {"UNCODABLE"}
    pnames = list(preds)
    T = [set(tags[x]["terms"]) for x in aids]

    def pmatrix(T):
        return np.array([[bool(t & preds[p]) for p in pnames] for t in T])
    P = pmatrix(T)

    # reference: 50 v6 labels, and final-framework categories where a mapping exists
    mm = major_map()
    majors = sorted({m for m in mm.values() if m})
    YM = np.array([[any(Y[i, j] for j, l in enumerate(labels) if mm.get(l) == M) for M in majors] for i in range(len(aids))])
    unmapped = [l for l in labels if not mm.get(l)]

    def summary(P):
        lab = best_matches(P, Y, pnames, labels)
        maj = best_matches(P, YM, pnames, majors)
        rec = lambda rows, lo=0, hi=1e9: [r for r in rows if lo <= r["n"] < hi]
        share = lambda rows: (sum(r["f1"] >= F1_RECOVERED for r in rows), len(rows))
        n = len(aids)
        return lab, maj, dict(labels_all=share(lab), labels_ge1pct=share(rec(lab, 0.01 * n)), labels_lt1pct=share(rec(lab, 0, 0.01 * n)),
                              majors=share(maj), mean_f1_labels=round(float(np.mean([r["f1"] for r in lab])), 3),
                              mean_f1_majors=round(float(np.mean([r["f1"] for r in maj])), 3))
    lab, maj, S = summary(P)

    # permutation null: same matching procedure, induced tag sets shuffled across answers
    rng = np.random.default_rng(0)
    null = []
    for _ in range(a.perm):
        idx = rng.permutation(len(T))
        null.append(summary(P[idx])[2])
    nullS = {k: (round(float(np.mean([s[k][0] if isinstance(s[k], tuple) else s[k] for s in null])), 2))
             for k in S}

    # AMI (pre-stated secondary form): induced primary tag vs first-listed reference label
    from sklearn.metrics import adjusted_mutual_info_score as ami
    prim = [tags[x]["terms"][0] for x in aids]
    top = []
    for t in prim:
        while t in terms and terms[t]["parent"] != "ROOT":
            t = terms[t]["parent"]
        top.append(t)
    first = [labels[int(np.argmax(r))] if r.any() else "none" for r in Y]
    first_major = [mm.get(l) or "unmapped" for l in first]
    A = dict(primary_vs_first_label=round(ami(first, prim), 3), toplevel_vs_first_label=round(ami(first, top), 3),
             toplevel_vs_first_major=round(ami(first_major, top), 3))

    # induced term -> its best reference label (what each induced theme corresponds to)
    per_term = []
    for i, p in enumerate(pnames):
        if p.endswith("(subtree)") or P[:, i].sum() == 0:
            continue
        sc = [f1(P[:, i], Y[:, j]) for j in range(len(labels))]
        j = int(np.argmax([s[0] for s in sc]))
        per_term.append(dict(term=p, n=int(P[:, i].sum()), best_reference=labels[j], f1=round(sc[j][0], 3),
                             precision=round(sc[j][1], 3), recall=round(sc[j][2], 3)))

    out = dict(dataset=DATASET, run=a.run, split=a.split, answers=len(aids), exploratory=a.split != "test",
               note=__doc__.split("Multi-label")[0].strip(), f1_recovered=F1_RECOVERED,
               reference_labels=len(labels), labels_with_cases=len(lab), majors=majors, unmapped_labels=unmapped,
               v6_merged_assumption=V6_MERGED, summary=S, permutation_null_mean=nullS, permutations=a.perm, ami=A,
               labels=sorted(lab, key=lambda r: -r["n"]), majors_detail=sorted(maj, key=lambda r: -r["n"]),
               induced_terms=sorted(per_term, key=lambda r: -r["n"]),
               reference_label_counts={l: int(Y[:, j].sum()) for j, l in enumerate(labels)},
               labels_per_answer=dict(Counter(int(x) for x in Y.sum(1))))
    json.dump(out, open(a.out + ".json", "w"), indent=1, ensure_ascii=False, default=lambda o: o.item())
    print(json.dumps(dict(summary=S, null=nullS, ami=A), indent=1, default=lambda o: o.item()))


if __name__ == "__main__":
    main()
