"""Data access for H8 (docs/plan_inductive_codebook.md).

Two loaders, deliberately separate:
  load_builder()   -> answer id, respondent, wave, text.  NO codes.  Used by the builder.
  load_reference() -> BES codes and second-coder codes.     Used only by scoring.

The builder modules must import only load_builder; tests/test_data.py checks that
no builder module imports load_reference.

Splits are assigned by respondent (all answers of one respondent fall in one split),
so the same person's answers in several waves cannot leak between dev and test.
"""
import json, os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC = os.path.join(ROOT, "data", "raw", "_data", "proc")
CACHE = os.path.join(ROOT, "data", "raw", "induce")
SPLIT_SEED = 20261203
SPLIT_TARGETS = {"dev": 5000, "map": 2000, "test": 10000}   # answers; rest -> "rest"

QUESTION = ("As far as you're concerned, what is the SINGLE MOST important issue "
            "facing the country at the present time?")
QUESTION_VERIFIED = False  # check against the BES wave 21-23 questionnaire before the first API run

_CODE_COLUMNS = ("code", "label", "label_small")


def _read_large():
    import pyreadr
    return pyreadr.read_r(os.path.join(PROC, "overall_large_coded.rda"))["overall.large"]


def _answer_id(df):
    return df["id"].astype(int).astype(str) + "_w" + df["wave"].astype(int).astype(str)


def load_builder():
    """Answers without any code column. Columns: aid, respondent, wave, text."""
    L = _read_large()
    out = pd.DataFrame({
        "aid": _answer_id(L),
        "respondent": L["id"].astype(int).to_numpy(),
        "wave": L["wave"].astype(int).to_numpy(),
        "text": L["MII_textW"].astype(str).str.strip().to_numpy(),
    })
    assert not set(out.columns) & set(_CODE_COLUMNS)
    return out.reset_index(drop=True)


def load_reference():
    """Scoring only. Columns: aid, label (50), label_small (12), human2 (second coder or NaN)."""
    import pyreadr
    L = _read_large()
    ref = pd.DataFrame({"aid": _answer_id(L), "label": L["label"].to_numpy(),
                        "label_small": L["label_small"].to_numpy()})
    h2 = []
    for f, k in [("overall_sample_coded.rda", "overall.sample"), ("unique_sample_coded.rda", "unique.sample"),
                 ("new_sample_coded.rda", "new.sample")]:
        S = pyreadr.read_r(os.path.join(PROC, f))[k]
        h2.append(pd.DataFrame({"aid": _answer_id(S), "human2": S["newhandcoder_label"].to_numpy()}))
    h2 = pd.concat(h2).dropna().drop_duplicates("aid")
    return ref.merge(h2, on="aid", how="left")


def norm_text(s):
    """Normalisation used to de-duplicate identical answers (embedding and tagging caches)."""
    return " ".join(str(s).lower().replace("’", "'").split())


def assign_splits(df, seed=SPLIT_SEED, targets=SPLIT_TARGETS):
    """Respondent-level split. Respondents are shuffled once; each split takes whole
    respondents until its answer count reaches the target. Returns Series aid -> split."""
    rng = np.random.default_rng(seed)
    per = df.groupby("respondent").size()
    order = per.index.to_numpy()[rng.permutation(len(per))]
    names = list(targets) + ["rest"]
    split_of, i, filled = {}, 0, 0
    for r, c in zip(order, per.loc[order].to_numpy()):
        while names[i] != "rest" and filled >= targets[names[i]]:
            i, filled = i + 1, 0
        split_of[r] = names[i]
        filled += c
    return pd.Series(df["respondent"].map(split_of).to_numpy(), index=df["aid"], name="split")


def splits(df=None):
    """Cached split assignment (data/raw/induce/splits.json, gitignored)."""
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, f"splits_{SPLIT_SEED}.json")
    if os.path.exists(path):
        return pd.Series(json.load(open(path)), name="split")
    df = load_builder() if df is None else df
    s = assign_splits(df)
    json.dump(s.to_dict(), open(path, "w"))
    return s
