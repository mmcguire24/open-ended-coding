"""H8 build loop (plan section 5), driven by request/response files.

The LLM step is outside this module: `next` writes a self-contained request (the
full prompt text), something answers it (an API call, or a fresh agent that sees
only that text), and `apply` parses the reply, runs it through the codebook's
governance checks and advances the state. Every request and reply is kept.

  python -m induce.build init   --run 1 [--window 500] [--batch 100]
  python -m induce.build next   --run 1          # prints the request file to answer
  python -m induce.build apply  --run 1 FILE     # FILE holds the raw reply
  python -m induce.build status --run 1

State lives in data/raw/induce/run_<n>/ (gitignored: it holds answer text).
This module reads answers through load_builder() only; it never sees BES codes.
"""
import argparse, json, os, re, sys
from collections import Counter
import numpy as np

from .codebook import Codebook, Tags, Refused, ROOT_ID
from .data import CACHE, QUESTION, load_builder, splits, norm_text
from . import review as R

PROPOSAL_FIELDS = ("ref", "label", "definition", "include", "exclude", "parent", "nearest", "distinct_test")

# ------------------------------------------------------------------ prompts
COMMON = """You are helping build a codebook for answers to an open-ended survey question, starting from nothing but the question itself.
Survey question: "{q}"

Reply with ONE JSON object and nothing else (no prose, no code fences). Do not use any tools.
"""

TERM_SPEC = """Each proposed term is an object with these fields:
  "ref": a temporary id "NEW1", "NEW2", ... (unique within this reply)
  "label": short name (2-5 words)
  "definition": one sentence
  "include": what answers belong here
  "exclude": what similar-looking answers do NOT belong here (and where they go instead, if known)
  "parent": "ROOT" or the id of an existing term (or a NEW ref in this reply) that this term is a narrower case of
  "nearest": 1-3 ids of the most similar existing terms (existing ids or NEW refs); [] only if the codebook is empty
  "distinct_test": one line: the question that tells an answer in this term apart from its nearest terms
  "aliases": list of other names (may be empty)
"""

SEED = COMMON + """
Task: the codebook is empty. From the wording of the question alone (no answers are shown), propose AT MOST 5 broad top-level terms that the question implies answers will fall under. Keep them broad; narrower terms will be added later from real answers.
The first term has "nearest": []; every later term must list 1-3 earlier NEW refs as "nearest".

""" + TERM_SPEC + """
Reply format: {{"terms": [ ...term objects... ]}}
"""

TAG = COMMON + """
Current codebook (indented = narrower term; ids in front):
{codebook}

Task: tag each answer below.
- Give each answer 1-3 term ids, most important first. Prefer the most specific term that fits.
- Use existing terms whenever one fits. Propose a new term only when none fits; a new term must be a theme other respondents could share, not a paraphrase of one answer.
- Use "UNCODABLE" only for answers that are empty, unreadable or meaningless. Answers such as "don't know" or "nothing" are meaningful and should be tagged with a term (propose one if needed).
- You may tag answers with your own NEW refs.

""" + TERM_SPEC + """
Answers (id: text):
{answers}

Reply format: {{"proposals": [ ...term objects... ], "tags": {{"a1": ["T001"], "a2": ["NEW1", "T004"], ...}}}}
Every answer id above must appear in "tags".
"""

REVIEW = COMMON + """
Current codebook (indented = narrower term; ids in front):
{codebook}

Task: periodic review. Automatic checks on the tagged answers flagged the items below. Decide each one. Keep the codebook as simple as the answers allow, but do not merge themes that respondents clearly treat as different.

{items}

""" + TERM_SPEC + """
Reply format:
{{"merges":   [{{"id": "M1", "decision": "merge" or "keep", "into": "<surviving term id>", "reason": "..."}}],
 "splits":   [{{"id": "S1", "decision": "split" or "keep", "parts": [term objects, 2 or more, only if split], "reason": "..."}}],
 "parents":  [{{"id": "P1", "decision": "group" or "keep", "parent": "<existing id>" or a term object, "members": [ids to put under it], "reason": "..."}}],
 "uncovered":[{{"id": "U1", "decision": "new" or "assign" or "none", "term": term object (if new) or existing id (if assign), "reason": "..."}}],
 "rules":    [{{"id": "R1", "decision": "rewrite" or "keep", "text": "the full new rule text (if rewrite)", "reason": "..."}}]}}
Include one decision for every flagged item id. Use empty lists for sections with no items.
"""


# ------------------------------------------------------------------ state
class Run:
    def __init__(self, n):
        self.n = n
        self.dir = os.path.join(CACHE, f"run_{n}")
        self.req_dir = os.path.join(self.dir, "requests")
        self.rsp_dir = os.path.join(self.dir, "responses")

    def path(self, *p):
        return os.path.join(self.dir, *p)

    def load(self):
        self.state = json.load(open(self.path("state.json")))
        self.cb = Codebook.load(self.path("codebook.json"))
        t = json.load(open(self.path("tags.json")))
        self.tags = Tags()
        self.tags.tags, self.tags.retag = t["tags"], set(t["retag"])
        return self

    def save(self):
        json.dump(self.state, open(self.path("state.json"), "w"), indent=1)
        self.cb.save(self.path("codebook.json"))
        self.cb.save(self.path(f"codebook_v{self.cb.version}.json"))
        json.dump(dict(tags=self.tags.tags, retag=sorted(self.tags.retag)), open(self.path("tags.json"), "w"))


def _data():
    df = load_builder()
    s = splits(df)
    dev = df[s.loc[df.aid].to_numpy() == "dev"].reset_index(drop=True)
    return dev


def init(n, window, batch):
    run = Run(n)
    os.makedirs(run.req_dir, exist_ok=True)
    os.makedirs(run.rsp_dir, exist_ok=True)
    dev = _data()
    order = dev.aid.to_numpy()[np.random.default_rng(n).permutation(len(dev))].tolist()
    run.state = dict(run=n, window=window, batch=batch, order=order, pos=0, step=0, pending=None,
                     text_tag={}, reviews=[], idle={}, history=[], seeded=False, last_review_pos=0,
                     terms_at_last_review=0, usage=[])
    run.cb = Codebook(QUESTION)
    run.tags = Tags()
    run.save()
    print(f"run {n}: {len(order)} dev answers, window {window}, batch {batch} distinct texts")


# ------------------------------------------------------------------ request building
def _new_request(run, kind, prompt, meta):
    run.state["step"] += 1
    name = f"{run.state['step']:03d}_{kind}"
    path = os.path.join(run.req_dir, name + ".txt")
    open(path, "w").write(prompt)
    run.state["pending"] = dict(kind=kind, name=name, meta=meta, codebook_version=run.cb.version)
    run.save()
    return path


def _texts(dev):
    return dict(zip(dev.aid, dev.text))


def next_request(run):
    st = run.state
    if st["pending"]:
        return os.path.join(run.req_dir, st["pending"]["name"] + ".txt")
    if not st["seeded"]:
        return _new_request(run, "seed", SEED.format(q=QUESTION), {})
    dev = _data()
    text = _texts(dev)
    # retag queue first
    if run.tags.retag:
        # re-tag in batches of at most `batch` distinct texts, like ordinary tagging
        groups = {}
        for a in sorted(run.tags.retag):
            groups.setdefault(norm_text(text[a]), []).append(a)
        keys = list(groups)[:st["batch"]]
        aids = [a for k in keys for a in groups[k]]
        return _tag_request(run, aids, text, retag=True)
    # review due?
    if st["pos"] - st["last_review_pos"] >= st["window"]:
        return _review_request(run, dev, text)
    if st["pos"] >= len(st["order"]):
        return None
    # next tag batch: walk the order; already-seen texts are tagged from cache
    new_keys, aids_batch = [], []
    pos = st["pos"]
    stop = min(len(st["order"]), st["last_review_pos"] + st["window"])
    while pos < stop and len(new_keys) < st["batch"]:
        a = st["order"][pos]
        k = norm_text(text[a])
        cached = st["text_tag"].get(k)
        res = None if cached is None else [x if x == Tags.UNCODABLE else run.cb.resolve(x) for x in cached]
        if res is not None and all(res):
            res = list(dict.fromkeys(res))
            st["text_tag"][k] = res
            run.tags.set(a, res, run.cb.version)
        else:
            if k not in new_keys:
                new_keys.append(k)
            aids_batch.append(a)
        pos += 1
    st["pos"] = pos
    if not new_keys:
        run.save()
        return next_request(run)
    return _tag_request(run, aids_batch, text, retag=False)


def _tag_request(run, aids, text, retag):
    keys = list(dict.fromkeys(norm_text(text[a]) for a in aids))
    local = {f"a{i + 1}": k for i, k in enumerate(keys)}
    answers = "\n".join(f"{i}: {k}" for i, k in local.items())
    prompt = TAG.format(q=QUESTION, codebook=run.cb.render(), answers=answers)
    return _new_request(run, "retag" if retag else "tag", prompt, dict(local=local, aids=aids))


def _review_request(run, dev, text):
    st = run.state
    seen = st["order"][:st["pos"]]
    from .embed import embed_answers
    E = embed_answers([text[a] for a in seen])
    emb = dict(zip(seen, E))
    th = json.load(open(os.path.join(CACHE, "thresholds_dev.json")))
    cb, tags = run.cb, run.tags
    promote, retire = R.promote_retire(cb, tags, seen, st["idle"])
    merges = R.merge_candidates(cb, tags, seen, emb, merge_cos=th["merge_cos"])
    splits_ = R.split_candidates(cb, tags, seen, emb, text)
    unc, pool = R.uncovered_clusters(cb, tags, seen, emb, text, uncovered_cos=th["uncovered_cos"])
    parents = R.parent_candidates(cb, tags, seen, emb, parent_cos=th["parent_cos"])
    # automatic part: promote / retire by rule
    for p in promote:
        cb.promote(p["term"], evidence=dict(uses=p["uses"], window_end=st["pos"]))
    for r in retire:
        cb.retire(r["term"], reason="unused provisional term", evidence=r)
    counts = Counter(x for a in seen if a in tags.tags for x in tags.tags[a]["terms"])

    def ex(tid, k=5):
        ks = Counter(norm_text(text[a]) for a in seen if a in tags.tags and tid in tags.tags[a]["terms"])
        return [t for t, _ in ks.most_common(k)]
    items, meta = [], dict(merges={}, splits={}, parents={}, uncovered={}, auto=dict(promote=promote, retire=retire),
                           pool=pool)
    if merges:
        items.append("MERGE CANDIDATES (similar answers or often tagged together):")
        for i, m in enumerate(merges[:10], 1):
            k = f"M{i}"
            meta["merges"][k] = m
            items.append(f"{k}: {m['a']} '{cb.terms[m['a']]['label']}' ({counts[m['a']]} answers, e.g. {ex(m['a'])}) vs "
                         f"{m['b']} '{cb.terms[m['b']]['label']}' ({counts[m['b']]} answers, e.g. {ex(m['b'])}); "
                         f"similarity {m['cos']}, overlap {m['jaccard']}")
    if splits_:
        items.append("SPLIT CANDIDATES (answers under one term form two separate groups):")
        for i, s in enumerate(splits_[:10], 1):
            k = f"S{i}"
            meta["splits"][k] = {x: s[x] for x in ("term", "n", "unique", "silhouette", "share_group0")}
            items.append(f"{k}: {s['term']} '{cb.terms[s['term']]['label']}' ({s['n']} answers). Group A: {s['examples'][0]}; "
                         f"Group B: {s['examples'][1]}")
    if parents:
        items.append("POSSIBLE SHARED PARENTS (top-level terms whose answers are close):")
        for i, p in enumerate(parents[:10], 1):
            k = f"P{i}"
            meta["parents"][k] = p
            items.append(f"{k}: " + ", ".join(f"{t} '{cb.terms[t]['label']}'" for t in p["terms"]))
    if unc:
        items.append("UNCOVERED ANSWERS (not close to any term, or marked UNCODABLE):")
        for i, u in enumerate(unc[:10], 1):
            k = f"U{i}"
            meta["uncovered"][k] = dict(n=u["n"], aids=u["aids"], keys=sorted({norm_text(text[a]) for a in u["aids"]}))
            items.append(f"{k}: {u['n']} answers, e.g. {u['examples']}")
    rules = R.dangling_rule_refs(cb)
    meta["rules"] = {}
    if rules:
        items.append("RULE REFERENCES (an include/exclude rule sends answers to a term name that is not in the codebook; "
                     "rewrite the rule to name an existing term, or keep it if the name is meant as plain description):")
        for i, r in enumerate(rules[:15], 1):
            k = f"R{i}"
            meta["rules"][k] = r
            items.append(f"{k}: {r['term']} '{cb.terms[r['term']]['label']}' {r['field']} rule names '{r['named']}'. "
                         f"Current rule: \"{r['rule']}\"")
    meta["window_end"] = st["pos"]
    if not items:
        _finish_review(run, meta, {})
        return next_request(run)
    prompt = REVIEW.format(q=QUESTION, codebook=cb.render(), items="\n".join(items))
    return _new_request(run, "review", prompt, meta)


# ------------------------------------------------------------------ applying replies
def parse_reply(raw):
    s = raw.strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s)
    i, j = s.find("{"), s.rfind("}")
    if i < 0 or j < 0:
        raise ValueError("no JSON object in reply")
    return json.loads(s[i:j + 1])


def _add_proposals(run, proposals, introduced_by, refmap, events):
    """Add proposals in order; NEW refs resolve to new or existing ids. Refused proposals
    map to their first resolvable nearest term (or stay unmapped) and are logged.
    Forward references within one reply (a nearest or parent that is a NEW ref defined later
    in the same reply) are allowed: such proposals wait until their refs exist; a nearest
    ref that never resolves (e.g. a cycle) is dropped if another nearest term remains."""
    pending_refs = {p.get("ref") for p in proposals if p.get("ref")}
    queue = list(proposals)
    while queue:
        waiting = []
        for p in queue:
            later = pending_refs - set(refmap) - {p.get("ref")}
            if p.get("parent") in later or (p.get("nearest") and set(p.get("nearest")) <= later):
                waiting.append(p)
        if len(waiting) == len(queue):          # no progress (a cycle): add the first one anyway
            waiting = queue[1:]
        ready = [p for p in queue if not any(p is w for w in waiting)]
        for p in ready:
            later = pending_refs - set(refmap) - {p.get("ref")}
            p = dict(p, nearest=[x for x in p.get("nearest", []) if x not in later])
            _add_one(run, p, introduced_by, refmap, events)
        queue = waiting


def _add_one(run, p, introduced_by, refmap, events):
    ref = p.get("ref")
    p = dict(p)
    p["parent"] = refmap.get(p.get("parent"), p.get("parent")) or ROOT_ID
    if p["parent"] == "ROOT":
        p["parent"] = ROOT_ID
    p["nearest"] = [refmap.get(x, x) for x in p.get("nearest", [])
                    if refmap.get(x, x) and not (isinstance(x, str) and x.upper().startswith("NEW") and x not in refmap)]
    if not p["nearest"] and p["parent"] != ROOT_ID:
        p["nearest"] = [p["parent"]]          # a narrower term is at least near its parent
    p["aliases"] = [a for a in p.get("aliases", []) if isinstance(a, str)]
    try:
        tid = run.cb.add({k: p.get(k, "") if k != "nearest" else p["nearest"] for k in PROPOSAL_FIELDS[1:]} |
                         {"aliases": p["aliases"]}, introduced_by=introduced_by)
        refmap[ref] = tid
        events.append(dict(event="added", ref=ref, term=tid, label=p.get("label")))
    except Refused as e:
        owner = run.cb._label_owner(p.get("label", "")) if p.get("label") else None
        fallback = owner or next((x for x in p["nearest"] if run.cb.resolve(x)), None)
        refmap[ref] = run.cb.resolve(fallback) if fallback else None
        events.append(dict(event="refused", ref=ref, label=p.get("label"), why=str(e), mapped_to=refmap[ref]))
        run.cb._log("refused", label=p.get("label"), why=str(e), mapped_to=refmap[ref], introduced_by=introduced_by)


def apply_reply(run, raw):
    st = run.state
    pend = st["pending"]
    if not pend:
        raise SystemExit("nothing pending")
    open(os.path.join(run.rsp_dir, pend["name"] + ".txt"), "w").write(raw)
    data = parse_reply(raw)
    events = []
    kind, meta = pend["kind"], pend["meta"]
    if kind == "seed":
        refmap = {}
        _add_proposals(run, data.get("terms", [])[:5], "seed", refmap, events)
        for tid in list(refmap.values()):
            if tid and run.cb.terms[tid]["status"] == "provisional":
                run.cb.promote(tid, evidence="seed term")
        st["seeded"] = True
        run.cb.bump("seed")
    elif kind in ("tag", "retag"):
        refmap = {}
        _add_proposals(run, data.get("proposals", []), f"{pend['name']}", refmap, events)
        local, out = meta["local"], data.get("tags", {})
        text_tag = {}
        for lid, key in local.items():
            raw_ids = out.get(lid) or []
            ids = []
            for x in raw_ids[:3]:
                if x == Tags.UNCODABLE:
                    ids = [Tags.UNCODABLE]
                    break
                r = run.cb.resolve(refmap.get(x, x)) if refmap.get(x, x) else None
                if r and r != ROOT_ID and r not in ids:
                    ids.append(r)
                elif not r:
                    events.append(dict(event="bad_tag", answer=lid, tag=x))
            if not ids:
                events.append(dict(event="untagged", answer=lid))
                continue                          # not in the reply: re-ask, do not guess
            text_tag[key] = ids
        dev_text = _texts(_data())
        for a in meta["aids"]:
            k = norm_text(dev_text[a])
            if k in text_tag:
                run.tags.set(a, text_tag[k], run.cb.version)
            else:
                run.tags.retag.add(a)
        st["text_tag"].update(text_tag)
    elif kind == "review":
        _finish_review(run, meta, data, events)
    st["usage"].append(dict(step=pend["name"], events=len(events)))
    json.dump(events, open(os.path.join(run.rsp_dir, pend["name"] + "_events.json"), "w"), indent=1)
    st["pending"] = None
    run.save()
    return events


def _finish_review(run, meta, data, events=None):
    events = [] if events is None else events
    cb, st = run.cb, run.state
    for d in data.get("merges", []):
        m = meta["merges"].get(d.get("id"))
        if m and d.get("decision") == "merge":
            into = d.get("into") if d.get("into") in (m["a"], m["b"]) else m["a"]
            old = m["b"] if into == m["a"] else m["a"]
            try:
                cb.merge(old, into, reason=d.get("reason", ""), evidence=m)
                events.append(dict(event="merged", old=old, into=into))
            except Refused as e:
                events.append(dict(event="merge_refused", item=d.get("id"), why=str(e)))
    for d in data.get("splits", []):
        s = meta["splits"].get(d.get("id"))
        if s and d.get("decision") == "split" and cb.resolve(s["term"]) == s["term"]:
            parts = [dict(p, aliases=p.get("aliases", [])) for p in d.get("parts", [])]
            try:
                new = cb.split(s["term"], parts, reason=d.get("reason", ""), evidence=s)
                events.append(dict(event="split", term=s["term"], into=new))
            except Refused as e:
                events.append(dict(event="split_refused", item=d.get("id"), why=str(e)))
    for d in data.get("parents", []):
        p = meta["parents"].get(d.get("id"))
        if not p or d.get("decision") != "group":
            continue
        parent = d.get("parent")
        if isinstance(parent, dict):
            refmap = {}
            n_before = len(cb.terms)
            _add_proposals(run, [dict(parent, ref="NEWP")], "review", refmap, events)
            parent = refmap.get("NEWP") if len(cb.terms) > n_before else None
        parent = cb.resolve(parent) if parent else None
        for t in d.get("members", p["terms"]):
            if parent and cb.resolve(t) == t and t != parent:
                try:
                    cb.set_parent(t, parent, reason=d.get("reason", ""), evidence=p)
                    events.append(dict(event="reparented", term=t, parent=parent))
                except Refused as e:
                    events.append(dict(event="parent_refused", term=t, why=str(e)))
    for d in data.get("uncovered", []):
        u = meta["uncovered"].get(d.get("id"))
        if not u:
            continue
        target = None
        if d.get("decision") == "new" and isinstance(d.get("term"), dict):
            refmap = {}
            n_before = len(run.cb.terms)
            _add_proposals(run, [dict(d["term"], ref="NEWU")], "review", refmap, events)
            target = refmap.get("NEWU") if len(run.cb.terms) > n_before else None   # refused: leave answers as they are
        elif d.get("decision") == "assign" and isinstance(d.get("term"), str):
            target = cb.resolve(d["term"])
        if target:
            for a in u["aids"]:
                run.tags.set(a, [target], cb.version)
            for k in u.get("keys", []):          # later copies of the same text get the same code
                st["text_tag"][k] = [target]
            events.append(dict(event="uncovered_tagged", item=d.get("id"), term=target, n=len(u["aids"])))
    for d in data.get("rules", []):
        r = meta.get("rules", {}).get(d.get("id"))
        if r and d.get("decision") == "rewrite" and cb.resolve(r["term"]) == r["term"]:
            try:
                cb.set_rule(r["term"], r["field"], d.get("text", ""), reason=d.get("reason", ""), evidence=dict(named=r["named"]))
                events.append(dict(event="rule_rewritten", term=r["term"], field=r["field"]))
            except Refused as e:
                events.append(dict(event="rule_refused", item=d.get("id"), why=str(e)))
    run.tags.resolve_all(cb)
    # idle counts for provisional terms, saturation history
    seen = st["order"][:st["pos"]]
    window = st["order"][st["last_review_pos"]:st["pos"]]
    used = Counter(x for a in window if a in run.tags.tags for x in run.tags.tags[a]["terms"])
    for t in cb.live():
        st["idle"][t["id"]] = 0 if used[t["id"]] else st["idle"].get(t["id"], 0) + 1
    n_active = sum(t["status"] == "active" for t in cb.live())
    st["history"].append([len(window), max(0, n_active - st["terms_at_last_review"])])
    st["terms_at_last_review"] = n_active
    st["last_review_pos"] = st["pos"]
    st["reviews"].append(dict(window_end=st["pos"], version=cb.version + 1, flagged={k: len(v) for k, v in meta.items()
                                                                                     if isinstance(v, dict)},
                              saturated=R.saturated(st["history"])))
    cb.bump(f"review at {st['pos']} answers")
    # cached text tags must follow merges; texts whose tag hit a split/retired term are re-tagged
    for k, ids in list(st["text_tag"].items()):
        res = [x if x == Tags.UNCODABLE else cb.resolve(x) for x in ids]
        if all(res):
            st["text_tag"][k] = list(dict.fromkeys(res))
        else:
            del st["text_tag"][k]


def status(run):
    st, cb = run.state, run.cb
    live = cb.live()
    print(f"run {st['run']}: answers {st['pos']}/{len(st['order'])}, codebook v{cb.version}, "
          f"{sum(t['status']=='active' for t in live)} active + {sum(t['status']=='provisional' for t in live)} provisional terms, "
          f"retag queue {len(run.tags.retag)}, pending {st['pending']['name'] if st['pending'] else None}")
    c = run.tags.counts()
    print(f"tagged answers {len(run.tags.tags)}, UNCODABLE {c.get(Tags.UNCODABLE, 0)}")
    print(cb.render())


def calibrate():
    """Embed every dev answer and write label-free thresholds (plan deviation 2) to CACHE/thresholds_dev.json."""
    from .embed import embed_answers, _fetch, MODEL, REVISION, MAX_LEN
    dev = _data()
    X = embed_answers(dev.text.tolist())
    th = R.calibrate(X, keys=[norm_text(t) for t in dev.text])
    th.update(model=MODEL, revision=REVISION, max_len=MAX_LEN, files=_fetch(), dev_answers=len(dev),
              quantiles=R.CALIBRATION_QUANTILES)
    json.dump(th, open(os.path.join(CACHE, "thresholds_dev.json"), "w"), indent=1)
    print(json.dumps(th, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["calibrate", "init", "next", "apply", "status"])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--window", type=int, default=500)
    ap.add_argument("--batch", type=int, default=100)
    ap.add_argument("--stop-at", type=int, default=None, help="stop after this many answers (pilot)")
    a = ap.parse_args(argv)
    if a.cmd == "calibrate":
        return calibrate()
    if a.cmd == "init":
        return init(a.run, a.window, a.batch)
    run = Run(a.run).load()
    if a.cmd == "next":
        if a.stop_at is not None and run.state["pos"] >= a.stop_at and run.state["last_review_pos"] >= a.stop_at \
                and not run.tags.retag and not run.state["pending"]:
            print("STOP")
            return
        p = next_request(run)
        print(p if p else "DONE")
    elif a.cmd == "apply":
        ev = apply_reply(run, open(a.file).read())
        print(json.dumps(Counter(e["event"] for e in ev)))
    else:
        status(run)


if __name__ == "__main__":
    main()
