"""Example answers for each induced H8 term, for the write-ups and the site.

Usage:  INDUCE_DATASET=nhs python analysis/h8_examples.py --run 1 --out docs/results/H8_nhs_examples.json
        INDUCE_DATASET=bes python analysis/h8_examples.py --run 1 --out docs/results/H8_bes_examples.json

Both datasets are public (BES Mellon et al. package: CC0; NHS pxtextmining data: published on GitHub
by NHS England under MIT). Examples are chosen by a fixed rule, not by hand:
  - only dev answers whose PRIMARY tag is the term (so the example shows what the term is for);
  - distinct normalised texts, ranked by how many answers gave that text, then shorter first, then text;
  - at most 40 words; no digits-only or empty texts;
  - NHS only: skip rows the dataset's labellers flagged as containing person-identifiable information
    or a safeguarding concern (in this file the PII column is empty, so this removes only safeguarding rows);
    skip any text with a capitalised word mid-sentence outside a short allowlist (it may be a name);
    skip any text mentioning self-harm, suicide, or a named mental-health symptom or test.
This script reads the labellers' PII / safeguarding flags only to decide what may be published.
They are never passed to the builder.
"""
import argparse, json, os, re, sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from induce.data import CACHE, DATASET, NHS_FILE, load_builder, norm_text   # noqa: E402

MAX_WORDS = 40
PER_TERM = 5
ALLOWED_CAPS = {"I", "I'm", "I've", "I'd", "I'll", "NHS", "GP", "GPs", "A&E", "Covid", "COVID", "Christmas", "English",
                "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "OK", "Ok", "TV", "Wi-Fi",
                "WiFi", "Wifi", "111", "999", "PTS", "CAMHS", "OT", "A", "Dr", "UK", "Britain", "British", "Zoom", "Teams"}
SENSITIVE = re.compile(r"suicid|self.?harm|kill (my|him|her)self|end (my|his|her) life|overdose|hallucinat|memory test|schizophren", re.I)


def possible_name(raw):
    """True if a capitalised word appears mid-sentence (could be a person's or place's name)."""
    for sent in re.split(r"(?<=[.!?])\s+|\n", raw):
        words = re.findall(r"[A-Za-z][A-Za-z'&-]*", sent)
        for w in words[1:]:
            if w[0].isupper() and w not in ALLOWED_CAPS and not w.isupper():
                return True
    return False


def unpublishable_ids():
    if DATASET != "nhs":
        return set()
    import pandas as pd
    d = pd.read_csv(NHS_FILE)
    pii = d["Person identifiable info?"].fillna("").astype(str).str.strip().str.lower()
    flag = pii.isin(["y", "yes", "1", "1.0", "true"])
    if "Safeguarding concerns?" in d:
        flag |= d["Safeguarding concerns?"].fillna(0).astype(float) > 0
    return set(d.loc[flag, "Comment ID"].astype(str))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rdir = os.path.join(CACHE, f"run_{a.run}")
    tags = json.load(open(os.path.join(rdir, "tags.json")))["tags"]
    cb = json.load(open(os.path.join(rdir, "codebook.json")))
    text = dict(zip(*[load_builder()[c] for c in ("aid", "text")]))
    blocked = unpublishable_ids()

    by_term = defaultdict(Counter)       # term -> normalised text -> count
    shown = {}                           # normalised text -> one original spelling
    skipped = Counter()
    for aid, t in tags.items():
        raw = str(text[aid]).strip()
        k = norm_text(raw)
        if aid in blocked:
            skipped["flagged_pii_or_safeguarding"] += 1; continue
        if SENSITIVE.search(raw):
            skipped["sensitive_wording"] += 1; continue
        if DATASET == "nhs" and possible_name(raw):
            skipped["possible_name"] += 1; continue
        if not re.search(r"[A-Za-z]", raw) or len(raw.split()) > MAX_WORDS:
            skipped["empty_or_too_long"] += 1; continue
        by_term[t["terms"][0]][k] += 1
        shown.setdefault(k, raw)

    out = {}
    for tid, c in by_term.items():
        ranked = sorted(c.items(), key=lambda kv: (-kv[1], len(kv[0]), kv[0]))[:PER_TERM]
        out[tid] = [dict(text=shown[k], n=n) for k, n in ranked]
    label = {k: v["label"] for k, v in cb["terms"].items()}
    json.dump(dict(dataset=DATASET, run=a.run, rule=__doc__.split("Examples are chosen")[1].strip(),
                   per_term=PER_TERM, max_words=MAX_WORDS, skipped=dict(skipped),
                   examples={k: dict(label=label.get(k, k), examples=v) for k, v in sorted(out.items())}),
              open(a.out, "w"), indent=1, ensure_ascii=False)
    print(f"{a.out}: {len(out)} terms, skipped {dict(skipped)}")


if __name__ == "__main__":
    main()
