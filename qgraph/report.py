"""Summarise an H9 run: schema, per-facet vocabularies, weighted graph, governance events, examples.

    INDUCE_DATASET=nhs python -m qgraph.report --run 1 --out docs/results/H9_nhs_pilot300

Writes <out>.json. Examples follow the rule and filters of analysis/h8_examples.py (both datasets public):
distinct texts whose FIRST statement uses the value, ranked by frequency, then shorter, at most 40 words,
with the same name / sensitive-content / safeguarding filters.
"""
import argparse, json, os, sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from analysis.h8_examples import MAX_WORDS, SENSITIVE, possible_name, unpublishable_ids  # noqa: E402
from induce.data import norm_text  # noqa: E402
from .build import UNCODABLE, Run, _dev, graph  # noqa: E402

PER_VALUE = 3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run = Run(a.run).load()
    st = run.state
    dev = _dev()
    text = dict(zip(dev.aid, dev.text))
    bad = unpublishable_ids()
    g = graph(run)

    # examples: first statement of the answer uses the value
    cand = {}
    for aid, enc in st["enc"].items():
        if enc == UNCODABLE or aid in bad:
            continue
        raw = str(text[aid]).strip()
        if len(raw.split()) > MAX_WORDS or possible_name(raw) or SENSITIVE.search(raw):
            continue
        for f, t in enc[0].items():
            t = run.cbs[f].resolve(t)
            if t:
                cand.setdefault((f, t), Counter())[raw] += 1
    examples = {f"{f}:{t}": [x for x, _ in sorted(c.items(), key=lambda kv: (-kv[1], len(kv[0]), kv[0]))[:PER_VALUE]]
                for (f, t), c in cand.items()}

    unc = Counter(norm_text(text[a]) for a, e in st["enc"].items() if e == UNCODABLE)
    vocab = {}
    for f, cb in run.cbs.items():
        vocab[f] = [dict(id=f"{f}:{t['id']}", label=t["label"], definition=t["definition"], include=t["include"],
                         exclude=t["exclude"], status=t["status"], introduced_by=t["introduced_by"], nearest=t["nearest"],
                         distinct_test=t["distinct_test"]) for t in cb.live()]
    log = [dict(facet=f, **e) for f, cb in run.cbs.items() for e in cb.log]
    n_stmt = Counter(len(e) for e in st["enc"].values() if e != UNCODABLE)
    out = dict(dataset=os.environ.get("INDUCE_DATASET", "bes"), run=a.run, answers=len(st["enc"]),
               schema=run.schema, vocab=vocab, graph=g, examples=examples,
               uncodable_top=[dict(text=k, n=v) for k, v in unc.most_common(15) if len(k.split()) <= 6],
               statements_per_answer=dict(sorted(n_stmt.items())), governance_log=log,
               steps=len(st["usage"]))
    json.dump(out, open(a.out + ".json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps(dict(answers=out["answers"], uncodable=g["uncodable"], statements=g["statements"],
                          per_answer=out["statements_per_answer"], log=Counter(e["action"] for e in log)), indent=1))


if __name__ == "__main__":
    main()
