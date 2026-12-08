"""H12 flat baseline: a one-shot LLM codebook (B1 style) with exactly K = 22 categories, built from 500 random 2020 dev
party like/dislike answers, then used to tag the panel answers (2016 and 2020) of test panel respondents.

Deviation from the note (H12 baseline was the H8 governed codebook): the H8 multi-agent build was replaced by the
one-shot codebook B1, which matched or beat H8 on BES (docs/results/H8_H9_bes_confirm.md). K = 22 is the number of
level-1 entity classes used by >= 5 dev respondents in like/dislike answers (fixed on dev).

    python -m entities.flat build-request          python -m entities.flat build-apply
    python -m entities.flat tag-requests RUN AIDFILE   python -m entities.flat tag-apply RUN
"""
import json, os, sys
import numpy as np
from .data import OUT, QTEXT, LD, answers, splits
from .extract import _parse, _trim

K, N_BUILD, BATCH = 22, 500, 40
D = os.path.join(OUT, "flat")

BUILD = """Task: build a codebook for coding answers to four survey questions asked in the United States:
"Is there anything in particular that you like / don't like about the Democratic / Republican Party?"

Below are {n} answers drawn at random (each prefixed with the question it answers). Build a flat codebook of EXACTLY
{k} categories for coding ALL answers to these questions (not only these). Categories should describe what the
answer is about (topics, reasons, objects of praise or criticism), apply to any of the four questions, and be
distinct from each other. An answer may get several categories.

Reply with one JSON object: {{"categories": [{{"id": "C01", "label": "...", "include": "..."}}, ...]}} with exactly
{k} categories, ids C01 to C{k:02d}.

{items}
"""

TAG = """Task: code survey answers with a fixed codebook. The answers were given in the United States in {year}.

Codebook:
{codebook}

For each answer below, list every category id that applies (an empty list if none does).
Reply with one JSON object with every answer id as a key, for example {{"a1": ["C03", "C11"], "a2": []}}.

{items}
"""


def build_request():
    a = answers(2020)
    dev = set(splits()["dev"])
    a = a[a.rid.isin(dev) & a.q.isin(LD)]
    pick = np.random.default_rng(20261208).choice(len(a), N_BUILD, replace=False)
    items = "\n".join(f"- [{a.iloc[i].q}] {_trim(a.iloc[i].text)}" for i in sorted(pick))
    os.makedirs(D, exist_ok=True)
    open(os.path.join(D, "build_req.txt"), "w").write(BUILD.format(n=N_BUILD, k=K, items=items))


def build_apply():
    cb = _parse(open(os.path.join(D, "build_rep.json")).read())["categories"]
    assert len(cb) == K, len(cb)
    json.dump(cb, open(os.path.join(D, "codebook.json"), "w"), indent=1)
    print("\n".join(f"{c['id']} {c['label']}" for c in cb))


def tag_requests(run, aidfile):
    cb = json.load(open(os.path.join(D, "codebook.json")))
    cbt = "\n".join(f"{c['id']}: {c['label']} - {c['include']}" for c in cb)
    aids = [l.strip() for l in open(aidfile) if l.strip()]
    year = int(aids[0].split("_")[0])
    a = answers(year).set_index("aid").loc[aids]
    d = os.path.join(OUT, run, "req")
    os.makedirs(d, exist_ok=True)
    meta = {}
    for b in range(0, len(aids), BATCH):
        chunk = aids[b:b + BATCH]
        items = "\n".join(f"a{i + 1}. Question: {QTEXT[a.loc[x, 'q']]}\n    Answer: {_trim(a.loc[x, 'text'])}"
                          for i, x in enumerate(chunk))
        n = f"b{b // BATCH:04d}"
        open(os.path.join(d, n + ".txt"), "w").write(TAG.format(year=year, codebook=cbt, items=items))
        meta[n] = chunk
    json.dump(meta, open(os.path.join(OUT, run, "batches.json"), "w"))
    print(len(meta), "requests")


def tag_apply(run):
    ids = {c["id"] for c in json.load(open(os.path.join(D, "codebook.json")))}
    meta = json.load(open(os.path.join(OUT, run, "batches.json")))
    tags, bad = {}, []
    for n, chunk in meta.items():
        try:
            r = _parse(open(os.path.join(OUT, run, "rep", n + ".json")).read())
        except Exception:
            r = None
        if not isinstance(r, dict):
            bad.append(n)
            continue
        for i, aid in enumerate(chunk):
            v = r.get(f"a{i + 1}", [])
            tags[aid] = sorted({str(x) for x in v if str(x) in ids}) if isinstance(v, list) else []
    json.dump(tags, open(os.path.join(OUT, run, "tags.json"), "w"))
    print(len(tags), "answers tagged; bad", bad)


if __name__ == "__main__":
    c = sys.argv[1]
    {"build-request": lambda: build_request(), "build-apply": lambda: build_apply(),
     "tag-requests": lambda: tag_requests(sys.argv[2], sys.argv[3]), "tag-apply": lambda: tag_apply(sys.argv[2])}[c]()
