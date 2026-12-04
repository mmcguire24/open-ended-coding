"""Fetch the inflation-narratives data used by H9 (docs/plan_question_graph.md section 13).

Source: replication package of Andre, Haaland, Roth, Wiederholt & Wohlfart, "Narratives about the Macroeconomy",
Review of Economic Studies (Zenodo record 15311300; CC BY-NC 4.0 per its README).

Writes two files under data/raw/narr/ (gitignored), kept apart on purpose:
  narratives.csv  rid, wave, text                      <- the only file the builder reads
  reference.csv   rid, wave, dag_code, aux_code        <- the authors' hand-coded causal graphs;
                  never shown to any model step, scoring only
Only household answers from the five descriptive waves (Nov 2021 - May 2022) are kept; the experiment waves,
where some respondents first read an "expert" narrative, are left out.
Usage: python3 -m induce.fetch_narr
"""
import os, subprocess, zipfile

URL = "https://zenodo.org/records/15311300/files/narratives_replication.zip?download=1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "raw", "narr")
WAVES = ["d1-Nov", "d2-Dec", "d3-Jan", "d4-Mar", "d5-May"]
MEMBER = "ReplicationDirectory/processed/narratives.rds"


def main():
    import pyreadr
    os.makedirs(OUT, exist_ok=True)
    zp = os.path.join(OUT, "narratives_replication.zip")
    if not os.path.exists(zp):
        subprocess.run(["curl", "-sfL", "--max-time", "600", "-o", zp, URL], check=True)
    rds = os.path.join(OUT, "narratives.rds")
    with zipfile.ZipFile(zp) as z, open(rds, "wb") as f:
        f.write(z.read(MEMBER))
    d = next(iter(pyreadr.read_r(rds).values()))
    d = d[(d["type"] == "household") & d["wave"].isin(WAVES)].copy()
    d["text"] = d["story_open"].fillna("").astype(str).map(lambda s: " ".join(s.split()))
    d = d[d["text"] != ""]
    d = d.rename(columns={"ResponseId": "rid"})
    d[["rid", "wave", "text"]].to_csv(os.path.join(OUT, "narratives.csv"), index=False)
    d[["rid", "wave", "dag_code", "aux_code"]].to_csv(os.path.join(OUT, "reference.csv"), index=False)
    os.remove(rds)
    print(f"{len(d)} household answers -> {OUT}")


if __name__ == "__main__":
    main()
