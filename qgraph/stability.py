"""Schema stability (docs/plan_question_graph.md section 10.3 A).

Each facet of each replicate schema is embedded as "name: captures" (bge-small-en-v1.5, as H8).
For each pair of replicates, facets are matched one-to-one by cosine similarity (Hungarian).
The medoid replicate (highest mean matched similarity to the others; ties -> lower number) becomes
the run schema H9_schema_<ds>_v2.json.

    INDUCE_DATASET=anes python -m qgraph.stability --reps 5 --out docs/results/H9_anes_schema_stability
"""
import argparse, itertools, json, shutil

import numpy as np
from scipy.optimize import linear_sum_assignment

from induce.embed import Embedder
from .build import schema_path


def facet_text(f):
    return f"{f['name']}: {f['captures']}"


def match(a, b):
    """a, b: unit vectors (n x d), (m x d). Returns mean similarity of the one-to-one matching and the pairs."""
    sim = a @ b.T
    r, c = linear_sum_assignment(-sim)
    return float(sim[r, c].mean()), [(int(i), int(j), float(sim[i, j])) for i, j in zip(r, c)]


def medoid(mean_sim):
    """mean_sim: reps x reps matrix (diagonal ignored). Lowest index wins ties."""
    k = len(mean_sim)
    score = [(np.mean([mean_sim[i][j] for j in range(k) if j != i])) for i in range(k)]
    best = max(score)
    return next(i for i in range(k) if np.isclose(score[i], best)), score


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--out", required=True)
    ap.add_argument("--version", default="v2")
    a = ap.parse_args(argv)
    S = [json.load(open(schema_path(a.version, k))) for k in range(1, a.reps + 1)]
    emb = Embedder()
    V = [emb.encode([facet_text(f) for f in s["facets"]]) for s in S]
    k = len(S)
    M = [[1.0] * k for _ in range(k)]
    pairs = {}
    for i, j in itertools.permutations(range(k), 2):
        M[i][j], pairs[(i, j)] = match(V[i], V[j])
    m, score = medoid(M)
    rows = []
    for fi, f in enumerate(S[m]["facets"]):
        best = {}
        for j in range(k):
            if j == m:
                continue
            sim = V[m][fi] @ V[j].T
            hit = [p for p in pairs[(m, j)] if p[0] == fi]
            best[f"r{j + 1}"] = dict(best=S[j]["facets"][int(sim.argmax())]["id"], best_sim=round(float(sim.max()), 3),
                                     matched=S[j]["facets"][hit[0][1]]["id"] if hit else None,
                                     matched_sim=round(hit[0][2], 3) if hit else None)
        rows.append(dict(facet=f["id"], name=f["name"], others=best))
    out = dict(model="BAAI/bge-small-en-v1.5", embed_hashes=emb.hashes, reps=k,
               facets_per_schema=[len(s["facets"]) for s in S],
               relations_per_schema=[len(s.get("relations") or []) for s in S],
               mean_matched_similarity=[[round(x, 3) for x in r] for r in M],
               medoid_score=[round(x, 3) for x in score], medoid=f"r{m + 1}", medoid_facets=rows,
               schemas=[dict(rep=i + 1, intent=s["intent"],
                             facets=[dict(id=f["id"], name=f["name"], captures=f["captures"], cardinality=f["cardinality"],
                                          starters=[v["label"] for v in f.get("starter_values") or []]) for f in s["facets"]],
                             relations=[f"{r['from']} -{r['name']}-> {r['to']}" for r in s.get("relations") or []])
                        for i, s in enumerate(S)])
    json.dump(out, open(a.out + ".json", "w"), indent=1, ensure_ascii=False)
    sch = json.load(open(schema_path(a.version, m + 1)))
    sch["chosen_as"] = f"medoid of {k} replicates (plan section 10.3 A)"
    json.dump(sch, open(schema_path(a.version), "w"), indent=1, ensure_ascii=False)
    print(json.dumps({x: out[x] for x in ("facets_per_schema", "medoid_score", "medoid")}))


if __name__ == "__main__":
    main()
