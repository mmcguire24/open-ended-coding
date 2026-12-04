"""One example answer per relation of an H9 run, added to its results JSON as "edge_examples" (site: click a relation).

    INDUCE_DATASET=anes python -m qgraph.edge_examples docs/results/H9_anes_test2000.json [--apply]

Rule (fixed before any example was read):
- only relations with at least MIN_RESP respondents (a single-respondent relation would point at one person);
- candidates: answers with a statement that fills both ends with exactly these two values;
- the filters of qgraph/report.py (length, names, sensitive content, unpublishable answers);
- a quote already published as a value example of this run is preferred, since it has been read before; otherwise
  the most frequent wording, then the shorter, then alphabetical.
Without --apply it prints the new (not yet published) quotes for reading by hand and writes nothing.
"""
import argparse, json, os
from collections import Counter
from analysis.h8_examples import MAX_WORDS, SENSITIVE, unpublishable_ids
from .build import UNCODABLE, Run, _dev
from .report import _possible_name

MIN_RESP = 2


def build(path):
    r = json.load(open(path))
    assert os.environ.get("INDUCE_DATASET", "bes") == r["dataset"], "set INDUCE_DATASET to the results file's dataset"
    run = Run(r["run"]).load()
    assert len(run.state["enc"]) == r["answers"], "run state no longer matches the results file"
    dev = _dev()
    text = dict(zip(dev.aid, dev.text))
    bad = unpublishable_ids()
    published = {t for v in r["examples"].values() for t in v}
    rel = {x["id"]: x for x in run.schema.get("relations") or []}
    want = {(e["relation"], e["source"], e["target"]) for e in r["graph"]["edges"] if e["respondents"] >= MIN_RESP}
    cand = {}
    maxw = 80 if r["dataset"] == "cfpb_sl" else MAX_WORDS
    for aid, enc in run.state["enc"].items():
        if enc == UNCODABLE or aid in bad:
            continue
        raw = str(text[aid]).strip()
        if len(raw.split()) > maxw or _possible_name(raw, anes_names=True) or SENSITIVE.search(raw):
            continue
        keys = set()
        for s in enc:
            v = {f: run.cbs[f].resolve(t) for f, t in s.items()}
            for rid, x in rel.items():
                if v.get(x["from"]) and v.get(x["to"]):
                    k = (rid, f"{x['from']}:{v[x['from']]}", f"{x['to']}:{v[x['to']]}")
                    if k in want:
                        keys.add(k)
        for k in keys:
            cand.setdefault(k, Counter())[raw] += 1
    out, new = {}, {}
    for k, c in cand.items():
        best = sorted(c.items(), key=lambda kv: (kv[0] not in published, -kv[1], len(kv[0]), kv[0]))[0][0]
        out["|".join(k)] = best
        if best not in published:
            new["|".join(k)] = best
    return r, out, new, len(want)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--exclude", default="", help="file of edge keys whose quote failed the hand read (one per line)")
    a = ap.parse_args()
    r, out, new, n = build(a.path)
    if a.exclude and os.path.exists(a.exclude):
        for k in open(a.exclude).read().split("\n"):
            out.pop(k.strip(), None)
    if a.apply:
        r["edge_examples"] = out
        r["edge_examples_rule"] = f"relations with >= {MIN_RESP} respondents; see qgraph/edge_examples.py"
        json.dump(r, open(a.path, "w"), indent=1, ensure_ascii=False)
        print(f"{a.path}: {len(out)} of {n} relations have an example")
    else:
        print(json.dumps(dict(path=a.path, relations=n, with_example=len(out), new=len(new)), ensure_ascii=False))
        for k, t in new.items():
            print(f"{k}\t{t}")


if __name__ == "__main__":
    main()
