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

from .data import CACHE, DATASET, EVAL, ROOT, load_reference, splits, eval_splits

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


# ------------------------------------------------------------------ confirmatory BES run (plan section 12)
B_BOOT, B_SEED = 1000, 20261204


def _se_ci(point, boot):
    """Bootstrap-SE interval, point +/- 1.96 SD of the resamples. Percentile intervals are not used: resampling with
    replacement duplicates answers, which biases AMI (and to a lesser degree F1-threshold counts) upward."""
    sd = float(np.std(boot, ddof=1))
    return [round(point - 1.96 * sd, 3), round(point + 1.96 * sd, 3)]


def _method_sets(name, aids):
    """Primary tag per answer and the predictors of one method: every value, and for hierarchical codebooks every
    subtree. Returns (primary list, {predictor: set of primary tags})."""
    d = json.load(open(os.path.join(CACHE, "apply", f"{name}.json")))
    prim = [d["tags"][a][0] for a in aids]
    preds = {}
    if d.get("codebook"):
        terms = {k: t for k, t in json.load(open(d["codebook"]))["terms"].items()
                 if t["status"] in ("active", "provisional") and k != "ROOT"}

        def desc(t):
            return [t] + [x for k, v in terms.items() if v["parent"] == t for x in desc(k)]
        for k in terms:
            preds[f"{k} {terms[k]['label']}"] = {k}
            dd = desc(k)
            if len(dd) > 1:
                preds[f"{k}+ {terms[k]['label']} (subtree)"] = set(dd)
    lab = d.get("labels", {})
    for v in sorted(set(prim)):
        if not any(v in ps and len(ps) == 1 for ps in preds.values()):
            preds[f"{v} {lab.get(v, '')}".strip()] = {v}
    return prim, preds


def confirm(methods, out):
    from sklearn.metrics import adjusted_mutual_info_score as ami, adjusted_rand_score as ari
    from .data import load_builder
    ref = load_reference()
    b = load_builder()[["aid", "respondent"]]
    sp = splits()
    ref = ref.merge(b, on="aid")
    sp = eval_splits()
    ref["split"] = ref.aid.map(sp)
    M, T = ref[ref.split == "map"].reset_index(drop=True), ref[ref.split == "test"].reset_index(drop=True)
    resp = T.respondent.to_numpy()
    ur, inv = np.unique(resp, return_inverse=True)
    rng = np.random.default_rng(B_SEED)
    W = np.stack([np.bincount(rng.integers(0, len(ur), len(ur)), minlength=len(ur))[inv] for _ in range(B_BOOT)])  # B x n weights
    res, boot = {}, {}
    for level in ("label", "label_small"):
        cats_t = T[level].value_counts()
        for name in methods:
            pm, preds = _method_sets(name, M.aid.tolist())
            pt, _ = _method_sets(name, T.aid.tolist())
            pn = list(preds)
            PM = np.array([[x in preds[p] for p in pn] for x in pm])
            PT = np.array([[x in preds[p] for p in pn] for x in pt])
            rows, F = [], []
            for c, n in cats_t.items():
                ym, yt = (M[level] == c).to_numpy(), (T[level] == c).to_numpy()
                if ym.sum():
                    i = int(np.argmax([f1(PM[:, j], ym)[0] for j in range(len(pn))]))
                    pred = PT[:, i]
                    best = pn[i]
                else:
                    pred, best = np.zeros(len(T), bool), None
                f, pr, rc = f1(pred, yt)
                rows.append(dict(category=c, n_test=int(n), n_map=int(ym.sum()), mapped_to=best, f1=round(f, 3),
                                 precision=round(pr, 3), recall=round(rc, 3), prevalence=round(n / len(T), 4),
                                 pred_prevalence=round(pred.mean(), 4)))
                F.append((pred, yt))
            rare = np.array([r["prevalence"] < 0.01 for r in rows])
            tp = np.stack([W @ (p & y) for p, y in F], 1).astype(float)      # B x C
            pp = np.stack([W @ p for p, y in F], 1).astype(float)
            yy = np.stack([W @ y for p, y in F], 1).astype(float)
            fb = np.where(tp > 0, 2 * tp / np.maximum(pp + yy, 1e-9), 0.0)
            valid = yy > 0
            rec_b = ((fb >= F1_RECOVERED) & valid).sum(1) / valid.sum(1)
            ami_pt = ami(T[level].tolist(), pt)
            ami_b = []
            for w in W[:200]:                                   # AMI is slower; 200 resamples
                idx = np.repeat(np.arange(len(T)), w)
                ami_b.append(ami(T[level].to_numpy()[idx].tolist(), [pt[i] for i in idx]))
            rec = np.mean([r["f1"] >= F1_RECOVERED for r in rows])
            key = f"{name}|{level}"
            res[key] = dict(method=name, level=level, categories=len(rows),
                            recovered=int(sum(r["f1"] >= F1_RECOVERED for r in rows)), recovered_share=round(float(rec), 3),
                            recovered_share_ci=_se_ci(float(rec), rec_b),
                            rare_categories=int(rare.sum()),
                            rare_recovered=int(sum(r["f1"] >= F1_RECOVERED for r, k in zip(rows, rare) if k)),
                            mean_f1=round(float(np.mean([r["f1"] for r in rows])), 3),
                            ami=round(float(ami_pt), 3), ami_ci=_se_ci(float(ami_pt), ami_b),
                            uncodable_share=round(float(np.mean([x == "UNCODABLE" for x in pt])), 4),
                            prevalence_tvd=round(0.5 * sum(abs(r["pred_prevalence"] - r["prevalence"]) for r in rows), 3),
                            n_predictors=len(pn), per_category=sorted(rows, key=lambda r: -r["n_test"]))
            boot[key] = dict(rec=rec_b, ami=np.array(ami_b))
    # paired differences against each comparator, same resamples
    diffs = {}
    for level in ("label", "label_small"):
        for a in methods:
            for c in methods:
                if a == c:
                    continue
                ka, kc = f"{a}|{level}", f"{c}|{level}"
                dr = boot[ka]["rec"] - boot[kc]["rec"]
                da = boot[ka]["ami"] - boot[kc]["ami"]
                diffs[f"{a} - {c} | {level}"] = dict(
                    recovered=round(res[ka]["recovered_share"] - res[kc]["recovered_share"], 3),
                    recovered_ci=_se_ci(res[ka]["recovered_share"] - res[kc]["recovered_share"], dr),
                    ami=round(res[ka]["ami"] - res[kc]["ami"], 3),
                    ami_ci=_se_ci(res[ka]["ami"] - res[kc]["ami"], da))
    # stability ARI on test primary tags
    stab = {}
    for x, y in (("h8_run1", "h8_run2"), ("b2_k50_s1", "b2_k50_s2"), ("b2_k12_s1", "b2_k12_s2")):
        if x in methods or os.path.exists(os.path.join(CACHE, "apply", f"{x}.json")):
            try:
                stab[f"{x} vs {y}"] = round(ari(_method_sets(x, T.aid.tolist())[0], _method_sets(y, T.aid.tolist())[0]), 3)
            except (FileNotFoundError, KeyError):
                pass
    # human ceiling on double-coded test answers
    D = T[T.human2.notna()]
    ceil = dict(answers=len(D), ami=round(float(ami(D.label.tolist(), D.human2.tolist())), 3))
    rows = []
    for c, n in D.label.value_counts().items():
        f, pr, rc = f1((D.human2 == c).to_numpy(), (D.label == c).to_numpy())
        rows.append(dict(category=c, n=int(n), f1=round(f, 3)))
    ceil.update(categories=len(rows), recovered=int(sum(r["f1"] >= F1_RECOVERED for r in rows)),
                recovered_share=round(float(np.mean([r["f1"] >= F1_RECOVERED for r in rows])), 3), per_category=rows)
    outd = dict(note=("Fresh BES retest, plan_inductive_codebook section 13. Mapping fixed on map; scored on 10,000 fresh rest answers ('test' below)."
                      if EVAL == "fresh" else "Confirmatory BES run, plan_inductive_codebook section 12. Mapping fixed on map; scored on test."),
                answers=dict(map=len(M), test=len(T), test_respondents=len(ur)), bootstrap=dict(resamples=B_BOOT, ami_resamples=200, seed=B_SEED, unit="respondent"),
                results=res, paired_differences=diffs, stability_ari=stab, human_ceiling=ceil)
    json.dump(outd, open(out + ".json", "w"), indent=1, ensure_ascii=False, default=lambda o: o.item())
    for k, r in res.items():
        print(f"{k:28} rec {r['recovered']}/{r['categories']} {r['recovered_share']} {r['recovered_share_ci']}  AMI {r['ami']} {r['ami_ci']}  uncod {r['uncodable_share']}")
    print("stability", stab, "| ceiling", {k: v for k, v in ceil.items() if k != "per_category"})


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "confirm":
        ap = argparse.ArgumentParser()
        ap.add_argument("cmd")
        ap.add_argument("--methods", nargs="+", required=True)
        ap.add_argument("--out", required=True)
        a = ap.parse_args()
        confirm(a.methods, a.out)
    else:
        main()
