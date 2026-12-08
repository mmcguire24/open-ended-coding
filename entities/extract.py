"""E1: mention extraction (fresh tool-less Haiku calls via qgraph/encode_cli.sh).

    python -m entities.extract requests RUN AIDFILE      # AIDFILE: one answer id per line -> data/raw/entities/RUN/req/*.txt
    python -m entities.extract apply RUN                 # replies -> data/raw/entities/RUN/mentions.json

mentions.json: {aid: [[canonical name, kind], ...]}. Batches carry short ids only (a1..), never respondent ids.
"""
import glob, json, os, re, sys
from .data import OUT, QTEXT, answers

BATCH, MAX_WORDS = 40, 200
KINDS = ("person", "organisation", "law_or_policy", "event", "media", "place", "other_named")

PROMPT = """Task: find the named entities mentioned in short survey answers.

The answers were given in the United States in {year}, before that year's presidential election. Each answer is a
reply to the question shown before it.

For each answer, list every mention of a specific thing with its own identity in the real world, of these kinds:
- person: a specific public figure (politician, official, celebrity), however written: full name, surname, nickname,
  misspelling or role ("the president" in {year} means {president}). Do NOT list private individuals (family,
  neighbours, friends, the respondent) or anyone who is not a public figure.
- organisation: a named party, government body, court, company, union, movement or group with a proper name
  (for example Congress, the Supreme Court, the NRA, Black Lives Matter).
- law_or_policy: a named law, programme, court case or amendment (for example Obamacare, the Second Amendment).
- event: a named event (for example the COVID-19 pandemic, the impeachment of Donald Trump).
- media: a named news outlet or platform.
- place: a named country, state or city.
- other_named: any other proper-named thing.

Do NOT list: generic groups (immigrants, the rich, liberals, Democrats as people), issues or concepts (abortion,
the economy, taxes, racism, health care in general), and not the party that the question itself asks about.

For each mention give the canonical English name of the referent as Wikipedia would title it (for example
"Donald Trump", "Affordable Care Act", "COVID-19 pandemic", "Democratic Party (United States)") and its kind.
List each referent once per answer.

Reply with one JSON object with every answer id as a key and a list of [name, kind] pairs as its value
(an empty list if the answer names nothing), for example {{"a1": [["Joe Biden", "person"]], "a2": []}}.

{items}
"""


def _trim(t):
    w = str(t).split()
    return " ".join(w[:MAX_WORDS]) + (" ..." if len(w) > MAX_WORDS else "")


def requests(run, aidfile):
    aids = [l.strip() for l in open(aidfile) if l.strip()]
    year = int(aids[0].split("_")[0])
    pres = {2020: "Donald Trump", 2016: "Barack Obama"}[year]
    a = answers(year).set_index("aid").loc[aids]
    d = os.path.join(OUT, run, "req")
    os.makedirs(d, exist_ok=True)
    meta = {}
    for b in range(0, len(aids), BATCH):
        chunk = aids[b:b + BATCH]
        items = "\n".join(f"a{i + 1}. Question: {QTEXT[a.loc[x, 'q']]}\n    Answer: {_trim(a.loc[x, 'text'])}"
                          for i, x in enumerate(chunk))
        name = f"b{b // BATCH:04d}"
        open(os.path.join(d, name + ".txt"), "w").write(PROMPT.format(year=year, president=pres, items=items))
        meta[name] = chunk
    json.dump(meta, open(os.path.join(OUT, run, "batches.json"), "w"))
    print(len(meta), "requests")


def _parse(text):
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0)) if m else None


def apply(run):
    base = os.path.join(OUT, run)
    meta = json.load(open(os.path.join(base, "batches.json")))
    ment, bad = {}, []
    for name, chunk in meta.items():
        p = os.path.join(base, "rep", name + ".json")
        try:
            r = _parse(open(p).read())
        except Exception:
            r = None
        if not isinstance(r, dict):
            bad.append(name)
            continue
        for i, aid in enumerate(chunk):
            v = r.get(f"a{i + 1}", [])
            out, seen = [], set()
            for e in v if isinstance(v, list) else []:
                if isinstance(e, (list, tuple)) and len(e) >= 2 and str(e[0]).strip():
                    nm, kd = str(e[0]).strip(), str(e[1]).strip().lower()
                    kd = kd if kd in KINDS else "other_named"
                    if nm.lower() not in seen:
                        seen.add(nm.lower()); out.append([nm, kd])
            ment[aid] = out
    json.dump(ment, open(os.path.join(base, "mentions.json"), "w"))
    print(f"{len(ment)} answers, {sum(map(len, ment.values()))} mentions; bad batches: {bad}")
    return bad


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "requests":
        requests(sys.argv[2], sys.argv[3])
    elif cmd == "apply":
        apply(sys.argv[2])
