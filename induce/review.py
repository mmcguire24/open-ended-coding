"""Local candidate detection for the periodic review (plan section 5, step 3).

Nothing here calls an LLM. Each detector returns candidates with the numbers that
flagged them; the build loop sends only flagged items to the LLM for a decision and
logs the numbers as evidence. Thresholds are the plan's pre-stated values.

Embeddings are unit vectors (induce.embed), so cosine similarity is a dot product.
Identical answers are collapsed to unique texts for clustering, with their counts
kept as weights, so a phrase given by 500 people does not look like 500 points.
"""
import re
from collections import Counter, defaultdict
import numpy as np

from .codebook import Tags, ROOT_ID

PROMOTE_MIN_USES = 3
RETIRE_AFTER_IDLE_REVIEWS = 2
MERGE_COS = 0.85
MERGE_JACCARD = 0.5
SPLIT_MIN_ANSWERS = 40
SPLIT_MIN_UNIQUE = 10
SPLIT_SILHOUETTE = 0.25
UNCOVERED_COS = 0.60
UNCOVERED_MIN_CLUSTER = 10
PARENT_COS = 0.75
SATURATION_NEW_PER_1000 = 2

# The cosine thresholds above are for synthetic tests only. On real data they are replaced
# by quantiles of the similarity between random pairs of distinct dev answers (calibrate()),
# because sentence-embedding models differ in scale: with bge-small, unrelated answers
# already score about 0.56 (median). Label-free, dev split only.
CALIBRATION_QUANTILES = dict(merge_cos=0.97, parent_cos=0.85, uncovered_cos=0.90)


def calibrate(X, keys=None, seed=0, n_pairs=20000):
    """Thresholds from random pairs of rows of X (unit vectors). keys: optional normalised
    texts, so pairs of identical answers are skipped. Returns dict of thresholds + quantiles."""
    rng = np.random.default_rng(seed)
    i, j = rng.integers(0, len(X), (2, n_pairs))
    keep = i != j if keys is None else np.asarray(keys)[i] != np.asarray(keys)[j]
    sims = (X[i] * X[j]).sum(1)[keep]
    out = {k: round(float(np.quantile(sims, q)), 4) for k, q in CALIBRATION_QUANTILES.items()}
    out["random_pair_quantiles"] = {str(q): round(float(np.quantile(sims, q)), 4) for q in (.05, .25, .5, .75, .9, .95, .99)}
    out["pairs"] = int(keep.sum())
    return out


def _members(tags, aids):
    """term -> list of answer ids carrying it (any position)."""
    m = defaultdict(list)
    for a in aids:
        t = tags.tags.get(a)
        if t:
            for x in t["terms"]:
                m[x].append(a)
    return m


def centroids(cb, tags, aids, emb_of):
    """Unit-length centroid per live term, from the answers tagged with it."""
    out = {}
    for tid, members in _members(tags, aids).items():
        if tid == Tags.UNCODABLE or cb.resolve(tid) != tid:
            continue
        v = np.mean([emb_of[a] for a in members], axis=0)
        out[tid] = v / (np.linalg.norm(v) or 1.0)
    return out


def promote_retire(cb, tags, aids, idle_reviews):
    """Provisional terms with >= PROMOTE_MIN_USES answers -> promote. Provisional terms with
    no new use for RETIRE_AFTER_IDLE_REVIEWS reviews -> retire. idle_reviews: term -> count."""
    uses = Counter(x for a in aids if a in tags.tags for x in tags.tags[a]["terms"])
    promote = [dict(term=t["id"], uses=uses[t["id"]]) for t in cb.live()
               if t["status"] == "provisional" and uses[t["id"]] >= PROMOTE_MIN_USES]
    retire = [dict(term=t["id"], uses=uses[t["id"]], idle_reviews=idle_reviews.get(t["id"], 0)) for t in cb.live()
              if t["status"] == "provisional" and uses[t["id"]] < PROMOTE_MIN_USES
              and idle_reviews.get(t["id"], 0) >= RETIRE_AFTER_IDLE_REVIEWS and not cb.children(t["id"])]
    return promote, retire


def merge_candidates(cb, tags, aids, emb_of, merge_cos=MERGE_COS):
    cen = centroids(cb, tags, aids, emb_of)
    mem = {k: set(v) for k, v in _members(tags, aids).items() if k in cen}
    ids = sorted(cen)
    out = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if b in cb.ancestors(a) or a in cb.ancestors(b):
                continue                       # parent-child overlap is expected
            cos = float(cen[a] @ cen[b])
            jac = len(mem[a] & mem[b]) / len(mem[a] | mem[b])
            if cos >= merge_cos or jac >= MERGE_JACCARD:
                out.append(dict(a=a, b=b, cos=round(cos, 3), jaccard=round(jac, 3), n_a=len(mem[a]), n_b=len(mem[b])))
    return sorted(out, key=lambda d: -max(d["cos"], d["jaccard"]))


def _weighted_unique(aids, texts_of, emb_of):
    from .data import norm_text
    groups = defaultdict(list)
    for a in aids:
        groups[norm_text(texts_of[a])].append(a)
    keys = sorted(groups)
    X = np.stack([emb_of[groups[k][0]] for k in keys])
    w = np.array([len(groups[k]) for k in keys], dtype=float)
    return keys, groups, X, w


def split_candidates(cb, tags, aids, emb_of, texts_of, seed=0):
    """Terms whose answers fall cleanly into two groups (weighted 2-means, silhouette on unique texts)."""
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score
    out = []
    for tid, members in _members(tags, aids).items():
        if tid in (Tags.UNCODABLE, ROOT_ID) or cb.resolve(tid) != tid or len(members) < SPLIT_MIN_ANSWERS:
            continue
        keys, groups, X, w = _weighted_unique(members, texts_of, emb_of)
        if len(keys) < SPLIT_MIN_UNIQUE:
            continue
        km = KMeans(2, n_init=10, random_state=seed).fit(X, sample_weight=w)
        if min(np.bincount(km.labels_)) < 2:
            continue
        sil = float(silhouette_score(X, km.labels_, metric="cosine"))
        if sil >= SPLIT_SILHOUETTE:
            ex = {g: [keys[i] for i in np.argsort(-w * (km.labels_ == g))[:8] if km.labels_[i] == g] for g in (0, 1)}
            share = float(w[km.labels_ == 0].sum() / w.sum())
            out.append(dict(term=tid, n=len(members), unique=len(keys), silhouette=round(sil, 3),
                            share_group0=round(share, 3), examples=ex))
    return sorted(out, key=lambda d: -d["silhouette"])


def uncovered_clusters(cb, tags, aids, emb_of, texts_of, uncovered_cos=UNCOVERED_COS):
    """Answers tagged UNCODABLE, or whose best centroid similarity < uncovered_cos, clustered
    (agglomerative, cosine, average linkage, distance threshold 1 - uncovered_cos)."""
    from sklearn.cluster import AgglomerativeClustering
    cen = centroids(cb, tags, aids, emb_of)
    C = np.stack(list(cen.values())) if cen else None
    pool = []
    for a in aids:
        t = tags.tags.get(a)
        if t is None:
            continue
        if t["terms"] == [Tags.UNCODABLE] or C is None or float((C @ emb_of[a]).max()) < uncovered_cos:
            pool.append(a)
    if len(pool) < UNCOVERED_MIN_CLUSTER:
        return [], len(pool)
    keys, groups, X, w = _weighted_unique(pool, texts_of, emb_of)
    if len(keys) == 1:
        lab = np.zeros(1, int)
    else:
        lab = AgglomerativeClustering(n_clusters=None, metric="cosine", linkage="average",
                                      distance_threshold=1 - uncovered_cos).fit_predict(X)
    out = []
    for g in np.unique(lab):
        idx = np.where(lab == g)[0]
        n = int(w[idx].sum())
        if n >= UNCOVERED_MIN_CLUSTER:
            top = [keys[i] for i in idx[np.argsort(-w[idx])][:10]]
            out.append(dict(n=n, unique=len(idx), examples=top, aids=[a for i in idx for a in groups[keys[i]]]))
    return sorted(out, key=lambda d: -d["n"]), len(pool)


def parent_candidates(cb, tags, aids, emb_of, parent_cos=PARENT_COS):
    """Groups of root-level terms whose centroids are mutually close (average linkage,
    cosine >= parent_cos): candidates for a shared parent."""
    from sklearn.cluster import AgglomerativeClustering
    cen = centroids(cb, tags, aids, emb_of)
    top = [t for t in cb.children(ROOT_ID) if t in cen]
    if len(top) < 2:
        return []
    X = np.stack([cen[t] for t in top])
    lab = AgglomerativeClustering(n_clusters=None, metric="cosine", linkage="average",
                                  distance_threshold=1 - parent_cos).fit_predict(X)
    groups = [[top[i] for i in np.where(lab == g)[0]] for g in np.unique(lab)]
    return [dict(terms=g, labels=[cb.terms[t]["label"] for t in g]) for g in groups if len(g) >= 2]


def saturated(history):
    """history: list of (answers_seen_in_window, new_active_terms_in_window), one per review.
    True when the last two windows each add fewer than SATURATION_NEW_PER_1000 per 1,000 answers."""
    if len(history) < 2:
        return False
    return all(n_new * 1000 / max(n, 1) < SATURATION_NEW_PER_1000 for n, n_new in history[-2:])


_REF = re.compile(r"\b(?:go(?:es)?|belongs?|are coded|is coded|fall)\s+(?:to|under|in|into)\s+([^;.()]+)", re.I)
_TAIL = re.compile(r"\s*(?:,.*|\bif (?:that|such a|one|this) .*|\bterms?\b.*|\binstead\b.*)$", re.I)


def _norm_label(s):
    s = re.sub(r"^(?:the|a|an)\s+", "", s.strip().strip("'\"").strip(), flags=re.I)
    return re.sub(r"[^a-z0-9& ]+", "", s.lower()).strip()


def dangling_rule_refs(cb):
    """Include/exclude rules that send answers to a term name matching no live term or alias.
    The governance checks cover ids; this covers labels written inside rule text.
    Returns [dict(term, field, named, rule)]."""
    names = set()
    for t in cb.live():
        names.add(_norm_label(t["label"]))
        names.update(_norm_label(a) for a in t.get("aliases", []))
    out = []
    for t in cb.live():
        for field in ("include", "exclude"):
            for m in _REF.finditer(t.get(field, "")):
                for part in re.split(r"\s+or\s+|\s+and\s+(?=[A-Z])", m.group(1)):
                    named = _norm_label(_TAIL.sub("", part))
                    if not named or len(named.split()) > 7 or named.startswith(("that ", "this ", "its ", "their ")) or named in ("root", "a substantive"):
                        continue
                    if named in names or any(named in n or n in named for n in names if len(n) > 3):
                        continue
                    out.append(dict(term=t["id"], field=field, named=named, rule=t[field]))
    return out
