"""Planted-structure checks for the review detectors, on synthetic unit vectors."""
import numpy as np
from induce.codebook import Codebook, Tags, ROOT_ID
from induce import review as R

Q = "q"


def P(label, near=()):
    return dict(label=label, definition=label, include=label, exclude="x", distinct_test="t",
                nearest=list(near), parent=ROOT_ID)


def blob(rng, centre, n, noise=0.05):
    v = centre + noise * rng.standard_normal((n, len(centre)))
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def setup():
    rng = np.random.default_rng(0)
    d = 32
    E = np.eye(d)
    cb = Codebook(Q)
    a = cb.add(P("A"))
    b = cb.add(P("B", [a]))
    c = cb.add(P("C", [a]))          # planted duplicate of A
    m = cb.add(P("M", [a]))          # planted mixture of two themes
    tags, emb, txt = Tags(), {}, {}

    def put(prefix, vecs, term):
        for i, v in enumerate(vecs):
            aid = f"{prefix}{i}"
            emb[aid], txt[aid] = v, f"{prefix} text {i}"
            tags.set(aid, [term], 0)
    put("a", blob(rng, E[0], 30), a)
    put("b", blob(rng, E[1], 30), b)
    put("c", blob(rng, E[0], 30), c)
    put("m1", blob(rng, E[2], 30), m)
    put("m2", blob(rng, E[3], 30), m)
    put("u", blob(rng, E[4], 15), Tags.UNCODABLE)       # planted uncovered theme
    return cb, tags, emb, txt, (a, b, c, m)


def test_detectors_find_planted_structure():
    cb, tags, emb, txt, (a, b, c, m) = setup()
    aids = list(emb)
    merges = R.merge_candidates(cb, tags, aids, emb)
    assert {(x["a"], x["b"]) for x in merges} == {(a, c)}
    splits = R.split_candidates(cb, tags, aids, emb, txt)
    assert [s["term"] for s in splits] == [m]
    unc, pool = R.uncovered_clusters(cb, tags, aids, emb, txt)
    assert pool == 15 and len(unc) == 1 and all(x.startswith("u") for x in unc[0]["aids"])
    promote, retire = R.promote_retire(cb, tags, aids, idle_reviews={})
    assert {p["term"] for p in promote} == {a, b, c, m}


def test_parent_candidates_group_close_terms():
    cb, tags, emb, txt, (a, b, c, m) = setup()
    groups = R.parent_candidates(cb, tags, list(emb), emb)
    assert any(set(g["terms"]) == {a, c} for g in groups)


def test_saturation_rule():
    assert not R.saturated([(500, 5)])
    assert not R.saturated([(500, 0), (500, 3)])
    assert R.saturated([(500, 4), (500, 0), (500, 0)])


def test_calibrate_returns_ordered_thresholds():
    rng = np.random.default_rng(1)
    X = rng.standard_normal((500, 16)) + 2.0
    X /= np.linalg.norm(X, axis=1, keepdims=True)
    th = R.calibrate(X)
    assert th["parent_cos"] <= th["merge_cos"] and th["uncovered_cos"] <= th["merge_cos"]
    assert th["random_pair_quantiles"]["0.5"] > 0.5      # shifted vectors: high baseline similarity
