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
SPLIT_SEED = 20261203

# Dataset switch: INDUCE_DATASET=bes (default) or nhs. Each dataset has its own cache
# directory (splits, embeddings, thresholds, runs), so the two can never mix.
DATASET = os.environ.get("INDUCE_DATASET", "bes")
if DATASET not in ("bes", "nhs", "anes", "anes_mip", "cfpb_sl", "narr"):
    raise SystemExit(f"unknown INDUCE_DATASET {DATASET!r}")
CACHE = os.path.join(ROOT, "data", "raw", "induce" if DATASET == "bes" else f"induce_{DATASET}")

if DATASET == "bes":
    SPLIT_TARGETS = {"dev": 5000, "map": 2000, "test": 10000}   # answers; rest -> "rest"
    QUESTION = ("As far as you're concerned, what is the SINGLE MOST important issue "
                "facing the country at the present time?")
    QUESTION_VERIFIED = False  # check against the BES wave 21-23 questionnaire before the first API run
elif DATASET == "anes":
    # ANES 2020 "dislike about the party" open-ends, both parties pooled (docs/plan_question_graph.md section 10).
    # Each answer's text is prefixed with the party it is about, which the respondent was asked about.
    SPLIT_TARGETS = {"dev": 1000, "map": 500}                   # rest -> "test"
    QUESTION = ("Is there anything in particular that you don't like about the [Democratic / Republican] Party? "
                "What is that? (Asked in the 2020 American National Election Study, a survey of US adults. Each "
                "respondent was asked this about both major parties, and the open answer was asked only of those who "
                "said there was something. Each answer is marked with the party it is about.)")
    QUESTION_VERIFIED = False  # check the wording against the ANES 2020 questionnaire before any test-split use
elif DATASET == "anes_mip":
    # ANES 2020 "most important problems facing the country" open-ends (docs/plan_question_graph.md section 11).
    # One text per respondent as released in the Hobbs & Green capsule; the capsule does not document whether it is
    # the first mention only or the (up to three) mentions together.
    SPLIT_TARGETS = {"dev": 1000, "map": 500}                   # rest -> "test"
    QUESTION = ("What do you think are the most important problems facing this country? (Asked after the 2020 "
                "presidential election in the American National Election Study, a survey of US adults. Respondents "
                "could name up to three problems.)")
    QUESTION_VERIFIED = False  # SDA codebook confirms the item (post-election, up to 3 mentions), not the wording
elif DATASET == "cfpb_sl":
    # CFPB consumer complaints about student loans, Nov-Dec 2024 (docs/plan_question_graph.md section 12).
    # Only the narrative is read. The consumer's own product, issue and sub-issue choices are in a separate
    # reference file that no builder step reads; the question names the product only because all complaints share it.
    SPLIT_TARGETS = {"dev": 500, "map": 200}                    # rest -> "test"
    QUESTION = ("What happened? (The free-text box of a consumer complaint to the US Consumer Financial Protection "
                "Bureau. Every complaint here is about a student loan. The consumer describes the problem in their "
                "own words; the Bureau replaces names, dates and some amounts with XXXX before publishing.)")
    QUESTION_VERIFIED = False  # the form's prompt wording is from the CFPB database documentation, not checked live
    CFPB_MAX_WORDS = 600       # longer narratives (5.6 %) are excluded, fixed before any model call
elif DATASET == "narr":
    # US households: why has inflation risen? (Andre et al., REStud; docs/plan_question_graph.md section 13).
    # Only the answer text is read; the authors' hand-coded causal graphs are in a separate reference file.
    SPLIT_TARGETS = {"dev": 1000, "map": 500}                   # rest -> "test"
    QUESTION = ("Why has the inflation rate increased? In previous years, the US inflation rate has mostly varied "
                "between 1.5% and 2.5%. Recently, however, the inflation rate has increased. It is now at [the current "
                "rate]. Which factors do you think caused the increase in the inflation rate? Please respond in full "
                "sentences. (Asked of samples of US adults in an online survey, November 2021 to May 2022; each "
                "respondent was shown the current inflation rate.)")
    QUESTION_VERIFIED = True   # from the survey file households_nov21.qsf (item story_open); the $1,000-bundle example is omitted
else:
    # NHS Friends and Family Test, "could improve" follow-up (pxtextmining v6 data; docs/plan_nhs_pilot.md).
    # Two wordings of the same follow-up are pooled, as pxtextmining's own q_map does.
    SPLIT_TARGETS = {"dev": 1500, "map": 500}                   # rest -> "test" (see assign_splits)
    QUESTION = ("How could we improve? (Asked of patients after they used an NHS service, as the follow-up to "
                "the NHS Friends and Family Test rating; some services word it \"What could we do better?\")")
    QUESTION_VERIFIED = True   # exact wordings are in the data's "FFT question" column
NHS_FILE = os.path.join(ROOT, "data", "raw", "px", "repo", "datasets", "v6framework_230831.csv")
ANES_FILE = os.path.join(ROOT, "data", "raw", "anes_hg", "likes_dislikes_text_formatted_v2_with_08.csv")
CFPB_FILE = os.path.join(ROOT, "data", "raw", "cfpb_sl", "narratives.csv")   # python3 -m induce.fetch_cfpb
NARR_FILE = os.path.join(ROOT, "data", "raw", "narr", "narratives.csv")       # python3 -m induce.fetch_narr
ANES_QUESTIONS = {"dislike_pty_dem": "Democratic", "dislike_pty_rep": "Republican"}
ANES_MIP_FILE = os.path.join(ROOT, "data", "raw", "anes_hg", "mips_text_formatted_v2.csv")
NHS_QUESTIONS = ("How could we improve?", "What could we do better?")
NHS_META = ("Comment ID", "Trust", "Respondent ID", "Date", "Service type 1", "Service type 2",
            "FFT categorical answer", "FFT question", "FFT answer", "Person identifiable info?", "Comment sentiment")

_CODE_COLUMNS = ("code", "label", "label_small")


def _read_large():
    import pyreadr
    return pyreadr.read_r(os.path.join(PROC, "overall_large_coded.rda"))["overall.large"]


def _answer_id(df):
    return df["id"].astype(int).astype(str) + "_w" + df["wave"].astype(int).astype(str)


def _read_nhs():
    d = pd.read_csv(NHS_FILE)
    d = d[d["FFT question"].astype(str).str.strip().isin(NHS_QUESTIONS)]
    d = d[d["FFT answer"].notna()].drop_duplicates("Comment ID")
    return d.reset_index(drop=True)


def _read_anes():
    d = pd.read_csv(ANES_FILE)
    d = d[(d.survey_year == 2020) & d.question.isin(list(ANES_QUESTIONS)) & d.text.notna()]
    d = d.drop_duplicates(["respondent_id", "question"]).reset_index(drop=True)
    d["party"] = d.question.map(ANES_QUESTIONS)
    return d


def _read_anes_mip():
    d = pd.read_csv(ANES_MIP_FILE, low_memory=False)
    d = d[(d.survey_year == 2020) & d.text.notna()]
    return d.drop_duplicates("respondent_id").reset_index(drop=True)


def _read_cfpb():
    d = pd.read_csv(CFPB_FILE, dtype={"complaint_id": str})
    d = d[d.text.notna() & (d.text.str.split().str.len() <= CFPB_MAX_WORDS)]
    return d.drop_duplicates("complaint_id").reset_index(drop=True)


def load_builder():
    """Answers without any code column. Columns: aid, respondent, wave, text.
    (For NHS, 'wave' is 0: the data has no waves.)"""
    if DATASET == "anes":
        d = _read_anes()
        return pd.DataFrame({"aid": ("2020_" + d.respondent_id.astype(str) + "_" + d.question).to_numpy(),
                             "respondent": d.respondent_id.astype(str).to_numpy(), "wave": 0,
                             "text": ("[" + d.party + " Party] " + d.text.astype(str).str.strip()).to_numpy()})
    if DATASET == "anes_mip":
        d = _read_anes_mip()
        return pd.DataFrame({"aid": ("2020_" + d.respondent_id.astype(str) + "_mip").to_numpy(),
                             "respondent": d.respondent_id.astype(str).to_numpy(), "wave": 0,
                             "text": d.text.astype(str).str.strip().to_numpy()})
    if DATASET == "narr":
        d = pd.read_csv(NARR_FILE, dtype=str).dropna(subset=["text"]).drop_duplicates("rid")   # text only
        return pd.DataFrame({"aid": ("narr_" + d.rid).to_numpy(), "respondent": d.rid.to_numpy(), "wave": 0,
                             "text": d.text.to_numpy()})
    if DATASET == "cfpb_sl":
        d = _read_cfpb()      # narrative only: no product, issue, sub-issue or company column reaches a model
        return pd.DataFrame({"aid": ("cfpb_" + d.complaint_id).to_numpy(), "respondent": d.complaint_id.to_numpy(),
                             "wave": 0, "text": d.text.astype(str).to_numpy()})
    if DATASET == "nhs":
        d = _read_nhs()
        return pd.DataFrame({"aid": d["Comment ID"].astype(str).to_numpy(),
                             "respondent": d["Respondent ID"].astype(str).to_numpy(),
                             "wave": 0, "text": d["FFT answer"].astype(str).str.strip().to_numpy()})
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
    """Scoring only. BES columns: aid, label (50), label_small (12), human2 (second coder or NaN).
    NHS columns: aid, then one 0/1 column per v6 framework label (multi-label), and sentiment."""
    if DATASET == "nhs":
        d = _read_nhs()
        labels = [c for c in d.columns if c not in NHS_META]
        ref = d[labels].fillna(0).astype(int)
        ref.insert(0, "aid", d["Comment ID"].astype(str).to_numpy())
        ref["sentiment"] = d["Comment sentiment"].to_numpy()
        return ref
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
    last = "rest" if "test" in targets else "test"      # NHS: everything after dev and map is test
    names = list(targets) + [last]
    split_of, i, filled = {}, 0, 0
    for r, c in zip(order, per.loc[order].to_numpy()):
        while names[i] != last and filled >= targets[names[i]]:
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


# Evaluation split. INDUCE_EVAL=fresh (plan_inductive_codebook section 13): a random 10,000 answers of `rest`
# (seed 20261205, drawn in load_builder order) take the place of `test`, and the old `test` is set aside.
EVAL = os.environ.get("INDUCE_EVAL", "test")
FRESH_SEED, FRESH_N = 20261205, 10000


def eval_splits(df=None):
    import numpy as np
    s = splits(df)
    if EVAL != "fresh":
        return s
    df = load_builder() if df is None else df
    rest = df.aid[(s.loc[df.aid] == "rest").to_numpy()].to_numpy()
    pick = rest[np.random.default_rng(FRESH_SEED).choice(len(rest), FRESH_N, replace=False)]
    s = s.replace({"test": "test_used"})
    s.loc[pick] = "test"
    return s


def eval_suffix():
    return "_fresh" if EVAL == "fresh" else ""
