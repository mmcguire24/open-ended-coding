"""Build the comparison matrix (memo section 12, task 5) from lit/records/*.md.

Reads the YAML-style front matter of each reading record (flat `key: value`
lines only, so no YAML dependency) and writes lit/matrix.md (gitignored).
Also prints reading progress against lit/papers.json and, per matrix field,
how many records leave it blank.

Usage: python lit/matrix.py
"""
import glob, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
FIELDS = ["task", "unit", "language", "codebook", "labels", "model", "human_benchmark", "graph",
          "uncertainty", "validation", "downstream", "weights_used", "data_access", "code_available", "hypotheses"]


def front_matter(path):
    lines = open(path, encoding="utf-8").read().split("\n")
    if not lines or lines[0].strip() != "---":
        return {}
    out = {}
    for ln in lines[1:]:
        if ln.strip() == "---":
            break
        if ":" in ln and not ln.lstrip().startswith("#"):
            k, v = ln.split(":", 1)
            out[k.strip()] = v.split("#", 1)[0].strip()
    return out


def main():
    papers = {p["id"]: p for p in json.load(open(os.path.join(HERE, "papers.json"), encoding="utf-8"))["papers"]}
    recs = {}
    for f in sorted(glob.glob(os.path.join(HERE, "records", "*.md"))):
        fm = front_matter(f)
        recs[fm.get("id") or os.path.basename(f)[:-3]] = fm
    unknown = sorted(set(recs) - set(papers))
    rows = ["| paper | year | " + " | ".join(FIELDS) + " |", "|" + "---|" * (len(FIELDS) + 2)]
    for pid, fm in recs.items():
        y = papers.get(pid, {}).get("year", "")
        rows.append(f"| {pid} | {y} | " + " | ".join(fm.get(k, "") or "" for k in FIELDS) + " |")
    open(os.path.join(HERE, "matrix.md"), "w", encoding="utf-8").write("\n".join(rows) + "\n")
    print(f"records: {len(recs)} of {len(papers)} papers")
    by = {}
    for p in papers.values():
        by.setdefault(p["strand"], [0, 0]); by[p["strand"]][0] += 1; by[p["strand"]][1] += p["id"] in recs
    for s, (n, r) in sorted(by.items()):
        print(f"  {s:<18} {r}/{n} read")
    if recs:
        print("blank fields:", {k: sum(not fm.get(k) for fm in recs.values()) for k in FIELDS})
    if unknown:
        print("WARNING: records not in papers.json:", unknown)
    print("wrote lit/matrix.md")


if __name__ == "__main__":
    main()
