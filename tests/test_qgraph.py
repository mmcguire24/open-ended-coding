from qgraph.build import parse_reply, validate_schema


def _schema(**kw):
    s = dict(intent="x", statement_rule="one point per statement",
             facets=[dict(id="a", name="A", captures="a", distinct_test="t", cardinality="one"),
                     dict(id="b", name="B", captures="b", distinct_test="t", cardinality="optional")],
             relations=[dict(id="r", **{"from": "b"}, to="a", name="is about", meaning="m")])
    s.update(kw)
    return s


def test_valid_schema_passes():
    assert validate_schema(_schema()) == []


def test_schema_checks():
    assert any("2-6 facets" in e for e in validate_schema(_schema(facets=_schema()["facets"][:1], relations=[])))
    bad_rel = [dict(id="r", **{"from": "a"}, to="zzz", name="n", meaning="m")]
    assert any("two different existing facets" in e for e in validate_schema(_schema(relations=bad_rel)))
    f = _schema()["facets"]
    f[1] = dict(f[1], cardinality="many")
    assert any("cardinality" in e for e in validate_schema(_schema(facets=f)))


def test_parse_reply_strips_fences():
    assert parse_reply('```json\n{"a": 1}\n```') == {"a": 1}


def test_review_maths():
    from qgraph.review import kalpha, masi, nmi
    from qgraph.stability import medoid
    nom = lambda x, y: float(x != y)
    assert abs(kalpha([["a", "a"], ["b", "b"], ["a", "b"]], nom) - 4 / 9) < 1e-12      # hand calculation
    assert kalpha([["a", "a"], ["b", "b"]], nom) == 1.0
    assert masi({1}, {1}) == 0 and masi(set(), set()) == 0 and masi({1}, {2}) == 1
    assert abs(masi({1}, {1, 2}) - 2 / 3) < 1e-12 and abs(masi({1, 2}, {2, 3}) - 8 / 9) < 1e-12
    assert abs(nmi(list("aabb"), list("xxyy")) - 1) < 1e-12 and abs(nmi(list("abab"), list("xxyy"))) < 1e-12
    assert medoid([[1, .5, .5], [.5, 1, .7], [.5, .7, 1]])[0] == 1                       # tie -> lower index


def test_heldout_stats():
    from qgraph.heldout import bh, mcnemar_exact, newcombe_paired, wilson
    lo, hi = wilson(81, 263)                                   # Newcombe (1998) single-proportion example
    assert abs(lo - 0.2553) < 1e-4 and abs(hi - 0.3662) < 1e-4
    dd, lo, hi = newcombe_paired(10, 0, 0, 10)
    assert dd == 0 and lo <= 0 <= hi
    assert mcnemar_exact(0, 0) == 1.0 and mcnemar_exact(10, 0) < 0.01
    assert bh([0.01, 0.02, 0.03, 0.5], 0.1) == [True, True, True, False]


def test_scale_shares():
    """Party shares and a respondent bootstrap: a respondent's two answers move together."""
    from qgraph.scale import shares, PARTIES
    R, D = PARTIES
    rows = [dict(resp="r1", party=R, feats={"x"}), dict(resp="r1", party=D, feats={"x"}),
            dict(resp="r2", party=R, feats=set()), dict(resp="r3", party=D, feats=set()),
            dict(resp="r4", party=R, feats={"x"})]
    sh, meta = shares(rows, B=500, seed=1)
    assert meta == dict(respondents=4, answers={R: 3, D: 2})
    assert sh["x"][R]["k"] == 2 and abs(sh["x"][R]["share"] - 2 / 3) < 1e-3
    assert sh["x"][D]["k"] == 1 and sh["x"][D]["share"] == 0.5
    lo, hi = sh["x"][R]["ci"]
    assert 0 <= lo <= 2 / 3 <= hi <= 1
