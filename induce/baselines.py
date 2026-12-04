"""Baselines and the recall probe for the confirmatory BES run (plan section 12). Builder-side: reads answer text only.

    python -m induce.baselines b1-request OUTDIR          # question + 500 random dev answers -> one-shot codebook
    python -m induce.baselines b1-apply REPLY
    python -m induce.baselines probe-request OUTDIR       # no answers: list the BES coding categories (leakage check)
    python -m induce.baselines probe-apply REPLY
    python -m induce.baselines b2                         # embedding clusters on dev; map + test by nearest centroid

B1 and the probe end as codebooks in the section 4 data model (data/raw/induce/<name>/codebook.json), so they are
tagged by the same frozen step as the H8 builds (induce/apply.py). B2 writes primary tags directly.
"""
import argparse, json, os
import numpy as np
from .build import COMMON, TERM_SPEC, PROPOSAL_FIELDS, parse_reply
from .codebook import Codebook, Refused, ROOT_ID
from .data import CACHE, QUESTION, load_builder, norm_text, splits
from .embed import embed_answers

SEED = 20261204
N_B1 = 500

B1 = COMMON + """
Below are {n} answers to this question, drawn at random. Build a codebook for coding ALL answers to the question
(not only these): broad top-level terms, with narrower terms under them where answers clearly differ. Include terms
for answers that name no issue or are meaningless if such answers occur. Each term needs clear include and exclude
rules so a coder can tell neighbouring terms apart. Use as many terms as the answers need.

""" + TERM_SPEC + """
Answers (one per line):
{answers}

Reply format: {{"terms": [ ...term objects... ]}}
"""

PROBE = COMMON + """
The British Election Study (BES) internet panel asks this question in many waves, and the BES team hand-codes the
answers into a fixed set of categories. Without seeing any answers, list the coding categories the BES uses for
this question, as fully and exactly as you can recall them. If you do not know them, give your best reconstruction.

""" + TERM_SPEC + """
Reply format: {{"terms": [ ...term objects, one per BES category... ]}}
"""


def _split_df(name):
    df = load_builder()
    sp = splits(df)
    return df[sp.loc[df.aid].to_numpy() == name].reset_index(drop=True)


def _codebook_from_terms(terms, introduced_by):
    """Build a Codebook from one reply's term list. A one-shot codebook is a whole, so a term may name a later term
    as parent or nearest: such terms wait until those exist. `nearest` is governance metadata and is not shown to the
    tagger; if a term's nearest terms never resolve, its parent (or the first term added) stands in, and this is logged."""
    cb = Codebook(QUESTION)
    refmap, pending, events = {"ROOT": ROOT_ID}, list(terms), []

    def attempt(p, force):
        par = p.get("parent") or "ROOT"
        if par not in refmap:
            return False
        q = {k: p.get(k, "") for k in PROPOSAL_FIELDS[1:]}
        q["parent"] = refmap[par]
        near = [refmap[x] for x in p.get("nearest", []) if x in refmap and refmap[x] != ROOT_ID]
        if not near and cb.live():
            if not force:
                return False
            near = [q["parent"]] if q["parent"] != ROOT_ID else [cb.live()[0]["id"]]
            events.append(dict(ref=p.get("ref"), label=p.get("label"), note=f"nearest unresolved; {near[0]} stands in"))
        q["nearest"], q["aliases"] = near, [a for a in p.get("aliases", []) if isinstance(a, str)]
        try:
            refmap[p.get("ref")] = cb.add(q, introduced_by=introduced_by, status="active")
        except Refused as e:
            refmap[p.get("ref")] = None
            events.append(dict(ref=p.get("ref"), label=p.get("label"), refused=str(e)))
        return True

    for force in (False, True):
        for _ in range(len(terms) + 1):
            left = [p for p in pending if not attempt(p, force)]
            if len(left) == len(pending):
                break
            pending = left
    events += [dict(ref=p.get("ref"), label=p.get("label"), refused="parent never defined") for p in pending]
    return cb, events


def _save(name, cb, events, extra):
    d = os.path.join(CACHE, name)
    os.makedirs(d, exist_ok=True)
    cb.save(os.path.join(d, "codebook.json"))
    json.dump(dict(refused=events, **extra), open(os.path.join(d, "build_log.json"), "w"), indent=1)
    print(f"{name}: {len(cb.live())} terms, {len(events)} refused")


def b1_request(out):
    dev = _split_df("dev")
    idx = np.random.default_rng(SEED).permutation(len(dev))[:N_B1]
    ans = "\n".join(dev.text.iloc[i].replace("\n", " ").strip() for i in idx)
    p = os.path.join(out, "b1_request.txt")
    open(p, "w").write(B1.format(q=QUESTION, n=N_B1, answers=ans))
    return p


def probe_request(out):
    p = os.path.join(out, "probe_request.txt")
    open(p, "w").write(PROBE.format(q=QUESTION))
    return p


def b2():
    """HDBSCAN and k-means (k = 12, 50; seeds 1 and 2) on dev distinct texts weighted by count; nearest centroid."""
    from sklearn.cluster import KMeans, HDBSCAN
    df = load_builder()
    sp = splits(df)
    df = df[sp.loc[df.aid].isin(["dev", "map", "test"]).to_numpy()].reset_index(drop=True)
    df["key"], df["split"] = df.text.map(norm_text), sp.loc[df.aid].to_numpy()
    dev = df[df.split == "dev"]
    keys = dev.key.value_counts()
    X = embed_answers(keys.index.tolist())
    w = keys.to_numpy().astype(float)
    other = df[df.split != "dev"]
    Xo = embed_answers(other.text.tolist())
    out = {}

    def assign(C):
        Cn = C / np.linalg.norm(C, axis=1, keepdims=True)
        On = Xo / np.linalg.norm(Xo, axis=1, keepdims=True)
        return [f"C{int(i):02d}" for i in (On @ Cn.T).argmax(1)]

    for k in (12, 50):
        for seed in (1, 2):
            km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(X, sample_weight=w)
            out[f"b2_k{k}_s{seed}"] = dict(zip(other.aid, assign(km.cluster_centers_)))
    hd = HDBSCAN(min_cluster_size=10).fit(np.repeat(X, keys.to_numpy(), axis=0))
    lab = hd.labels_
    rep = np.repeat(np.arange(len(X)), keys.to_numpy())
    C = np.stack([X[rep[lab == c]].mean(0) for c in sorted(set(lab)) if c >= 0])
    out["b2_hdbscan"] = dict(zip(other.aid, assign(C)))
    meta = {n: len(set(v.values())) for n, v in out.items()}
    d = os.path.join(CACHE, "apply")
    os.makedirs(d, exist_ok=True)
    for n, tags in out.items():
        json.dump(dict(method=n, tags={a: [t] for a, t in tags.items()}), open(os.path.join(d, f"{n}.json"), "w"))
    print("B2 clusters used:", meta, "| hdbscan clusters:", int(lab.max()) + 1, "noise share", round(float((lab < 0).mean()), 3))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["b1-request", "b1-apply", "probe-request", "probe-apply", "b2"])
    ap.add_argument("arg", nargs="?")
    a = ap.parse_args(argv)
    if a.cmd == "b1-request":
        print(b1_request(a.arg))
    elif a.cmd == "probe-request":
        print(probe_request(a.arg))
    elif a.cmd in ("b1-apply", "probe-apply"):
        terms = parse_reply(open(a.arg).read()).get("terms") or []
        name = "b1" if a.cmd == "b1-apply" else "probe"
        cb, ev = _codebook_from_terms(terms, introduced_by=name)
        _save(name, cb, ev, dict(proposed=len(terms)))
    else:
        b2()


if __name__ == "__main__":
    main()
