import pytest
from induce.codebook import Codebook, Tags, Refused, ROOT_ID

Q = "What is the most important issue facing the country?"


def P(label, **kw):
    d = dict(label=label, definition=f"answers about {label}", include=f"mentions {label}",
             exclude="other issues", distinct_test=f"is it about {label}?", nearest=[], parent=ROOT_ID)
    d.update(kw)
    return d


def cb3():
    cb = Codebook(Q)
    a = cb.add(P("economy"))
    b = cb.add(P("health", nearest=[a]))
    c = cb.add(P("immigration", nearest=[a, b]))
    return cb, a, b, c


def test_first_term_needs_no_nearest_later_terms_do():
    cb = Codebook(Q)
    a = cb.add(P("economy"))
    with pytest.raises(Refused, match="nearest"):
        cb.add(P("health"))
    assert cb.add(P("health", nearest=[a]))


def test_duplicate_label_and_alias_refused():
    cb, a, b, c = cb3()
    with pytest.raises(Refused, match="matches existing"):
        cb.add(P("Economy", nearest=[a]))
    with pytest.raises(Refused, match="matches existing"):
        cb.add(P("the-economy ", nearest=[a], aliases=["economy"]))
    cb.add_alias(b, "NHS")
    with pytest.raises(Refused, match="matches existing"):
        cb.add(P("nhs", nearest=[b]))


def test_missing_fields_and_bad_refs_refused():
    cb, a, b, c = cb3()
    with pytest.raises(Refused, match="distinct_test"):
        cb.add(P("crime", nearest=[a], distinct_test=""))
    with pytest.raises(Refused, match="not live"):
        cb.add(P("crime", nearest=["T999"]))
    with pytest.raises(Refused, match="parent"):
        cb.add(P("crime", nearest=[a], parent="T999"))
    with pytest.raises(Refused, match="1-3"):
        cb.add(P("crime", nearest=[a, b, c, a]))


def test_new_terms_provisional_then_promoted_with_log():
    cb, a, b, c = cb3()
    assert cb.terms[a]["status"] == "provisional"
    cb.promote(a, evidence={"uses": 5})
    assert cb.terms[a]["status"] == "active"
    with pytest.raises(Refused):
        cb.promote(a, evidence={})
    assert [e["action"] for e in cb.log].count("add") == 3 and cb.log[-1]["action"] == "promote"


def test_merge_keeps_old_id_and_resolves():
    cb, a, b, c = cb3()
    d = cb.add(P("cost of living", nearest=[a], parent=a))
    cb.merge(a, c, reason="test", evidence={"cos": 0.9})
    assert cb.terms[a]["status"] == "merged" and cb.resolve(a) == c
    assert "economy" in cb.terms[c]["aliases"]
    assert cb.terms[d]["parent"] == c            # children move to the surviving term
    with pytest.raises(Refused, match="matches existing"):
        cb.add(P("economy", nearest=[c]))       # merged label lives on as an alias


def test_split_frees_label_reparents_children_and_queues_retag():
    cb, a, b, c = cb3()
    kid = cb.add(P("waiting lists", nearest=[b], parent=b))
    tags = Tags()
    tags.set("x1", [b], cb.version)
    tags.set("x2", [a, b], cb.version)
    new = cb.split(b, [P("health service", nearest=[a]), P("pandemic", nearest=[a])], reason="two themes")
    assert cb.terms[b]["status"] == "split" and cb.terms[b]["split_into"] == new
    assert all(cb.terms[n]["parent"] == ROOT_ID and cb.terms[n]["status"] == "active" for n in new)
    assert cb.terms[kid]["parent"] == new[0]
    tags.resolve_all(cb)
    assert tags.retag == {"x1", "x2"}
    assert cb.resolve(b) is None


def test_failed_split_rolls_back():
    cb, a, b, c = cb3()
    n_terms, n_log = len(cb.terms), len(cb.log)
    with pytest.raises(Refused):
        cb.split(b, [P("pandemic", nearest=[a]), P("immigration", nearest=[a])], reason="dup")
    assert cb.terms[b]["status"] == "provisional" and len(cb.terms) == n_terms and len(cb.log) == n_log


def test_parent_cycle_refused_and_render_is_a_tree():
    cb, a, b, c = cb3()
    cb.set_parent(b, a, reason="r")
    with pytest.raises(Refused, match="cycle"):
        cb.set_parent(a, b, reason="r")
    text = cb.render()
    assert text.splitlines()[0].startswith(ROOT_ID) and "\n    " + b in text


def test_retire_rules():
    cb, a, b, c = cb3()
    cb.set_parent(b, a, reason="r")
    with pytest.raises(Refused, match="children"):
        cb.retire(a, reason="r")
    cb.retire(b, reason="unused")
    assert cb.resolve(b) is None


def test_tags_limits_and_save_load(tmp_path):
    cb, a, b, c = cb3()
    t = Tags()
    with pytest.raises(Refused):
        t.set("x", [a, b, c, a], 0)
    t.set("x", [Tags.UNCODABLE], 0)
    cb.bump("review 1")
    p = tmp_path / "cb.json"
    cb.save(p)
    cb2 = Codebook.load(p)
    assert cb2.version == 1 and cb2.terms == cb.terms and cb2.add(P("crime", nearest=[a])) == "T004"


def test_dangling_rule_refs_and_set_rule():
    from induce.codebook import Codebook, Refused
    from induce.review import dangling_rule_refs
    import pytest
    cb = Codebook("Q?")
    base = dict(definition="d", include="i", distinct_test="t", parent="ROOT")
    a = cb.add(dict(base, label="Waiting times", exclude="Staff rudeness goes to Staff attitude; parking goes to the Parking term.", nearest=[]))
    b = cb.add(dict(base, label="Staff attitude", exclude="Concerns about a specific policy area go to that area's term.", nearest=[a]))
    named = [(r["term"], r["named"]) for r in dangling_rule_refs(cb)]
    assert named == [(a, "parking")]
    cb.set_rule(a, "exclude", "Staff rudeness goes to Staff attitude.", reason="no parking term")
    assert dangling_rule_refs(cb) == [] and cb.log[-1]["action"] == "set_rule"
    with pytest.raises(Refused):
        cb.set_rule(a, "label", "x", reason="")


def test_split_parts_may_name_each_other_and_the_old_term():
    """NHS run 1, review at 1,000: parts named the term being split and each other by NEW refs."""
    from induce.codebook import Codebook
    cb = Codebook("Q?")
    base = dict(definition="d", include="i", exclude="e", distinct_test="t", parent="ROOT")
    a = cb.add(dict(base, label="Waiting", nearest=[]))
    b = cb.add(dict(base, label="No suggestion", nearest=[a]))
    new = cb.split(b, [dict(base, ref="NEW1", label="Nothing to say", nearest=[b, "NEW2"]),
                       dict(base, ref="NEW2", label="Praise only", nearest=[b, "NEW1", a])], reason="two groups")
    assert cb.terms[new[0]]["nearest"] == [a]               # old term and forward ref dropped, fallback used
    assert cb.terms[new[1]]["nearest"] == [new[0], a]        # backward ref resolved
