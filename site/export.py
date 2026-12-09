"""Export repository results to site/data/site.json for the static site.

Run from the repository root:  python site/export.py
Reads only committed files (docs, results, lit). No answer text is exported.
"""
import html, json, re, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "data" / "site.json"

DOCS = [  # (id, path, group, title)
    ("h9narr", "docs/results/H9_narr_review.md", "H9 question graph", "Inflation narratives: schema stability, facet review"),
    ("h9cfpb", "docs/results/H9_cfpb_sl_review.md", "H9 question graph", "CFPB student-loan complaints: schema stability, facet review"),
    ("h9mipE", "docs/results/H9_anes_mip_heldout200.md", "H9 question graph", "ANES most important problem: held-out comparison"),
    ("h9mip", "docs/results/H9_anes_mip_review.md", "H9 question graph", "ANES most important problem: schema stability, facet review, revision"),
    ("analysis1204", "docs/analysis_2026-12-04.md", "H9 question graph", "Analysis: where H8 and H9 stand"),
    ("h89bes", "docs/results/H8_H9_bes_confirm.md", "H9 question graph", "BES confirmatory test: H8 and H9 against baselines"),
    ("h9fresh", "docs/results/H9_bes_fresh.md", "H9 question graph", "BES fresh retest: split review and replication"),
    ("h9stepf", "docs/results/H9_narr_stepF.md", "H9 question graph", "Inflation step F: does the graph beat the star?"),
    ("h9xanes", "docs/results/H9x_anes_party.md", "H9 question graph", "ANES party dislikes: extended + chains"),
    ("h10graphrag", "docs/results/H10_H12_graphrag.md", "Entities", "GraphRAG read-out: community reports and global answers (exploratory)"),
    ("h10entities", "docs/results/H10_H12_entities.md", "Entities", "Entities and cross-question links on ANES 2020: H10-H12, D1, GraphRAG"),
    ("entities", "docs/research_entities_crosslinking.md", "Research note", "Entities and cross-question linking: plan for H10-H12"),
    ("h9cx2stepf", "docs/results/H9cx2_narr_stepF.md", "H9 question graph", "Combined, round 2: shared value map, 400 fresh answers"),
    ("h9cxstepf", "docs/results/H9cx_narr_stepF.md", "H9 question graph", "Combined: extended facets plus chain links"),
    ("h9cstepf", "docs/results/H9c_narr_stepF.md", "H9 question graph", "Chains: links between statements, tested with step F"),
    ("h9xstepf", "docs/results/H9x_narr_stepF.md", "H9 question graph", "Extension review: provisional facets, retested with step F"),
    ("h9alpha", "docs/results/H9_alpha_diagnosis.md", "H9 question graph", "Why some facets code unreliably"),
    ("h9alpha1", "docs/results/H9_alpha_first.md", "H9 question graph", "Does scoring the first value fix weak facets?"),
    ("h9anes2000", "docs/results/H9_anes_scale2000.md", "H9 question graph", "ANES 2,000 answers: party graphs, evaluation"),
    ("h9anesE", "docs/results/H9_anes_heldout200.md", "H9 question graph", "ANES held-out: question-only vs revised schema"),
    ("h9anes", "docs/results/H9_anes_review.md", "H9 question graph", "ANES 2020: schema stability, facet review, revision"),
    ("h9v2", "docs/results/H9_nhs_v2_run100.md", "H9 question graph", "H9 run 2: schema v2 on the same 100 answers"),
    ("h9pilot", "docs/results/H9_nhs_pilot300.md", "H9 question graph", "H9 pilot: graph from the question, 300 NHS answers"),
    ("h9plan", "docs/plan_question_graph.md", "H9 question graph", "Plan H9: a relational graph from what the question asks"),
    ("reflect", "docs/reflection_2026-12-04.md", "Project", "Reflection: what would help survey researchers?"),
    ("nhs1500", "docs/results/H8_nhs_dev1500.md", "H8 experiment", "NHS run: all 1,500 dev answers"),
    ("nhs1500v6", "docs/results/H8_nhs_dev1500_vs_v6.md", "H8 experiment", "NHS run vs the human v6 framework (exploratory)"),
    ("nhs", "docs/results/H8_nhs_m2_pilot.md", "H8 experiment", "NHS pilot: first 500 answers"),
    ("pilot", "docs/results/H8_m2_pilot.md", "H8 experiment", "BES pilot: first 500 answers"),
    ("nhsplan", "docs/plan_nhs_pilot.md", "H8 experiment", "Plan addendum: NHS pilot"),
    ("plan", "docs/plan_inductive_codebook.md", "H8 experiment", "Plan: codebook from the question alone"),
    ("m1", "docs/results/H8_m1.md", "H8 experiment", "Milestone 1: builder and calibration"),
    ("h1", "docs/results/H1_bes_results.md", "H1 estimation", "H1 results: BES prevalence"),
    ("h1plan", "docs/results/H1_bes_plan.md", "H1 estimation", "H1 plan"),
    ("hyp", "docs/hypotheses.md", "Framework", "Hypotheses H1-H8"),
    ("assess", "docs/assessment.md", "Framework", "Assessment of the founding memo"),
    ("datasets", "data/datasets.md", "Framework", "Candidate datasets"),
    ("memo", "docs/memo_2026-12-02.md", "Framework", "Founding memo"),
]
REPO = "https://github.com/mmcguire24/open-ended-coding/blob/main/"


def _figure(m):
    """Markdown image of a committed SVG under docs/results: copied to site/data/fig/ and shown inline."""
    import shutil
    src = ROOT / "docs" / "results" / Path(m.group(2)).name
    dst = OUT.parent / "fig" / src.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    return f'<img src="data/fig/{src.name}" alt="{m.group(1)}" style="max-width:100%;height:auto">'


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?!\w)", r"<em>\1</em>", s)
    s = re.sub(r"!\[([^\]]*)\]\(([^)\s]+\.svg)\)", _figure, s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{m.group(2)}" target="_blank" rel="noopener">{m.group(1)}</a>', s)
    return s


def md(text):
    """Small Markdown subset: headings, paragraphs, lists (one level of nesting), tables, quotes, code."""
    out, lines, i = [], text.split("\n"), 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1; continue
        if ln.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append("<pre><code>" + html.escape("\n".join(lines[i + 1:j])) + "</code></pre>"); i = j + 1; continue
        m = re.match(r"(#{1,4})\s+(.*)", ln)
        if m:
            n = len(m.group(1)) + 1
            out.append(f"<h{n}>{inline(m.group(2))}</h{n}>"); i += 1; continue
        if ln.lstrip().startswith("|"):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")]); i += 1
            body = [r for r in rows[1:] if not all(re.fullmatch(r":?-{2,}:?", c) for c in r)]
            t = "<div class='tbl'><table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in rows[0]) + "</tr></thead><tbody>"
            t += "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body)
            out.append(t + "</tbody></table></div>"); continue
        if ln.startswith(">"):
            q = []
            while i < len(lines) and lines[i].startswith(">"):
                q.append(lines[i][1:].strip()); i += 1
            out.append("<blockquote>" + inline(" ".join(q)) + "</blockquote>"); continue
        if re.match(r"\s*([-*]|\d+\.)\s", ln):
            items, tag = [], "ol" if re.match(r"\s*\d+\.", ln) else "ul"
            while i < len(lines) and (re.match(r"\s*([-*]|\d+\.)\s", lines[i]) or (lines[i].startswith("  ") and lines[i].strip())):
                l = lines[i]
                if re.match(r"\s{2,}([-*]|\d+\.)\s", l) and items:
                    items[-1][1].append(re.sub(r"^\s*([-*]|\d+\.)\s+", "", l))
                elif re.match(r"\s*([-*]|\d+\.)\s", l):
                    items.append([re.sub(r"^\s*([-*]|\d+\.)\s+", "", l), []])
                elif items:
                    items[-1][0] += " " + l.strip()
                i += 1
            h = f"<{tag}>"
            for head, sub in items:
                h += "<li>" + inline(head) + ("<ul>" + "".join(f"<li>{inline(s)}</li>" for s in sub) + "</ul>" if sub else "") + "</li>"
            out.append(h + f"</{tag}>"); continue
        p = []
        while i < len(lines) and lines[i].strip() and not re.match(r"(#{1,4}\s|\||>|```|\s*([-*]|\d+\.)\s)", lines[i]):
            p.append(lines[i].strip()); i += 1
        out.append("<p>" + inline(" ".join(p)) + "</p>")
    return "\n".join(out)


def hypotheses():
    rows = []
    for ln in (ROOT / "docs/hypotheses.md").read_text().split("\n"):
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        if ln.startswith("| H") and len(c) == 8:
            rows.append(dict(zip(["id", "track", "hypothesis", "baseline", "outcome", "check", "novelty", "status"], c)))
    return rows


def main():
    runs = []
    for rid, name, note, stem, exstem, doc in [
        ("nhs", "NHS patient feedback", "NHS Friends and Family Test, \"could improve\" follow-up · median 7 words", "H8_nhs_dev1500", "H8_nhs_examples", "nhs1500"),
        ("bes", "BES most important issue", "British Election Study · median 1 word", "H8_m2_pilot", "H8_bes_examples", "pilot")]:
        f = ROOT / "docs/results" / f"{stem}_codebook.json"
        f = f if f.exists() else ROOT / "docs/results" / f"{stem}_codebook_v2.json"
        ex = ROOT / "docs/results" / f"{exstem}.json"
        if f.exists():
            runs.append(dict(id=rid, name=name, note=note, doc=doc,
                             examples=json.loads(ex.read_text())["examples"] if ex.exists() else {},
                             codebook=json.loads(f.read_text()),
                             counts=json.loads((ROOT / "docs/results" / f"{stem}_counts.json").read_text())))
    qgraph = []   # H9 runs (docs/plan_question_graph.md)
    for qid, name, note, stem, doc in [
        ("narr_combined700", "Why has inflation increased? · extended + chains · 700 dev", "Run 6's extended schema with the chain relation added (plan sections 16-17): causal factor, responsible party, perceived motive and policy instrument, plus factor → factor links between statements. Run 6's vocabulary frozen; the 700 dev answers (15 % carry a link). Links are mostly right but rare and below the reliability gate (α 0.45).", "H9_narr_combined700", "h9cx2stepf"),
        ("narr_chain700", "Why has inflation increased? · chain schema (v3) · 700 dev", "The same 700 dev answers as run 4, encoded under a schema re-derived from the question with prompt v3, which allows a facet to link to itself (plan section 15). Cause → cause edges are links between two statements of one answer, drawn only where the answer states the connection (link α 0.70). Its re-derived schema dropped the extension facets and added an evaluation facet that takes part in no relation and codes unreliably (α 0.43). Tested in step F: the chain graph beat the star on fresh answers, but the links themselves added little.", "H9_narr_chain700", "h9cstepf"),
        ("narr_ext700", "Why has inflation increased? · extended schema · 700 dev", "Run 4's 700 dev answers re-encoded after one extension review (plan section 14): the question-only facets plus two facets proposed from missed points that passed the use, overlap and reliability gates (perceived motive, policy instrument). Provisional additions are marked in the schema below. Tested in step F: the extension did not improve the graph.", "H9_narr_ext700", "h9xstepf"),
        ("narr_dev700", "Why has inflation increased? · question-only schema · 700 dev", "Run 1 continued to the first 700 dev answers, same schema and vocabulary (plan 13.5). Descriptive only: nothing is scored against the authors' causal graphs.", "H9_narr_dev700", "h9narr"),
        ("narr_dev", "Why has inflation increased? · question-only schema · 200 dev", "US households, Nov 2021 - May 2022 (Andre et al., REStud) · median 36 words. The model saw only the answers, never the authors' hand-coded causal graphs (plan section 13).", "H9_narr_dev200", "h9narr"),
        ("cfpb_dev", "CFPB student-loan complaints · question-only schema · 200 dev", "Consumer complaints to the CFPB about student loans, Nov-Dec 2024, \"What happened?\" · median 158 words. The model saw only the narrative, never the consumer's own issue choices (plan section 12).", "H9_cfpb_sl_dev200", "h9cfpb"),
        ("mip_rev", "ANES most important problem · revised schema · 200 held-out", "ANES 2020 \"most important problems facing the country\": one question asked of everyone. Schema revised once after the dev facet review; 200 test answers (plan section 11).", "H9_anes_mip_test200_revised", "h9mipE"),
        ("mip_q", "ANES most important problem · question-only schema · 200 held-out", "The same 200 test answers under the schema derived from the question alone (medoid of 5).", "H9_anes_mip_test200_qonly", "h9mipE"),
        ("mip_dev", "ANES most important problem · question-only schema · 300 dev", "The 300 dev answers the facet review was based on (plan section 11, step B). The schema was revised after this run.", "H9_anes_mip_dev300", "h9mip"),
        ("anes_ext500", "ANES · extended schema, extension failed its gate · 500 answers", "The first 500 answers of the 2,000-answer run re-encoded after one extension review (plan section 18). The review proposed one facet, comparison to the other party (\"equally bad as the other party\"), marked provisional below. It was used in 2.6 % of answers and failed the 3 % use gate, so the kept schema is unchanged. No chain relation: only 1 of 5 schemas derived from the question asked for one.", "H9_anes_ext500", "h9xanes"),
        ("anes_2000", "ANES · revised schema · 2,000 answers", "ANES 2020 \"dislike about the party\": run 3 continued to 2,000 test answers with a cheaper encoder (plan 10.5). Per-party shares carry 95 % respondent-bootstrap intervals.", "H9_anes_test2000", "h9anes2000"),
        ("anes_rev", "ANES · revised schema · 200 held-out", "ANES 2020 \"dislike about the party\", both parties. Schema revised once after the dev facet review; 200 test answers.", "H9_anes_test200_revised", "h9anesE"),
        ("anes_q", "ANES · question-only schema · 200 held-out", "The same 200 test answers under the schema derived from the question alone (medoid of 5).", "H9_anes_test200_qonly", "h9anesE"),
        ("v2", "NHS · schema v2 · 100 answers", "Revised schema prompt (plan deviation 1): a place for 'nothing to change' and a facet for what should change. Same first 100 answers as v1.", "H9_nhs_v2_run100", "h9v2"),
        ("v1", "NHS · schema v1 · 300 answers", "First schema derived from the question; 24% of answers had no place in it.", "H9_nhs_pilot300", "h9pilot")]:
        f = ROOT / "docs/results" / f"{stem}.json"
        if f.exists():
            r = json.loads(f.read_text())
            qgraph.append(dict(id=qid, name=name, note=note, doc=doc, answers=r["answers"], schema=r["schema"], vocab=r["vocab"],
                               graph=r["graph"], examples=r["examples"], edge_examples=r.get("edge_examples", {}), log=r["governance_log"],
                               per_answer=r["statements_per_answer"]))
            sc = ROOT / "docs/results" / f"{stem.replace('test', 'scale')}.json"   # intervals and reliability (plan 10.5)
            if "_test" in stem and sc.exists():
                z = json.loads(sc.read_text())
                qgraph[-1].update(shares={k: v for k, v in z["shares"].items() if "|" not in k},
                                  reliability=z.get("reliability"))
    papers = json.loads((ROOT / "lit/papers.json").read_text())
    try:
        commit = subprocess.check_output(["git", "-C", str(ROOT), "log", "-1", "--format=%h %cs"], text=True).strip()
    except Exception:
        commit = ""
    docs = [dict(id=i, group=g, title=t, path=p, url=REPO + p, html=md((ROOT / p).read_text()))
            for i, p, g, t in DOCS if (ROOT / p).exists()]
    data = dict(commit=commit, runs=runs, qgraph=qgraph, hypotheses=hypotheses(),
                papers=papers["papers"], strands=papers["strands"], papers_checked=papers["checked"], docs=docs)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=0))
    print(f"wrote {OUT.relative_to(ROOT)}: {len(runs)} codebooks, {len(docs)} docs, {len(papers['papers'])} papers")


if __name__ == "__main__":
    main()
