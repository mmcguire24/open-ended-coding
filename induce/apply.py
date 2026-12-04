"""Frozen tagging of `map` and `test` with a finished codebook (plan section 5 step 5; section 12). Builder-side:
answer text only. Classification only: no new terms. Distinct texts are tagged once, 100 per request.

    python -m induce.apply requests NAME CODEBOOK OUTDIR    # writes OUTDIR/NAME_NNN.txt
    python -m induce.apply apply NAME REPLY...              # records tags; prints how many texts are still missing
    python -m induce.apply retry NAME OUTDIR                # one more request round for missing or invalid texts
    python -m induce.apply finish NAME                      # data/raw/induce/apply/NAME.json; still-missing -> UNCODABLE
"""
import argparse, json, os
import numpy as np
from .build import COMMON, parse_reply
from .codebook import Codebook, Tags
from .data import CACHE, QUESTION, load_builder, norm_text, eval_splits as splits

BATCH = 100
SPLITS = ("map", "test")
FROZEN = COMMON + """
Codebook (indented = narrower term; ids in front). It is FROZEN: use only these ids.
{codebook}

Task: tag each answer below.
- Give each answer 1-3 term ids from the codebook, most important first. Prefer the most specific term that fits.
- Use "UNCODABLE" only if no term fits at all or the answer is empty, unreadable or meaningless.
- Do not propose new terms.

Answers (id: text):
{answers}

Reply format: {{"tags": {{"a1": ["T001"], "a2": ["T004", "T002"], ...}}}}
Every answer id above must appear in "tags".
"""


def _dir():
    d = os.path.join(CACHE, "apply")
    os.makedirs(d, exist_ok=True)
    return d


def _meta_path(name):
    return os.path.join(_dir(), f"{name}_meta.json")


def _answers():
    df = load_builder()
    sp = splits(df)
    df = df[sp.loc[df.aid].isin(SPLITS).to_numpy()].reset_index(drop=True)
    return df.assign(key=df.text.map(norm_text))


def _write(name, cb, keys, out, start):
    paths, batches = [], {}
    for b, i in enumerate(range(0, len(keys), BATCH)):
        part = keys[i:i + BATCH]
        local = {f"a{j + 1}": k for j, k in enumerate(part)}
        n = f"{name}_{start + b:03d}"
        p = os.path.join(out, n + ".txt")
        open(p, "w").write(FROZEN.format(q=QUESTION, codebook=cb.render(),
                                         answers="\n".join(f"{x}: {k}" for x, k in local.items())))
        batches[n], paths = local, paths + [p]
    return paths, batches


def requests(name, cbpath, out, reuse=None):
    """reuse: an earlier run's NAME with the same frozen codebook; its tags are kept for texts it already tagged
    (plan section 13) and only new texts are requested."""
    cb = Codebook.load(cbpath)
    df = _answers()
    keys = sorted(df.key.unique())
    keys = [keys[i] for i in np.random.default_rng(20261204).permutation(len(keys))]
    old = {}
    if reuse:
        m0 = json.load(open(_meta_path(reuse)))
        assert m0["codebook"] == cbpath, "reuse needs the same frozen codebook"
        old = {k: m0["key_tags"][k] for k in keys if k in m0["key_tags"]}
        keys = [k for k in keys if k not in old]
    paths, batches = _write(name, cb, keys, out, 1)
    json.dump(dict(codebook=cbpath, batches=batches, key_tags=old, rounds=1, reused_from=reuse, reused=len(old)),
              open(_meta_path(name), "w"))
    return paths


def apply(name, replies):
    m = json.load(open(_meta_path(name)))
    cb = Codebook.load(m["codebook"])
    for r in replies:
        n = os.path.basename(r).split("_reply")[0].replace(".json", "")
        local = m["batches"][n]
        try:
            got = parse_reply(open(r).read()).get("tags") or {}
        except Exception:
            got = {}
        for x, k in local.items():
            ids = got.get(x)
            if not isinstance(ids, list) or not ids:
                continue
            if [str(i).upper() for i in ids] == [Tags.UNCODABLE]:
                m["key_tags"][k] = [Tags.UNCODABLE]
                continue
            res = [cb.resolve(str(i)) for i in ids[:3]]
            res = list(dict.fromkeys(t for t in res if t))
            if res:
                m["key_tags"][k] = res
    json.dump(m, open(_meta_path(name), "w"))
    allk = {k for b in m["batches"].values() for k in b.values()}
    print(f"{name}: {len(m['key_tags'])} of {len(allk)} distinct texts tagged")


def retry(name, out):
    m = json.load(open(_meta_path(name)))
    cb = Codebook.load(m["codebook"])
    allk = sorted({k for b in m["batches"].values() for k in b.values()} | set(m["key_tags"]))
    miss = [k for k in allk if k not in m["key_tags"]]
    if not miss:
        return []
    paths, batches = _write(name, cb, miss, out, len(m["batches"]) + 1)
    m["batches"].update(batches)
    m["rounds"] += 1
    json.dump(m, open(_meta_path(name), "w"))
    return paths


def finish(name):
    m = json.load(open(_meta_path(name)))
    df = _answers()
    tags = {a: m["key_tags"].get(k, [Tags.UNCODABLE]) for a, k in zip(df.aid, df.key)}
    missing = sum(k not in m["key_tags"] for k in df.key.unique())
    json.dump(dict(method=name, codebook=m["codebook"], rounds=m["rounds"], missing_texts=missing, tags=tags),
              open(os.path.join(_dir(), f"{name}.json"), "w"))
    print(f"{name}: {len(tags)} answers, {missing} distinct texts still missing (scored UNCODABLE)")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["requests", "apply", "retry", "finish"])
    ap.add_argument("name")
    ap.add_argument("rest", nargs="*")
    a = ap.parse_args(argv)
    if a.cmd == "requests":
        print("\n".join(requests(a.name, a.rest[0], a.rest[1], a.rest[2] if len(a.rest) > 2 else None)))
    elif a.cmd == "apply":
        apply(a.name, a.rest)
    elif a.cmd == "retry":
        print("\n".join(retry(a.name, a.rest[0])))
    else:
        finish(a.name)


if __name__ == "__main__":
    main()
