"""Figure for an H9 run: per service area, respondents criticising (left) and praising (right) it,
with neutral/mixed and change-proposed counts as columns. Reads the report JSON only.

    python analysis/h9_figure.py docs/results/H9_nhs_pilot300.json docs/results/H9_nhs_pilot300_graph.svg
"""
import json, sys
from html import escape

src, out = sys.argv[1], sys.argv[2]
d = json.load(open(src))
E = d["graph"]["edges"]
areas = {t["id"]: t["label"] for t in d["vocab"]["area"]}
ev = {t["label"]: t["id"] for t in d["vocab"]["evaluation"]}
pf = {t["label"]: t["id"] for t in d["vocab"]["point_form"]}


def count(kind_id, area_id):
    return sum(e["respondents"] for e in E if e["source"] == kind_id and e["target"] == area_id)


rows = []
for aid, lab in areas.items():
    r = dict(label=lab.replace("_", " "), crit=count(ev["criticism"], aid), praise=count(ev["praise"], aid),
             neutral=count(ev["neutral_or_mixed"], aid), change=count(pf["change_proposed"], aid))
    if r["crit"] + r["praise"] + r["neutral"]:
        rows.append(r)
rows.sort(key=lambda r: -(r["crit"] + r["praise"] + r["neutral"]))

INK, INK2, GRID, BLUE, RED = "#191919", "#666666", "#e6e6e6", "#257de0", "#ec4647"
W, LABW, ROWH, TOP = 900, 230, 26, 74
half = 220                                  # px per side
cx = LABW + 20 + half
mx = max(max(r["crit"], r["praise"]) for r in rows)
sc = half / mx
H = TOP + ROWH * len(rows) + 50
col_n, col_c = cx + half + 60, cx + half + 140
s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="DM Sans, Arial, sans-serif">',
     f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
     f'<text x="16" y="24" font-size="15" font-weight="700" fill="{INK}">NHS "How could we improve?": what each statement is about, and how it is judged</text>',
     f'<text x="16" y="44" font-size="11.5" fill="{INK2}">H9 pilot, first 300 dev answers. Respondents with at least one statement of that kind. Facets and values built by the method; not scored.</text>',
     f'<text x="{cx - 8}" y="{TOP - 12}" font-size="11" fill="{INK2}" text-anchor="end">◀ criticism</text>',
     f'<text x="{cx + 8}" y="{TOP - 12}" font-size="11" fill="{INK2}">praise ▶</text>',
     f'<text x="{col_n}" y="{TOP - 12}" font-size="11" fill="{INK2}" text-anchor="middle">neutral</text>',
     f'<text x="{col_c}" y="{TOP - 12}" font-size="11" fill="{INK2}" text-anchor="middle">change proposed</text>']
for k in range(0, mx + 1, 20):
    for xx in (cx - k * sc, cx + k * sc):
        s.append(f'<line x1="{xx:.1f}" x2="{xx:.1f}" y1="{TOP - 4}" y2="{TOP + ROWH * len(rows)}" stroke="{GRID}" stroke-width="1"/>')
    if k:
        for xx in (cx - k * sc, cx + k * sc):
            s.append(f'<text x="{xx:.1f}" y="{TOP + ROWH * len(rows) + 16}" font-size="10" fill="{INK2}" text-anchor="middle">{k}</text>')
for i, r in enumerate(rows):
    y = TOP + i * ROWH
    s.append(f'<text x="{LABW}" y="{y + 16}" font-size="12" fill="{INK}" text-anchor="end">{escape(r["label"])}</text>')
    bw = 14
    if r["crit"]:
        w = r["crit"] * sc
        s.append(f'<rect x="{cx - 1 - w:.1f}" y="{y + 6}" width="{w:.1f}" height="{bw}" rx="3" fill="{RED}"><title>{escape(r["label"])}: {r["crit"]} criticising</title></rect>')
        s.append(f'<text x="{cx - 5 - w:.1f}" y="{y + 17}" font-size="10.5" fill="{INK}" text-anchor="end">{r["crit"]}</text>')
    if r["praise"]:
        w = r["praise"] * sc
        s.append(f'<rect x="{cx + 1}" y="{y + 6}" width="{w:.1f}" height="{bw}" rx="3" fill="{BLUE}"><title>{escape(r["label"])}: {r["praise"]} praising</title></rect>')
        s.append(f'<text x="{cx + 5 + w:.1f}" y="{y + 17}" font-size="10.5" fill="{INK}">{r["praise"]}</text>')
    s.append(f'<text x="{col_n}" y="{y + 17}" font-size="11" fill="{INK}" text-anchor="middle">{r["neutral"] or "·"}</text>')
    s.append(f'<text x="{col_c}" y="{y + 17}" font-size="11" fill="{INK}" text-anchor="middle">{r["change"] or "·"}</text>')
s.append(f'<line x1="{cx}" x2="{cx}" y1="{TOP - 4}" y2="{TOP + ROWH * len(rows)}" stroke="{INK2}" stroke-width="1"/>')
s.append(f'<text x="16" y="{H - 10}" font-size="10.5" fill="{INK2}">{d["graph"]["uncodable"]} of {d["answers"]} answers were marked uncodable (mostly "Did not answer" and "Nothing"): the schema has no value for "nothing to improve".</text>')
s.append("</svg>")
open(out, "w").write("\n".join(s))
print(out, len(rows), "rows")
