"""Exploratory GraphRAG-style read-out over the test entity graph (Edge et al. 2024). NOT a tested result.

Graph: nodes = entities named by >= 15 test respondents; edge weight = respondents naming both (in any of their
five answers, so most edges cross questions). Communities: Louvain (networkx, seed fixed). Each community gets a
report from a fresh tool-less Haiku call that sees the community's statistics and up to 40 answers mentioning it;
global questions are answered from the reports and statistics only (map-reduce).

    python -m entities.graphrag requests     python -m entities.graphrag apply     python -m entities.graphrag global
"""
import json, os, sys
from collections import Counter, defaultdict
import numpy as np
from .data import OUT, QUESTIONS, answers, splits, closed
from .graph import linked, kb, label
from .extract import _parse, _trim

D = os.path.join(OUT, "graphrag")
MIN_RESP, N_CTX = 15, 40
PID = "Party Identification of Respondent- 7-point Scale"

REPORT = """Task: write a short analytic report on one cluster of things that US survey respondents named in 2020.

Respondents answered five open questions: the most important problems facing the country (mip), and what they like
/ dislike about the Democratic / Republican Party (like_pty_dem, dislike_pty_dem, like_pty_rep, dislike_pty_rep).
The entities below were named by the same respondents more often than others (a cluster in the co-mention graph).

Statistics (respondent counts; party ID mix of the respondents who named each entity: Dem = strong/weak/leaning
Democrat, Ind = independent, Rep = leaning/weak/strong Republican; share of its mentions in each question):
{stats}

Most frequent pairs named by the same respondent (often in different answers):
{pairs}

A sample of answers that mention the cluster (question in brackets):
{ctx}

Write the report from these statistics and answers only. Do not quote any answer word for word (paraphrase), and do
not describe any single respondent. Reply with one JSON object:
{{"title": "...", "summary": "two or three sentences", "findings": ["finding grounded in the numbers", ...]}}
with three to five findings, each citing the numbers it rests on.
"""

GLOBAL = """Task: answer a question about what US survey respondents said in 2020, using only the cluster reports and
statistics below (built from five open questions: most important problem, and likes / dislikes about each party).

Overall: {overall}

Cluster reports:
{reports}

Question: {q}

Reply with one JSON object: {{"answer": "a paragraph of four to six sentences that cites the numbers it rests on",
"caveats": "one or two sentences on what these data cannot show"}}.
"""

QUESTIONS_GLOBAL = [
    "What do the people who name a specific problem (for example the pandemic) say about each party, and how does that differ by party ID?",
    "Which public figures are at the centre of criticism of each party, and who is doing the criticising?",
    "Where do Democrats and Republicans name the same things, but for opposite reasons?",
    "What does the cross-question structure (things named both as a national problem and in a party evaluation) reveal that a single question would miss?",
]


def _pid3(v):
    return "Dem" if v in (1, 2, 3) else "Ind" if v == 4 else "Rep" if v in (5, 6, 7) else "NA"


def _graph():
    import networkx as nx
    test = set(splits()["test"])
    E = linked(["e1_test"])
    KB = kb()
    byr, qs = defaultdict(set), defaultdict(Counter)
    for aid, ents in E.items():
        _, rid, q = aid.split("_", 2)
        if int(rid) in test:
            for e, _ in ents:
                byr[int(rid)].add(e)
                qs[e][q] += 1
    n = Counter(e for s in byr.values() for e in s)
    keep = {e for e, c in n.items() if c >= MIN_RESP}
    G = nx.Graph()
    G.add_nodes_from(keep)
    for s in byr.values():
        s = sorted(s & keep)
        for i in range(len(s)):
            for j in range(i + 1, len(s)):
                w = G.get_edge_data(s[i], s[j], {"weight": 0})["weight"]
                G.add_edge(s[i], s[j], weight=w + 1)
    comms = nx.community.louvain_communities(G, weight="weight", seed=20261208, resolution=1.0)
    return G, comms, byr, qs, n, E, KB


def requests():
    G, comms, byr, qs, n, E, KB = _graph()
    C = closed()
    pid = {r: _pid3(C[PID].get(r)) for r in byr}
    a = answers(2020).set_index("aid")
    os.makedirs(os.path.join(D, "req"), exist_ok=True)
    comms = sorted(comms, key=lambda c: -sum(n[e] for e in c))
    meta = []
    for k, c in enumerate(comms[:10]):
        c = sorted(c, key=lambda e: -n[e])
        stats = []
        for e in c[:15]:
            who = Counter(pid[r] for r, s in byr.items() if e in s)
            tot = sum(qs[e].values())
            stats.append(f"- {label(e, KB)}: {n[e]} respondents; Dem {who['Dem']}, Ind {who['Ind']}, Rep {who['Rep']}; "
                         + ", ".join(f"{q} {qs[e][q] / tot:.0%}" for q in QUESTIONS if qs[e][q]))
        pairs = sorted(((G[x][y]["weight"], x, y) for x in c for y in c if x < y and G.has_edge(x, y)), reverse=True)[:8]
        cs = set(c)
        hits = sorted(aid for aid, ents in E.items() if any(e in cs for e, _ in ents)
                      and int(aid.split("_")[1]) in byr)
        pick = np.random.default_rng(k).choice(len(hits), min(N_CTX, len(hits)), replace=False)
        ctx = "\n".join(f"- [{a.loc[hits[i], 'q']}] {_trim(a.loc[hits[i], 'text'])[:400]}" for i in sorted(pick))
        name = f"c{k:02d}"
        open(os.path.join(D, "req", name + ".txt"), "w").write(REPORT.format(
            stats="\n".join(stats), pairs="\n".join(f"- {label(x, KB)} + {label(y, KB)}: {w}" for w, x, y in pairs),
            ctx=ctx))
        meta.append({"id": name, "entities": [label(e, KB) for e in c], "respondents": len({r for r, s in byr.items() if s & cs})})
    json.dump({"communities": meta, "nodes": G.number_of_nodes(), "edges": G.number_of_edges(),
               "respondents_with_entity": len(byr)}, open(os.path.join(D, "meta.json"), "w"), indent=1)
    print(len(meta), "community requests;", G.number_of_nodes(), "nodes", G.number_of_edges(), "edges")


def apply():
    meta = json.load(open(os.path.join(D, "meta.json")))
    for c in meta["communities"]:
        c["report"] = _parse(open(os.path.join(D, "rep", c["id"] + ".json")).read())
    json.dump(meta, open(os.path.join(D, "reports.json"), "w"), indent=1)
    reports = "\n\n".join(f"[{c['id']}] {c['report']['title']} ({c['respondents']} respondents; entities: "
                          f"{', '.join(c['entities'][:12])})\n{c['report']['summary']}\n- " + "\n- ".join(c['report']['findings'])
                          for c in meta["communities"])
    test = set(splits()["test"])
    a = answers(2020)
    overall = (f"{a[a.rid.isin(test)].rid.nunique()} respondents in this sample; {meta['respondents_with_entity']} "
               f"named at least one specific entity; graph of {meta['nodes']} entities named by >= {MIN_RESP} respondents.")
    os.makedirs(os.path.join(D, "greq"), exist_ok=True)
    for i, q in enumerate(QUESTIONS_GLOBAL):
        open(os.path.join(D, "greq", f"g{i}.txt"), "w").write(GLOBAL.format(overall=overall, reports=reports, q=q))
    print(reports)


def global_apply():
    out = []
    for i, q in enumerate(QUESTIONS_GLOBAL):
        out.append({"question": q, **_parse(open(os.path.join(D, "grep", f"g{i}.json")).read())})
    json.dump(out, open(os.path.join(D, "global.json"), "w"), indent=1)
    for o in out:
        print("Q:", o["question"], "\nA:", o["answer"], "\nCaveat:", o["caveats"], "\n")


if __name__ == "__main__":
    {"requests": requests, "apply": apply, "global": global_apply}[sys.argv[1]]()
