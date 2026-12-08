"""Pre-stated tests H10, H11, H12 and D1 (docs/research_entities_crosslinking.md section 5). Writes only aggregates
to docs/results/H10_H12_entities.json. Usage: python -m entities.analysis [h10|h11|h12|d1|all]
"""
import json, os, sys
from collections import defaultdict
import numpy as np
import pandas as pd
from scipy.stats import rankdata
from .data import OUT, ROOT, LD, QUESTIONS, PARTY_OF, DEM, REP, answers, splits, closed, panel
from .graph import linked, parent, kb

RES = os.path.join(ROOT, "docs", "results", "H10_H12_entities.json")
NB = 2000
EDU, PID, VOTE = "Respondent - Education 7-category", "Party Identification of Respondent- 7-point Scale", \
    "Vote for President- Major Parties"
KNOW = ["What job or office is held by named Speaker of the U.S. House",
        "What job or office is held by named Vice-President",
        "What job or office is held by named Chief Justice of the U.S. Supreme Court"]


def _save(key, val):
    r = json.load(open(RES)) if os.path.exists(RES) else {}
    r[key] = val
    json.dump(r, open(RES, "w"), indent=1)


def _ci(v):
    return [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]


def partial_spearman(x, y, z):
    """Spearman correlation of x and y after removing the (linear, on ranks) effect of z."""
    rx, ry, rz = (rankdata(v) for v in (x, y, z))
    Z = np.c_[np.ones(len(rz)), rz]
    ex = rx - Z @ np.linalg.lstsq(Z, rx, rcond=None)[0]
    ey = ry - Z @ np.linalg.lstsq(Z, ry, rcond=None)[0]
    return float(np.corrcoef(ex, ey)[0, 1])


def _entities(runs=("e1_dev", "e1_test")):
    return linked(list(runs))


# ------------------------------------------------------------------ H10
def kraft_measure(a, dev_rids):
    """Re-implementation of discursive sophistication (Kraft 2023): mean of z-scored
    considerations (distinct LDA topics with share >= 0.2 in any answer; 20 topics fitted on dev answers),
    word choice (entropy of the length-weighted mean topic share) and opinionation (entropy of word counts over the
    five open items)."""
    from sklearn.feature_extraction.text import CountVectorizer
    from sklearn.decomposition import LatentDirichletAllocation
    cv = CountVectorizer(stop_words="english", min_df=5)
    Xdev = cv.fit_transform(a[a.rid.isin(dev_rids)].text)
    lda = LatentDirichletAllocation(n_components=20, random_state=20261208).fit(Xdev)
    th = lda.transform(cv.transform(a.text))
    a = a.assign(n=a.text.str.split().str.len())
    out = {}
    for rid, g in a.groupby("rid"):
        t = th[g.index.values]
        cons = int((t.max(0) >= 0.2).sum())
        w = g.n.values[:, None] * t
        p = w.sum(0) / w.sum()
        wc = float(-(p[p > 0] * np.log(p[p > 0])).sum())
        lens = np.array([g[g.q == q].n.sum() for q in QUESTIONS], float)
        pl = lens / lens.sum() if lens.sum() else lens
        op = float(-(pl[pl > 0] * np.log(pl[pl > 0])).sum())
        out[rid] = (cons, wc, op)
    df = pd.DataFrame.from_dict(out, orient="index", columns=["cons", "wc", "op"])
    return ((df - df.mean()) / df.std()).mean(1)


def h10():
    a = answers(2020)
    s = splits()
    test, dev = set(s["test"]), set(s["dev"])
    KB, E, C = kb(), _entities(), closed()
    rows = defaultdict(lambda: [0, 0])          # rid -> [correct, judged]
    for aid, ents in E.items():
        y, rid, q = aid.split("_", 2)
        if q not in LD or int(rid) not in test:
            continue
        for e, _ in ents:
            r = KB.get(e)
            if not r or not any(x[0] == "Q5" for x in r["P31"]) or not r["P39"]:
                continue
            parties = {x[0] for x in r["P102"]} & {DEM, REP}
            if len(parties) != 1:
                continue
            rows[int(rid)][1] += 1
            rows[int(rid)][0] += PARTY_OF[q] in parties
    attr = pd.Series({r: c / n for r, (c, n) in rows.items()})
    words = a.assign(n=a.text.str.split().str.len()).groupby("rid").n.sum()
    kraft = kraft_measure(a, dev)
    know = (C[KNOW] == 1).sum(1).where(C[KNOW].notna().all(1))
    df = pd.DataFrame({"attr": attr, "len": words, "kraft": kraft, "know": know, "edu": C[EDU],
                       "female": C["Respondent - Gender"] == 2}).loc[attr.index].dropna()
    est = {m: partial_spearman(df[m].values, df.know.values, df.edu.values) for m in ("attr", "len", "kraft")}
    rng = np.random.default_rng(1)
    bs = {m: [] for m in est}
    for _ in range(NB):
        d = df.iloc[rng.integers(0, len(df), len(df))]
        for m in est:
            bs[m].append(partial_spearman(d[m].values, d.know.values, d.edu.values))
    diff = {f"attr-{m}": {"est": est["attr"] - est[m], "ci": _ci(np.array(bs["attr"]) - np.array(bs[m]))}
            for m in ("len", "kraft")}
    gender = {m: {"male_mean_z": float(((df[m] - df[m].mean()) / df[m].std())[~df.female].mean()),
                  "female_mean_z": float(((df[m] - df[m].mean()) / df[m].std())[df.female].mean())}
              for m in ("attr", "len", "kraft", "know")}
    res = {"n": len(df), "mentions_judged": int(sum(n for _, n in rows.values())),
           "attr_mean": float(df.attr.mean()), "partial_rho": est,
           "partial_rho_ci": {m: _ci(v) for m, v in bs.items()}, "diff": diff,
           "counts": all(d["ci"][0] > 0 for d in diff.values()), "gender_descriptive": gender}
    _save("H10", res)
    print(json.dumps(res, indent=1))


# ------------------------------------------------------------------ H11
def _features(E, KB, rids):
    """Per-respondent feature sets: union (q|entity, q|parent) and links (pair|shared entity or parent)."""
    U, L = defaultdict(set), defaultdict(set)
    per = defaultdict(lambda: defaultdict(set))           # rid -> q -> set of (level, id)
    for aid, ents in E.items():
        _, rid, q = aid.split("_", 2)
        rid = int(rid)
        if rid not in rids:
            continue
        for e, _ in ents:
            per[rid][q].add(("E", e))
            if not e.startswith("NIL:"):
                per[rid][q].add(("P", parent(e, KB)))
    for rid, qs in per.items():
        for q, items in qs.items():
            U[rid] |= {f"{q}|{lv}|{x}" for lv, x in items}
        ql = sorted(qs)
        for i in range(len(ql)):
            for j in range(i + 1, len(ql)):
                for lv, x in qs[ql[i]] & qs[ql[j]]:
                    L[rid].add(f"{ql[i]}~{ql[j]}|{lv}|{x}")
    return U, L


def _matrix(sets, rids, vocab):
    idx = {f: i for i, f in enumerate(vocab)}
    M = np.zeros((len(rids), len(vocab)))
    for r, rid in enumerate(rids):
        for f in sets.get(rid, ()):
            if f in idx:
                M[r, idx[f]] = 1
    return M


def _cv_logloss(X, y, seed=20261208):
    from sklearn.linear_model import LogisticRegressionCV
    from sklearn.model_selection import StratifiedKFold
    ll = np.zeros(len(y))
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=seed).split(X, y):
        m = LogisticRegressionCV(Cs=10, cv=5, scoring="neg_log_loss", max_iter=5000).fit(X[tr], y[tr])
        p = np.clip(m.predict_proba(X[te])[:, 1], 1e-6, 1 - 1e-6)
        ll[te] = -(y[te] * np.log(p) + (1 - y[te]) * np.log(1 - p))
    return ll


def h11():
    sys.path.insert(0, ROOT)
    from induce.embed import embed_answers
    s = splits()
    test, dev = set(s["test"]), set(s["dev"])
    KB, E, C = kb(), _entities(), closed()
    Ud, Ld = _features(E, KB, dev)
    cnt = lambda S: pd.Series([f for v in S.values() for f in v]).value_counts()
    uv = sorted(cnt(Ud)[lambda x: x >= 20].index) if Ud else []
    lv = sorted(cnt(Ld)[lambda x: x >= 20].index) if Ld else []
    pop = C.loc[C.index.isin(test) & C[PID].isin([3, 4, 5]) & C[VOTE].isin([1, 2])]
    a = answers(2020)
    pop = pop.loc[pop.index.isin(set(a.rid))]
    rids = list(pop.index)
    y = (pop[VOTE].values == 2).astype(int)                  # 1 = Republican vote
    Ut, Lt = _features(E, KB, set(rids))
    XU, XL = _matrix(Ut, rids, uv), _matrix(Lt, rids, lv)
    a = a[a.rid.isin(set(rids))]
    vec = embed_answers(a.text.tolist())
    pos = {rid: i for i, rid in enumerate(rids)}
    XE = np.zeros((len(rids), 384 * len(QUESTIONS)))
    for (rid, q), v in zip(zip(a.rid, a.q), vec):
        k = QUESTIONS.index(q)
        XE[pos[rid], 384 * k:384 * (k + 1)] = v
    ans = {(r, q) for r, q in zip(a.rid, a.q)}
    km = np.array([[(((r, "like_pty_dem") in ans) - ((r, "dislike_pty_dem") in ans))
                    - (((r, "like_pty_rep") in ans) - ((r, "dislike_pty_rep") in ans))] for r in rids], float)
    ll = {"union": _cv_logloss(XU, y), "union+links": _cv_logloss(np.c_[XU, XL], y),
          "emb": _cv_logloss(XE, y), "kelley_mirer": _cv_logloss(km, y)}
    base = float(-(y.mean() * np.log(y.mean()) + (1 - y.mean()) * np.log(1 - y.mean())))
    rng = np.random.default_rng(2)
    B = [rng.integers(0, len(y), len(y)) for _ in range(NB)]
    comp = {}
    for b in ("union", "emb", "kelley_mirer"):
        d = ll[b] - ll["union+links"]                      # > 0: links model better
        comp[f"{b} - union+links"] = {"est": float(d.mean()), "ci": _ci([d[i].mean() for i in B])}
    res = {"n": len(y), "share_rep_vote": float(y.mean()), "n_union_features": len(uv), "n_link_features": len(lv),
           "respondents_with_any_link_feature": int((XL.sum(1) > 0).sum()), "prior_logloss": base,
           "logloss": {k: float(v.mean()) for k, v in ll.items()}, "diff": comp,
           "counts": comp["union - union+links"]["ci"][0] > 0 and comp["emb - union+links"]["ci"][0] > 0,
           "link_features": lv}
    _save("H11", res)
    print(json.dumps({k: v for k, v in res.items() if k != "link_features"}, indent=1))


# ------------------------------------------------------------------ H12
def _jacc(A, B):
    return len(A & B) / len(A | B)


def corrected_overlap(pairs):
    """Mean per-respondent Jaccard minus its exact expectation under a random re-pairing of the 2016 sets
    (= mean of the full n x n Jaccard matrix: each 2016 set is equally likely to meet each 2020 set)."""
    A = [p[0] for p in pairs]
    B = [p[1] for p in pairs]
    obs = np.mean([_jacc(x, y) for x, y in pairs])
    exp = np.mean([[_jacc(x, y) for y in B] for x in A])
    return float(obs - exp), float(obs), float(exp)


def h12():
    KB = kb()
    s = splits()
    test = set(s["test"])
    p = panel()
    p = p[p.id20.isin(test)]
    m16 = dict(zip(p.id16, p.id20))
    E = linked(["e1_p16", "e1_test"])
    T16 = json.load(open(os.path.join(OUT, "f_p16", "tags.json")))
    T20 = json.load(open(os.path.join(OUT, "f_p20", "tags.json")))
    ent, flat = defaultdict(lambda: [set(), set()]), defaultdict(lambda: [set(), set()])
    for aid, ents in E.items():
        y, rid, q = aid.split("_", 2)
        if q not in LD:
            continue
        rid = int(rid)
        w = 0 if y == "2016" else 1
        r20 = m16.get(rid) if w == 0 else (rid if rid in set(p.id20) else None)
        if r20 is None:
            continue
        ent[r20][w] |= {e if e.startswith("NIL:") else parent(e, KB) for e, _ in ents}
    for T, w in ((T16, 0), (T20, 1)):
        for aid, tags in T.items():
            y, rid, q = aid.split("_", 2)
            r20 = m16.get(int(rid)) if w == 0 else int(rid)
            if r20 is not None:
                flat[r20][w] |= set(tags)
    K_ent = len({x for v in ent.values() for s_ in v for x in s_})
    rids = sorted(set(ent) | set(flat))

    def jmat(D):
        """Jaccard matrix J[i, j] = J(2016 set of i, 2020 set of j) over respondents non-empty in both waves."""
        rs = [r for r in rids if r in D and D[r][0] and D[r][1]]
        vocab = sorted({x for r in rs for w in (0, 1) for x in D[r][w]})
        ix = {x: i for i, x in enumerate(vocab)}
        A, B = np.zeros((len(rs), len(vocab))), np.zeros((len(rs), len(vocab)))
        for k, r in enumerate(rs):
            A[k, [ix[x] for x in D[r][0]]] = 1
            B[k, [ix[x] for x in D[r][1]]] = 1
        inter = A @ B.T
        return rs, inter / (A.sum(1)[:, None] + B.sum(1)[None, :] - inter)

    def corr(J, idx):
        Js = J[np.ix_(idx, idx)]
        return float(np.mean(np.diag(Js)) - Js.mean()), float(np.mean(np.diag(Js))), float(Js.mean())

    re_, Je = jmat(ent)
    rf_, Jf = jmat(flat)
    (ce, oe, ee), ne = corr(Je, np.arange(len(re_))), len(re_)
    (cf, of, ef), nf = corr(Jf, np.arange(len(rf_))), len(rf_)
    pe, pf = {r: i for i, r in enumerate(re_)}, {r: i for i, r in enumerate(rf_)}
    rng = np.random.default_rng(3)
    bs = []
    for _ in range(NB):                       # resample panel respondents; each layer uses its non-empty members
        rr = [rids[i] for i in rng.integers(0, len(rids), len(rids))]
        ie = np.array([pe[r] for r in rr if r in pe]); jf = np.array([pf[r] for r in rr if r in pf])
        bs.append(corr(Je, ie)[0] - corr(Jf, jf)[0])
    res = {"panel_respondents": len(rids), "entity": {"n": ne, "corrected": ce, "observed": oe, "chance": ee,
           "distinct_labels": K_ent}, "flat": {"n": nf, "corrected": cf, "observed": of, "chance": ef, "K": 22},
           "diff_entity_minus_flat": {"est": ce - cf, "ci": _ci(bs), "bootstrap": NB}}
    res["counts"] = res["diff_entity_minus_flat"]["ci"][0] > 0
    _save("H12", res)
    print(json.dumps(res, indent=1))


# ------------------------------------------------------------------ D1
def d1(ndraw=10000):
    KB = kb()
    test = set(splits()["test"])
    E = _entities(("e1_test",))
    C = closed()
    mip, ldq = defaultdict(set), defaultdict(lambda: defaultdict(set))
    answered_ld = set()
    for aid, ents in E.items():
        _, rid, q = aid.split("_", 2)
        rid = int(rid)
        if rid not in test:
            continue
        items = {("E", e) for e, _ in ents} | {("P", parent(e, KB)) for e, _ in ents if not e.startswith("NIL:")}
        if q == "mip":
            mip[rid] |= items
        else:
            answered_ld.add(rid)
            for it in items:
                ldq[rid][it].add(q)
    a = answers(2020)
    has_mip = set(a[a.q == "mip"].rid)
    rids = sorted(answered_ld_all := (set(a[a.q.isin(LD)].rid) & has_mip & test))
    strata = C.reindex(rids)[PID].fillna(0).values
    wt = C.reindex(rids)["Weight: post-election weight full sample"].fillna(0).values
    cnt = defaultdict(int)
    for r in rids:
        for it in mip[r]:
            cnt[it] += 1
    items = sorted(it for it, n in cnt.items() if n >= 50)
    rng = np.random.default_rng(4)
    perms = []
    for _ in range(ndraw):
        idx = np.arange(len(rids))
        for sv in np.unique(strata):
            w = np.where(strata == sv)[0]
            idx[w] = rng.permutation(w)
        perms.append(idx)
    perms = np.array(perms)
    out = []
    for it in items:
        m = np.array([it in mip[r] for r in rids])
        l = np.array([bool(ldq[r].get(it)) for r in rids])
        obs = int((m & l).sum())
        null = (m[perms] & l[None, :]).sum(1)
        pval = float((1 + (null >= obs).sum()) / (1 + ndraw))
        dirs = {}
        for q in LD:
            hit = np.array([q in ldq[r].get(it, ()) for r in rids])
            dirs[q] = float((wt * (m & hit)).sum() / max((wt * m).sum(), 1e-9))
        lab = it[1] if it[0] == "P" else (it[1][4:] if it[1].startswith("NIL:") else KB.get(it[1], {}).get("label", it[1]))
        out.append({"item": f"{'entity' if it[0] == 'E' else 'class'}: {lab}", "n_mip": int(m.sum()),
                    "carry_share": float(obs / m.sum()), "chance_share": float(null.mean() / m.sum()),
                    "p": pval, "weighted_share_by_question": dirs})
    ps = np.array([o["p"] for o in out])
    order = np.argsort(ps)
    holm = np.empty(len(ps))
    run = 0
    for k, i in enumerate(order):
        run = max(run, min(1, (len(ps) - k) * ps[i]))
        holm[i] = run
    for o, h in zip(out, holm):
        o["p_holm"] = float(h)
    res = {"respondents": len(rids), "draws": ndraw, "items": sorted(out, key=lambda o: -o["n_mip"])}
    _save("D1", res)
    for o in res["items"]:
        print(f"{o['item'][:45]:45s} n={o['n_mip']:5d} carry={o['carry_share']:.3f} chance={o['chance_share']:.3f} "
              f"holm={o['p_holm']:.4f} " + " ".join(f"{k}={v:.2f}" for k, v in o["weighted_share_by_question"].items()))


if __name__ == "__main__":
    w = sys.argv[1] if len(sys.argv) > 1 else "all"
    for name, f in (("h10", h10), ("h11", h11), ("h12", h12), ("d1", d1)):
        if w in (name, "all"):
            f()
