"""Frozen H9 encoding of `map` and `test` for the confirmatory BES run (induce plan section 12).

The finished dev run's schema and vocabulary are frozen; each distinct map/test text is encoded once with the
re-encoding prompt (no new values), 50 per request. The primary tag of an answer is the value of FACET in the
first statement that fills it, or "none"; uncodable answers are UNCODABLE.

    INDUCE_DATASET=bes python -m qgraph.apply requests RUN FACET OUTDIR
    INDUCE_DATASET=bes python -m qgraph.apply apply RUN REPLY...
    INDUCE_DATASET=bes python -m qgraph.apply retry RUN OUTDIR
    INDUCE_DATASET=bes python -m qgraph.apply finish RUN
"""
import argparse, json, os
import numpy as np
from induce.data import CACHE, load_builder, norm_text, eval_splits as splits, eval_suffix
from .build import UNCODABLE, Q, Run, parse_reply, _vocab_text
from .prompts import REENCODE
from .review import _by_label

BATCH = 50


def _meta(run):
    return os.path.join(CACHE, "apply", f"h9_run{run.state['run']}{eval_suffix()}_meta.json")


def _answers():
    df = load_builder()
    sp = splits(df)
    df = df[sp.loc[df.aid].isin(["map", "test"]).to_numpy()].reset_index(drop=True)
    return df.assign(key=df.text.map(norm_text))


def _write(run, keys, first, out, start):
    s = run.schema
    fac = "\n".join(f"- {f['id']} ({f['cardinality']}): {f['name']}. {f['captures']} Test: {f['distinct_test']}" for f in s["facets"])
    rel = "\n".join(f"- {r['from']} --{r['name']}--> {r['to']}: {r['meaning']}" for r in s.get("relations", [])) or "(none)"
    vocab, batches, paths = _vocab_text(run), {}, []
    for b, i in enumerate(range(0, len(keys), BATCH)):
        local = {f"A{j + 1}": k for j, k in enumerate(keys[i:i + BATCH])}
        n = f"h9_{start + b:03d}"
        p = os.path.join(out, n + ".txt")
        open(p, "w").write(REENCODE.format(q=Q, intent=s["intent"], statement_rule=s["statement_rule"], facets=fac,
                                           relations=rel, vocab=vocab,
                                           answers="\n".join(f"{l}: {json.dumps(first[k], ensure_ascii=False)}" for l, k in local.items())))
        batches[n], paths = local, paths + [p]
    return batches, paths


def requests(run, facet, out, reuse=None, only=None):
    """reuse: an earlier meta file of a run with the same frozen vocabulary; its encodings are kept for texts it
    already encoded (plan section 13). only: re-request just the texts whose reused encoding used one of these
    "facet:value" ids (values retired by a split), keeping the rest."""
    df = _answers()
    first = dict(zip(df.key[::-1], df.text[::-1]))
    keys = sorted(df.key.unique())
    keys = [keys[i] for i in np.random.default_rng(20261204).permutation(len(keys))]
    old = {}
    if reuse:
        m0 = json.load(open(reuse))
        old = {k: m0["enc"][k] for k in keys if k in m0["enc"]}
        if only:
            old = {k: e for k, e in old.items()
                   if not (e != UNCODABLE and any(f"{f}:{t}" in only for s in e for f, t in s.items()))}
        keys = [k for k in keys if k not in old]
    batches, paths = _write(run, keys, first, out, 1)
    os.makedirs(os.path.dirname(_meta(run)), exist_ok=True)
    json.dump(dict(facet=facet, batches=batches, enc=old, rounds=1, reused_from=reuse, reused=len(old)), open(_meta(run), "w"))
    return paths


def apply(run, replies):
    m = json.load(open(_meta(run)))
    for r in replies:
        local = m["batches"][os.path.basename(r).split("_reply")[0]]
        try:
            data = parse_reply(open(r).read()).get("answers") or {}
        except Exception:
            data = {}
        for l, k in local.items():
            x = data.get(l)
            if x is None:
                continue
            if x == UNCODABLE or (isinstance(x, list) and x and x[0] == UNCODABLE):
                m["enc"][k] = UNCODABLE
                continue
            enc = []
            for s in x if isinstance(x, list) else [x]:
                if isinstance(s, dict):
                    v = {}
                    for f, t in s.items():
                        if f in run.cbs and isinstance(t, str):
                            res = run.cbs[f].resolve(t.partition(":")[2] if ":" in t else t) or _by_label(run.cbs[f], t)
                            if res:
                                v[f] = res
                    if v:
                        enc.append(v)
            if enc:
                m["enc"][k] = enc
    json.dump(m, open(_meta(run), "w"))
    allk = {k for b in m["batches"].values() for k in b.values()}
    print(f"h9 run {run.state['run']}: {len(m['enc'])} of {len(allk)} distinct texts encoded")


def retry(run, out):
    m = json.load(open(_meta(run)))
    df = _answers()
    first = dict(zip(df.key[::-1], df.text[::-1]))
    miss = sorted(({k for b in m["batches"].values() for k in b.values()} | set(df.key)) - set(m["enc"]))
    if not miss:
        return []
    batches, paths = _write(run, miss, first, out, len(m["batches"]) + 1)
    m["batches"].update(batches)
    m["rounds"] += 1
    json.dump(m, open(_meta(run), "w"))
    return paths


def finish(run):
    m = json.load(open(_meta(run)))
    df = _answers()
    f = m["facet"]

    def primary(enc):
        if enc is None or enc == UNCODABLE:
            return UNCODABLE
        return next((s[f] for s in enc if f in s), "none")
    tags = {a: [primary(m["enc"].get(k))] for a, k in zip(df.aid, df.key)}
    missing = sum(k not in m["enc"] for k in df.key.unique())
    json.dump(dict(method=f"h9_run{run.state['run']}{eval_suffix()}", facet=f, rounds=m["rounds"], missing_texts=missing, tags=tags,
                   labels={t["id"]: t["label"] for t in run.cbs[f].live()}),
              open(os.path.join(CACHE, "apply", f"h9_run{run.state['run']}{eval_suffix()}.json"), "w"))
    print(f"h9: {len(tags)} answers, {missing} distinct texts still missing (scored UNCODABLE)")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["requests", "apply", "retry", "finish"])
    ap.add_argument("run", type=int)
    ap.add_argument("rest", nargs="*")
    a = ap.parse_args(argv)
    run = Run(a.run).load()
    if a.cmd == "requests":
        print("\n".join(requests(run, a.rest[0], a.rest[1], a.rest[2] if len(a.rest) > 2 else None,
                                  a.rest[3].split(",") if len(a.rest) > 3 else None)))
    elif a.cmd == "apply":
        apply(run, a.rest)
    elif a.cmd == "retry":
        print("\n".join(retry(run, a.rest[0])))
    else:
        finish(run)


if __name__ == "__main__":
    main()
