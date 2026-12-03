"""Smoke test of the request/apply loop with scripted replies (no LLM)."""
import json, os, shutil
import pytest
from induce import build as B
from induce.data import CACHE

HAVE = os.path.exists(os.path.join(CACHE, "thresholds_dev.json"))


@pytest.mark.skipif(not HAVE, reason="needs fetched data and milestone-1 cache")
def test_scripted_loop_runs_and_governance_applies():
    n = 999
    d = os.path.join(CACHE, f"run_{n}")
    shutil.rmtree(d, ignore_errors=True)
    B.init(n, window=150, batch=60)
    run = B.Run(n).load()
    seed = {"terms": [
        {"ref": "NEW1", "label": "economy", "definition": "d", "include": "i", "exclude": "e", "parent": "ROOT",
         "nearest": [], "distinct_test": "t"},
        {"ref": "NEW2", "label": "public health", "definition": "d", "include": "i", "exclude": "e", "parent": "ROOT",
         "nearest": ["NEW1"], "distinct_test": "t"},
        {"ref": "NEW3", "label": "Economy", "definition": "dup", "include": "i", "exclude": "e", "parent": "ROOT",
         "nearest": ["NEW1"], "distinct_test": "t"}]}
    B.next_request(run)
    ev = B.apply_reply(run, json.dumps(seed))
    assert [e["event"] for e in ev] == ["added", "added", "refused"]
    steps = 0
    while True:
        run = B.Run(n).load()
        p = B.next_request(run)
        if p is None or run.state["pos"] >= 300 and run.state["pending"] and run.state["pending"]["kind"] == "tag":
            break
        pend = run.state["pending"]
        if pend["kind"] in ("tag", "retag"):
            ids = list(pend["meta"]["local"])
            reply = {"proposals": [{"ref": "NEW1", "label": f"other issue {steps}", "definition": "d", "include": "i",
                                    "exclude": "e", "parent": "ROOT", "nearest": ["T001"], "distinct_test": "t"}],
                     "tags": {a: (["T001"] if i % 2 else ["NEW1", "T002"]) for i, a in enumerate(ids)}}
        else:
            reply = {"merges": [{"id": k, "decision": "keep"} for k in pend["meta"]["merges"]], "splits": [],
                     "parents": [], "uncovered": []}
        B.apply_reply(run, "```json\n" + json.dumps(reply) + "\n```")
        steps += 1
        assert steps < 50
    run = B.Run(n).load()
    assert run.state["reviews"], "a review must have happened"
    assert all(t["terms"] for t in run.tags.tags.values())
    assert run.cb.version >= 2 and any(e["action"] == "refused" for e in run.cb.log)
    shutil.rmtree(d)


def test_forward_and_cyclic_refs_within_one_reply(tmp_path):
    """A proposal may name a NEW ref defined later in the same reply (pilot run 1, batch 002)."""
    from induce.codebook import Codebook
    from induce import build
    class R: pass
    run = R(); run.cb = Codebook("Q?")
    base = dict(definition="d", include="i", exclude="e", distinct_test="t", aliases=[])
    build._add_proposals(run, [dict(base, ref="NEW1", label="Economy", parent="ROOT", nearest=[])], "seed", {}, [])
    ev = []
    build._add_proposals(run, [
        dict(base, ref="NEW1", label="Cost of living", parent="T001", nearest=["T001", "NEW2"]),
        dict(base, ref="NEW2", label="Energy bills", parent="T001", nearest=["NEW1", "NEW3"]),
        dict(base, ref="NEW3", label="Fuel", parent="NEW2", nearest=["NEW2"]),
        dict(base, ref="NEW4", label="Housing", parent="ROOT", nearest=["NEW5"]),
        dict(base, ref="NEW5", label="Rents", parent="ROOT", nearest=["NEW4"]),
    ], "b", {}, ev)
    labels = {t["label"]: t for t in run.cb.terms.values()}
    refused = [e["label"] for e in ev if e["event"] == "refused"]
    assert sorted(refused) == ["Housing", "Rents"]       # a pure cycle with no live nearest term is still refused
    assert {"Cost of living", "Energy bills", "Fuel"} <= set(labels)
    assert labels["Fuel"]["parent"] == labels["Energy bills"]["id"]
    assert labels["Energy bills"]["nearest"] == [labels["Cost of living"]["id"]]   # unresolved NEW3 dropped


def test_unknown_new_ref_dropped_and_refused_uncovered_term_not_assigned():
    from induce.codebook import Codebook, Tags
    from induce import build
    class R: pass
    run = R(); run.cb = Codebook("Q?"); run.tags = Tags()
    base = dict(definition="d", include="i", exclude="e", distinct_test="t", aliases=[])
    build._add_proposals(run, [dict(base, ref="NEW1", label="Economy", parent="ROOT", nearest=[])], "seed", {}, [])
    ev, refmap = [], {}
    build._add_proposals(run, [dict(base, ref="NEWU", label="Unanswered", parent="ROOT", nearest=["NEW1", "T001"])], "review", refmap, ev)
    assert ev[0]["event"] == "added" and run.cb.terms[refmap["NEWU"]]["nearest"] == ["T001"]
    # a refused uncovered term (duplicate label) must not move the cluster to a fallback term
    run.state = dict(order=[], pos=0, last_review_pos=0, idle={}, history=[], terms_at_last_review=0, reviews=[], text_tag={})
    run.tags.set("x1", ["T001"], 1)
    meta = dict(uncovered={"U1": dict(n=1, aids=["x1"])}, merges={}, splits={}, parents={})
    build._finish_review(run, meta, {"uncovered": [{"id": "U1", "decision": "new", "term": dict(base, label="Economy", parent="ROOT", nearest=["T001"])}]})
    assert run.tags.tags["x1"]["terms"] == ["T001"]


def test_uncovered_decision_updates_text_cache():
    """NHS run 1: 'did not answer' was assigned at one review but later copies kept the old cached tag."""
    from induce.codebook import Codebook, Tags
    from induce import build
    class R: pass
    run = R(); run.cb = Codebook("Q?"); run.tags = Tags()
    base = dict(definition="d", include="i", exclude="e", distinct_test="t", aliases=[])
    build._add_proposals(run, [dict(base, ref="NEW1", label="No answer", parent="ROOT", nearest=[])], "seed", {}, [])
    run.state = dict(order=[], pos=0, last_review_pos=0, idle={}, history=[], terms_at_last_review=0, reviews=[],
                     text_tag={"did not answer": [Tags.UNCODABLE]})
    run.tags.set("x1", [Tags.UNCODABLE], 1)
    meta = dict(uncovered={"U1": dict(n=1, aids=["x1"], keys=["did not answer"])}, merges={}, splits={}, parents={})
    build._finish_review(run, meta, {"uncovered": [{"id": "U1", "decision": "assign", "term": "T001"}]})
    assert run.tags.tags["x1"]["terms"] == ["T001"] and run.state["text_tag"]["did not answer"] == ["T001"]
