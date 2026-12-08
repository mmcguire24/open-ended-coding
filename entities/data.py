"""Data for the entity / cross-question study (docs/research_entities_crosslinking.md).

Reads ANES open-ended text and the cumulative-file extract from data/raw/anes_hg/ (gitignored; fetched by
analysis/fetch_anes_text.py). Nothing here is ever committed. Answer ids: "<year>_<respondent id>_<question>",
question in QUESTIONS. 2016 answers carry their 2016 id; the panel map links them to 2020 ids.
"""
import json, os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "anes_hg")
OUT = os.path.join(ROOT, "data", "raw", "entities")
SEED, DEV_SHARE = 20261208, 0.15
LD = ("like_pty_dem", "dislike_pty_dem", "like_pty_rep", "dislike_pty_rep")
QUESTIONS = ("mip",) + LD
QTEXT = {
    "mip": "What do you think are the most important problems facing this country?",
    "like_pty_dem": "Is there anything in particular that you like about the Democratic Party?",
    "dislike_pty_dem": "Is there anything in particular that you don't like about the Democratic Party?",
    "like_pty_rep": "Is there anything in particular that you like about the Republican Party?",
    "dislike_pty_rep": "Is there anything in particular that you don't like about the Republican Party?",
}
DEM, REP = "Q29552", "Q29468"                      # Wikidata: Democratic Party (US), Republican Party (US)
PARTY_OF = {"like_pty_dem": DEM, "dislike_pty_dem": DEM, "like_pty_rep": REP, "dislike_pty_rep": REP}


def answers(year=2020):
    """DataFrame: aid, year, rid, q, text (non-empty answers only)."""
    d = pd.read_csv(os.path.join(RAW, "likes_dislikes_text_formatted_v2_with_08.csv"))
    d = d[d.survey_year == year][["respondent_id", "question", "text"]].rename(columns={"question": "q"})
    if year == 2020:
        m = pd.read_csv(os.path.join(RAW, "mips_text_formatted_v2.csv"))
        m = m[m.survey_year == year][["respondent_id", "text"]].assign(q="mip")
        d = pd.concat([d, m], ignore_index=True)
    d = d[d.text.fillna("").str.strip() != ""].copy()
    d["rid"] = d.respondent_id.astype(int)
    d["year"] = year
    d["aid"] = [f"{year}_{r}_{q}" for r, q in zip(d.rid, d.q)]
    return d[["aid", "year", "rid", "q", "text"]].reset_index(drop=True)


def splits():
    """Respondent split over 2020 respondents with any of the five open answers (seed 20261208, dev 15 %)."""
    p = os.path.join(OUT, f"splits_{SEED}.json")
    if os.path.exists(p):
        return json.load(open(p))
    rids = sorted(answers(2020).rid.unique().tolist())
    perm = np.random.default_rng(SEED).permutation(len(rids))
    n_dev = int(round(DEV_SHARE * len(rids)))
    s = {"seed": SEED, "dev": sorted(int(rids[i]) for i in perm[:n_dev]),
         "test": sorted(int(rids[i]) for i in perm[n_dev:])}
    os.makedirs(OUT, exist_ok=True)
    json.dump(s, open(p, "w"))
    return s


def panel():
    """DataFrame id20, id16 for the 2016-2020 panel (Hobbs & Green id map)."""
    import pyreadr
    v = pyreadr.read_r(os.path.join(RAW, "anes_16to20_panel_ids.RData"))["panel_sub16_20"]
    return v[["id20", "id16"]].dropna().astype(int)


def closed(year=2020):
    """Closed items for one year, indexed by respondent id (cumulative-file extract)."""
    import pyreadr
    a = pyreadr.read_r(os.path.join(RAW, "anes_key_demographic_variables.RData"))["anes"]
    a = a[a.survey_year == year].copy()
    a.index = a.respondent_id.astype(int)
    return a
