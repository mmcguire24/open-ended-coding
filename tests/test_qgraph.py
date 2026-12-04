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
