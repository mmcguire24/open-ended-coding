"""H9s: one split review over every facet of a finished H9 run (plan_inductive_codebook section 13).

    INDUCE_DATASET=bes python -m qgraph.splitrev copy SRC DST          # DST = a copy of run SRC
    INDUCE_DATASET=bes python -m qgraph.splitrev requests DST OUTDIR   # candidates -> one request per candidate
    INDUCE_DATASET=bes python -m qgraph.splitrev apply DST REPLY...    # accepted splits retire the old value

Candidates use H8's label-free rule (induce.review.split_candidates: >= 40 answers, >= 10 distinct texts,
weighted 2-means on bge-small embeddings, cosine silhouette >= 0.25). Each candidate goes to its own fresh call,
which sees the value, the facet's other values and up to 8 frequent texts per cluster. No dev re-encoding.
"""
import argparse, json, os, shutil
from induce.codebook import Refused, ROOT_ID
from induce.embed import embed_answers
from induce.review import split_candidates
from .build import UNCODABLE, Q, WORK, Run, _dev, parse_reply

PROMPT = """You are helping maintain a coding scheme for answers to an open-ended survey question.
Survey question: "{q}"

Reply with ONE JSON object and nothing else (no prose, no code fences). Do not use any tools.

The scheme has a facet "{facet}" ({facet_def}). One of its values is under review:
  {tid}: {label}. {definition}
  Include: {include}
  Exclude: {exclude}

The facet's other values (do not duplicate them):
{others}

The answers coded with {tid} fall into two groups by wording. The most frequent answer texts in each group:
Group A: {a}
Group B: {b}

Decide whether {tid} should stay one value ("keep") or be split into 2-4 narrower values ("split"). Split only if
the groups are different issues that a coder should tell apart, not different wordings of one issue. If you split,
the new values must together cover everything {tid} covered.
Each new value is an object with: "ref" ("NEW1", ...), "label" (2-5 words, not the label of any value above),
"definition" (one sentence), "include", "exclude", "nearest" (1-3 ids of the other values or NEW refs),
"distinct_test" (one line), "aliases" (list, may be empty).

Reply format: {{"decision": "keep" or "split", "parts": [ ...value objects, only if split... ], "reason": "..."}}
"""


class _Tags:
    def __init__(self, d):
        self.tags = d


def _meta(run):
    return os.path.join(run.dir, "splitrev_meta.json")


def copy(src, dst):
    d = os.path.join(WORK, f"run_{dst}")
    if os.path.exists(d):
        raise SystemExit(f"{d} exists")
    os.makedirs(d)
    st = json.load(open(os.path.join(WORK, f"run_{src}", "state.json")))
    st["run"], st["copied_from"] = dst, src
    json.dump(st, open(os.path.join(d, "state.json"), "w"), indent=1, ensure_ascii=False)
    print(f"run {dst} = copy of run {src}")


def requests(run, out, size_share=None, facet_only=None):
    """size_share (exploratory arm, plan section 13 run note 2): instead of the silhouette rule, every value of
    facet_only used by at least this share of coded dev answers is a candidate, with its 2-means groups."""
    dev = _dev()
    texts = dict(zip(dev.aid, dev.text))
    aids = [a for a, e in run.state["enc"].items() if e != UNCODABLE]
    E = embed_answers([texts[a] for a in aids])
    emb = dict(zip(aids, E))
    meta, paths = dict(candidates=[]), []
    for f, cb in run.cbs.items():
        tags = {}
        for a in aids:
            ts = [cb.resolve(s[f]) for s in run.state["enc"][a] if f in s]
            ts = [t for t in dict.fromkeys(ts) if t]
            if ts:
                tags[a] = {"terms": ts}
        if facet_only and f != facet_only:
            continue
        if size_share:
            import induce.review as R
            keep = R.SPLIT_SILHOUETTE
            R.SPLIT_SILHOUETTE = -1.0
            try:
                cands = [c for c in split_candidates(cb, _Tags(tags), list(tags), emb, texts) if c["n"] >= size_share * len(aids)]
            finally:
                R.SPLIT_SILHOUETTE = keep
        else:
            cands = split_candidates(cb, _Tags(tags), list(tags), emb, texts)
        for c in cands:
            t = cb.terms[c["term"]]
            others = "\n".join(f"  {x['id']}: {x['label']}. {x['definition']}" for x in cb.live() if x["id"] != t["id"])
            name = f"split_{f}_{t['id']}"
            p = os.path.join(out, name + ".txt")
            open(p, "w").write(PROMPT.format(q=Q, facet=f, facet_def=cb.terms[ROOT_ID]["definition"],
                                             tid=t["id"], label=t["label"], definition=t["definition"], include=t["include"],
                                             exclude=t["exclude"], others=others,
                                             a=json.dumps(c["examples"][0], ensure_ascii=False),
                                             b=json.dumps(c["examples"][1], ensure_ascii=False)))
            meta["candidates"].append(dict(name=name, facet=f, label=t["label"],
                                           **{k: c[k] for k in ("term", "n", "unique", "silhouette", "share_group0", "examples")}))
            paths.append(p)
    json.dump(meta, open(_meta(run), "w"), indent=1, ensure_ascii=False)
    print(f"{len(paths)} candidates", file=__import__("sys").stderr)
    return paths


def apply(run, replies):
    meta = json.load(open(_meta(run)))
    by = {c["name"]: c for c in meta["candidates"]}
    events = []
    for r in replies:
        c = by[os.path.basename(r).split("_reply")[0].replace(".txt", "").replace(".json", "")]
        try:
            d = parse_reply(open(r).read())
        except Exception as e:
            events.append(dict(candidate=c["name"], event="unparsed", why=str(e)))
            continue
        if d.get("decision") != "split":
            events.append(dict(candidate=c["name"], event="keep", reason=d.get("reason", "")))
            continue
        parts = d.get("parts") or []
        if not 2 <= len(parts) <= 4:
            events.append(dict(candidate=c["name"], event="split_refused", why=f"{len(parts)} parts"))
            continue
        cb = run.cbs[c["facet"]]
        try:
            new = cb.split(c["term"], parts, reason=d.get("reason", ""), evidence={k: c[k] for k in ("n", "silhouette")})
            events.append(dict(candidate=c["name"], event="split", term=c["term"], label=c["label"],
                               into=[dict(id=x, label=cb.terms[x]["label"]) for x in new], reason=d.get("reason", "")))
        except Refused as e:
            events.append(dict(candidate=c["name"], event="split_refused", why=str(e)))
    meta["events"] = events
    json.dump(meta, open(_meta(run), "w"), indent=1, ensure_ascii=False)
    run.state.setdefault("schema_events", []).append(dict(event="split_review", results=events))
    run.save()
    print(json.dumps(events, indent=1, ensure_ascii=False))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["copy", "requests", "apply"])
    ap.add_argument("run", type=int)
    ap.add_argument("rest", nargs="*")
    a = ap.parse_args(argv)
    if a.cmd == "copy":
        copy(a.run, int(a.rest[0]))
        return
    run = Run(a.run).load()
    if a.cmd == "requests":
        print("\n".join(requests(run, a.rest[0], float(a.rest[1]) if len(a.rest) > 1 else None,
                                  a.rest[2] if len(a.rest) > 2 else None)))
    else:
        apply(run, a.rest)


if __name__ == "__main__":
    main()
