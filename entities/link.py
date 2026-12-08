"""E2: link extracted names to Wikidata, and fetch the hierarchy (E2 step 3).

    python -m entities.link resolve RUN         # names in RUN/mentions.json -> Wikipedia title resolution (cached)
    python -m entities.link requests RUN        # verify requests (one per 40 names) -> RUN/lreq/
    python -m entities.link apply RUN           # RUN/lrep/ -> RUN/links.json {name key: QID or "NIL"}
    python -m entities.link hierarchy RUN...    # chosen QIDs -> data/raw/entities/kb.json (cached, SPARQL)

Deviation from the note (section 4, E2): Wikidata's search API rate-limited this IP (HTTP 429), so candidates come
from Wikipedia title resolution (redirects followed, 50 titles per request; the extractor is asked for Wikipedia
titles), and the model step verifies the one candidate (QID or NIL) instead of re-ranking ten.
"""
import json, os, subprocess, sys, time, urllib.parse
from .data import OUT, QTEXT, answers

UA = "research-client/0.1 (survey text study)"
CACHE = os.path.join(OUT, "wp_titles.json")
KB = os.path.join(OUT, "kb.json")
LBATCH, CTX = 40, 3


def key(name):
    return " ".join(name.lower().replace("’", "'").split())


def _get(url, tries=6):
    for i in range(tries):
        r = subprocess.run(["curl", "-s", "-m", "60", "-A", UA, "-w", "\n%{http_code}", url], capture_output=True, text=True)
        body, _, code = r.stdout.rpartition("\n")
        if code == "200":
            return json.loads(body)
        time.sleep(5 * (i + 1))
    raise RuntimeError(f"failed {code}: {url[:120]}")


def _wp_batch(titles):
    url = ("https://en.wikipedia.org/w/api.php?action=query&format=json&redirects=1&prop=pageprops|description"
           "&ppprop=wikibase_item|disambiguation&titles=" + urllib.parse.quote("|".join(titles)))
    q = _get(url).get("query", {})
    hop = {}
    for k in ("normalized", "redirects"):
        for x in q.get(k, []):
            hop[x["from"]] = x["to"]
    pages = {p["title"]: p for p in q.get("pages", {}).values()}
    out = {}
    for t in titles:
        s = t
        for _ in range(3):
            s = hop.get(s, s)
        p = pages.get(s)
        if p and "missing" not in p and "wikibase_item" in p.get("pageprops", {}) \
                and "disambiguation" not in p.get("pageprops", {}):
            out[t] = {"qid": p["pageprops"]["wikibase_item"], "title": p["title"], "desc": p.get("description", "")}
        else:
            out[t] = None
    return out


def resolve(run):
    ment = json.load(open(os.path.join(OUT, run, "mentions.json")))
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    names = sorted({n for v in ment.values() for n, _ in v})
    todo = []
    for n in names:
        for t in (n, n.title()):
            if t not in cache and t not in todo and "|" not in t and len(t) < 250:
                todo.append(t)
    for b in range(0, len(todo), 50):
        cache.update(_wp_batch(todo[b:b + 50]))
        time.sleep(1)
        if b % 1000 == 0:
            json.dump(cache, open(CACHE, "w"))
    json.dump(cache, open(CACHE, "w"))
    hit = sum(1 for n in names if cache.get(n) or cache.get(n.title()))
    print(f"{len(names)} names, {hit} with a Wikipedia candidate ({len(todo)} new lookups)")


def candidate(name, cache):
    return cache.get(name) or cache.get(name.title())


VERIFY = """Task: check links from names found in US survey answers ({year}) to Wikipedia articles.

Each item gives a name extracted from survey answers, its kind, up to three answers that mention it, and one
candidate Wikipedia article (title and short description). Decide whether the answers refer to the thing that
article describes. Reply "yes" if they do, "no" if they refer to something else or to nothing specific.

Reply with one JSON object with every item id as a key and "yes" or "no" as its value, for example
{{"n1": "yes", "n2": "no"}}.

{items}
"""


def _names_with_context(run):
    ment = json.load(open(os.path.join(OUT, run, "mentions.json")))
    year = int(next(iter(ment)).split("_")[0])
    a = answers(year).set_index("aid")
    ctx, kind = {}, {}
    for aid in sorted(ment):
        for n, k in ment[aid]:
            kk = key(n)
            kind.setdefault(kk, (n, k))
            if len(ctx.setdefault(kk, [])) < CTX:
                t = " ".join(str(a.loc[aid, "text"]).split()[:120])
                ctx[kk].append(f"[{a.loc[aid, 'q']}] {t}")
    return year, ctx, kind


def requests(run, frozen=None):
    """frozen: an earlier run whose decisions are reused for the same name key (test reuses dev)."""
    year, ctx, kind = _names_with_context(run)
    cache = json.load(open(CACHE))
    old = json.load(open(os.path.join(OUT, frozen, "links.json"))) if frozen else {}
    d = os.path.join(OUT, run, "lreq")
    os.makedirs(d, exist_ok=True)
    todo = [k for k in sorted(ctx) if k not in old and candidate(kind[k][0], cache)]
    meta = {}
    for b in range(0, len(todo), LBATCH):
        chunk = todo[b:b + LBATCH]
        items = []
        for i, k in enumerate(chunk):
            n, kd = kind[k]
            c = candidate(n, cache)
            items.append(f"n{i + 1}. Name: {n} (kind: {kd})\n    Answers: " + " || ".join(ctx[k]) +
                         f"\n    Candidate: {c['title']} - {c['desc']}")
        nm = f"l{b // LBATCH:04d}"
        open(os.path.join(d, nm + ".txt"), "w").write(VERIFY.format(year=year, items="\n".join(items)))
        meta[nm] = chunk
    json.dump({"batches": meta, "frozen": frozen}, open(os.path.join(OUT, run, "lbatches.json"), "w"))
    print(len(meta), "verify requests;", len(todo), "names to verify;", len(ctx), "names in run")


def apply(run):
    from .extract import _parse
    year, ctx, kind = _names_with_context(run)
    cache = json.load(open(CACHE))
    lb = json.load(open(os.path.join(OUT, run, "lbatches.json")))
    old = json.load(open(os.path.join(OUT, lb["frozen"], "links.json"))) if lb["frozen"] else {}
    links, bad = {k: v for k, v in old.items() if k in ctx}, []
    for nm, chunk in lb["batches"].items():
        try:
            r = _parse(open(os.path.join(OUT, run, "lrep", nm + ".json")).read())
        except Exception:
            r = None
        if not isinstance(r, dict):
            bad.append(nm)
            continue
        for i, k in enumerate(chunk):
            ok = str(r.get(f"n{i + 1}", "no")).lower().startswith("y")
            links[k] = candidate(kind[k][0], cache)["qid"] if ok else "NIL"
    for k in ctx:
        links.setdefault(k, "NIL")
    json.dump(links, open(os.path.join(OUT, run, "links.json"), "w"))
    q = [v for v in links.values() if v != "NIL"]
    print(f"{len(links)} names, {len(q)} linked, {len(set(q))} distinct QIDs; bad batches {bad}")


SPARQL = "https://query.wikidata.org/sparql?format=json&query="
PROPS = {"P31": "wdt:P31", "P279": "wdt:P279", "P106": "wdt:P106", "P39": "wdt:P39",
         "P102": "p:P102 ?st . ?st ps:P102"}


def hierarchy(*runs):
    kb = json.load(open(KB)) if os.path.exists(KB) else {}
    qids = set()
    for run in runs:
        qids |= {v for v in json.load(open(os.path.join(OUT, run, "links.json"))).values() if v != "NIL"}
    todo = sorted(qids - set(kb))
    for b in range(0, len(todo), 100):
        chunk = todo[b:b + 100]
        rec = {q: {"label": "", **{p: [] for p in PROPS}} for q in chunk}
        vals = " ".join("wd:" + q for q in chunk)
        lab = _get(SPARQL + urllib.parse.quote(
            f'SELECT ?i ?l WHERE {{ VALUES ?i {{{vals}}} ?i rdfs:label ?l FILTER(lang(?l)="en") }}'))
        for r in lab["results"]["bindings"]:
            rec[r["i"]["value"].rsplit("/", 1)[1]]["label"] = r["l"]["value"]
        for p, path in PROPS.items():
            extra = " FILTER NOT EXISTS { ?st pq:P582 ?end }" if p == "P102" else ""
            q = (f'SELECT ?i ?v ?vl WHERE {{ VALUES ?i {{{vals}}} ?i {path} ?v .{extra} '
                 f'OPTIONAL {{ ?v rdfs:label ?vl FILTER(lang(?vl)="en") }} }}')
            for r in _get(SPARQL + urllib.parse.quote(q))["results"]["bindings"]:
                v = r["v"]["value"].rsplit("/", 1)[1]
                pair = [v, r.get("vl", {}).get("value", v)]
                lst = rec[r["i"]["value"].rsplit("/", 1)[1]][p]
                if pair not in lst:
                    lst.append(pair)
            time.sleep(1)
        kb.update(rec)
        json.dump(kb, open(KB, "w"))
    print(f"kb: {len(kb)} items ({len(todo)} new)")


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "resolve":
        resolve(args[0])
    elif cmd == "requests":
        requests(args[0], args[1] if len(args) > 1 else None)
    elif cmd == "apply":
        apply(args[0])
    elif cmd == "hierarchy":
        hierarchy(*args)
