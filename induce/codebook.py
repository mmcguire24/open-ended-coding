"""Hierarchical codebook with governance rules ported from survey-gap-graph kg/vocab_tool.py.

A term enters as 'provisional' only if it passes the same kind of audit a new
vocabulary term must pass there:
  - its label (and aliases) must not match an existing live term's label or alias;
  - it names 1-3 nearest existing terms, which must exist and be live;
  - it gives a one-line distinctness test against them;
  - it has a definition and include/exclude rules;
  - its parent exists and is live (the root is the question itself).
Merges and splits never delete: the old term keeps its id with status 'merged'
(merged_into) or 'split' (split_into), and every change is logged with its reason
and the evidence that flagged it. Tags on a split term go to the re-tag queue.
"""
import copy, datetime, json

ROOT_ID = "ROOT"
LIVE = ("active", "provisional")
STATUSES = ("active", "provisional", "merged", "split", "retired")


class Refused(ValueError):
    """A proposal or change the governance rules do not allow. The message says why."""


def norm(s):
    return " ".join(str(s).lower().replace("/", " ").replace("-", " ").replace("_", " ").split())


class Codebook:
    def __init__(self, question):
        self.version = 0
        self.question = question
        self.terms = {ROOT_ID: dict(id=ROOT_ID, label="issue facing the country", definition=question,
                                    include="", exclude="", parent=None, status="active", nearest=[],
                                    distinct_test="", aliases=[], introduced_by=None, version_added=0)}
        self.log = []
        self._n = 0

    # ---------- lookup ----------
    def live(self, include_root=False):
        return [t for t in self.terms.values() if t["status"] in LIVE and (include_root or t["id"] != ROOT_ID)]

    def resolve(self, tid):
        """Follow merges to the live term; returns None for split/retired/unknown ids."""
        seen = set()
        t = self.terms.get(tid)
        while t is not None and t["status"] == "merged":
            if t["id"] in seen:
                raise RuntimeError(f"merge loop at {tid}")
            seen.add(t["id"])
            t = self.terms.get(t["merged_into"])
        return t["id"] if t is not None and t["status"] in LIVE else None

    def children(self, tid):
        return [t["id"] for t in self.live() if t["parent"] == tid]

    def ancestors(self, tid):
        out = []
        while tid is not None:
            out.append(tid)
            tid = self.terms[tid]["parent"]
        return out

    def depth(self, tid):
        return len(self.ancestors(tid)) - 1

    def _label_owner(self, label, ignore=()):
        n = norm(label)
        for t in self.live(include_root=True):
            if t["id"] in ignore:
                continue
            if n == norm(t["label"]) or n in {norm(a) for a in t.get("aliases", [])}:
                return t["id"]
        return None

    # ---------- changes ----------
    def _log(self, action, **kw):
        self.log.append(dict(version=self.version, action=action, at=datetime.datetime.now().isoformat(timespec="seconds"), **kw))

    def _check(self, p, ignore=()):
        for f in ("label", "definition", "include", "exclude", "distinct_test"):
            if not str(p.get(f, "")).strip():
                raise Refused(f"missing {f}")
        owner = self._label_owner(p["label"], ignore)
        if owner:
            raise Refused(f"label '{p['label']}' matches existing term {owner} ({self.terms[owner]['label']}); tag with it or add an alias")
        for a in p.get("aliases", []):
            owner = self._label_owner(a, ignore)
            if owner:
                raise Refused(f"alias '{a}' matches existing term {owner}")
        parent = p.get("parent") or ROOT_ID
        if parent not in self.terms or self.terms[parent]["status"] not in LIVE:
            raise Refused(f"parent {parent} is not a live term")
        near = [x for x in p.get("nearest", []) if x]
        live_ids = {t["id"] for t in self.live()}
        if live_ids:   # the first terms under the root have nothing to be near
            if not 1 <= len(near) <= 3:
                raise Refused("name 1-3 nearest existing terms")
            bad = [x for x in near if x not in live_ids]
            if bad:
                raise Refused(f"nearest terms not live: {bad}")
        return parent, near

    def add(self, p, introduced_by=None, status="provisional"):
        """Add a proposed term. p: label, definition, include, exclude, parent, nearest, distinct_test, aliases."""
        parent, near = self._check(p)
        self._n += 1
        tid = f"T{self._n:03d}"
        self.terms[tid] = dict(id=tid, label=p["label"].strip(), definition=p["definition"].strip(),
                               include=p["include"].strip(), exclude=p["exclude"].strip(), parent=parent,
                               nearest=near, distinct_test=p["distinct_test"].strip(),
                               aliases=list(p.get("aliases", [])), status=status,
                               introduced_by=introduced_by, version_added=self.version)
        self._log("add", term=tid, label=p["label"], parent=parent, status=status, introduced_by=introduced_by)
        return tid

    def add_alias(self, tid, alias):
        owner = self._label_owner(alias, ignore=(tid,))
        if owner:
            raise Refused(f"alias '{alias}' matches existing term {owner}")
        self.terms[tid]["aliases"].append(alias)
        self._log("alias", term=tid, alias=alias)

    def set_rule(self, tid, field, text, reason, evidence=None):
        """Rewrite a term's include or exclude rule (e.g. when it names a term that does not exist)."""
        if field not in ("include", "exclude"):
            raise Refused(f"cannot edit field {field}")
        if tid not in self.terms or self.terms[tid]["status"] not in LIVE or tid == ROOT_ID:
            raise Refused(f"{tid} is not a live term")
        if not str(text).strip():
            raise Refused(f"empty {field} rule")
        old = self.terms[tid][field]
        self.terms[tid][field] = str(text).strip()
        self._log("set_rule", term=tid, field=field, old=old, new=self.terms[tid][field], reason=reason, evidence=evidence)

    def promote(self, tid, evidence):
        t = self.terms[tid]
        if t["status"] != "provisional":
            raise Refused(f"{tid} is {t['status']}, not provisional")
        t["status"] = "active"
        self._log("promote", term=tid, evidence=evidence)

    def retire(self, tid, reason, evidence=None):
        if tid == ROOT_ID:
            raise Refused("cannot retire the root")
        if self.children(tid):
            raise Refused(f"{tid} has live children; move or retire them first")
        self.terms[tid]["status"] = "retired"
        self._log("retire", term=tid, reason=reason, evidence=evidence)

    def merge(self, old, into, reason, evidence=None):
        if old == ROOT_ID or old == into:
            raise Refused("invalid merge")
        for x in (old, into):
            if self.terms.get(x, {}).get("status") not in LIVE:
                raise Refused(f"{x} is not a live term")
        for c in self.children(old):
            if c != into:
                self.terms[c]["parent"] = into
        t = self.terms[old]
        t["status"], t["merged_into"] = "merged", into
        self.terms[into]["aliases"].append(t["label"])
        if self.terms[into]["parent"] == old:
            self.terms[into]["parent"] = t["parent"]
        self._log("merge", term=old, into=into, reason=reason, evidence=evidence)

    def split(self, old, proposals, reason, evidence=None):
        """Replace `old` by 2+ new child-level terms (same parent as old). Returns new ids.
        Callers must send every answer tagged `old` to the re-tag queue."""
        if self.terms.get(old, {}).get("status") not in LIVE or old == ROOT_ID:
            raise Refused(f"{old} is not a live term")
        if len(proposals) < 2:
            raise Refused("a split needs at least two new terms")
        before = copy.deepcopy(self.terms), self._n, len(self.log)
        try:
            self.terms[old]["status"] = "split"        # frees its label for reuse by a part
            new = []
            fallback = [x for x in self.terms[old]["nearest"] if self.terms[x]["status"] in LIVE]
            refs = {}
            for p in proposals:
                near = []
                for x in p.get("nearest", []):
                    x = refs.get(x, x)
                    if x != old and x in self.terms and self.terms[x]["status"] in LIVE and x not in near:
                        near.append(x)
                near = near[:3] or (new[:1] + fallback)[:3]
                p = dict(p, parent=self.terms[old]["parent"], nearest=near)
                new.append(self.add(p, introduced_by=f"split:{old}", status="active"))
                if p.get("ref"):
                    refs[p["ref"]] = new[-1]
            for c in self.children(old):
                self.terms[c]["parent"] = new[0]
        except Refused:
            self.terms, self._n = before[0], before[1]
            del self.log[before[2]:]
            raise
        self.terms[old]["split_into"] = new
        self._log("split", term=old, into=new, reason=reason, evidence=evidence)
        return new

    def set_parent(self, tid, parent, reason, evidence=None):
        if tid == ROOT_ID:
            raise Refused("root has no parent")
        if self.terms.get(parent, {}).get("status") not in LIVE:
            raise Refused(f"parent {parent} is not a live term")
        if tid in self.ancestors(parent):
            raise Refused(f"{parent} is a descendant of {tid}: would make a cycle")
        old = self.terms[tid]["parent"]
        self.terms[tid]["parent"] = parent
        self._log("set_parent", term=tid, old=old, new=parent, reason=reason, evidence=evidence)

    def bump(self, note=""):
        self.version += 1
        self._log("version", note=note)
        return self.version

    # ---------- views ----------
    def render(self, statuses=LIVE):
        """Indented text tree for prompts: id, label, status, definition, include/exclude."""
        lines = [f"{ROOT_ID}: {self.question}"]

        def walk(tid, d):
            for c in sorted(self.children(tid), key=lambda x: self.terms[x]["label"]):
                t = self.terms[c]
                if t["status"] not in statuses:
                    continue
                pad = "  " * d
                flag = " (provisional)" if t["status"] == "provisional" else ""
                lines.append(f"{pad}{c}: {t['label']}{flag} - {t['definition']}")
                lines.append(f"{pad}    include: {t['include']} | exclude: {t['exclude']}")
                walk(c, d + 1)
        walk(ROOT_ID, 1)
        return "\n".join(lines)

    def to_dict(self):
        return dict(version=self.version, question=self.question, n=self._n, terms=self.terms, log=self.log)

    def save(self, path):
        json.dump(self.to_dict(), open(path, "w"), indent=1, ensure_ascii=False)

    @classmethod
    def load(cls, path):
        d = json.load(open(path))
        cb = cls(d["question"])
        cb.version, cb._n, cb.terms, cb.log = d["version"], d["n"], d["terms"], d["log"]
        return cb


class Tags:
    """Answer -> tags under a codebook version. Up to 3 term ids; first is primary.
    Special tag 'UNCODABLE'. Split terms put their answers on the re-tag queue."""
    UNCODABLE = "UNCODABLE"

    def __init__(self):
        self.tags = {}        # aid -> dict(version, terms)
        self.retag = set()

    def set(self, aid, terms, version):
        if not terms or len(terms) > 3:
            raise Refused("an answer takes 1-3 tags")
        self.tags[aid] = dict(version=version, terms=list(terms))
        self.retag.discard(aid)

    def resolve_all(self, cb):
        """Follow merges; queue answers whose tags hit split or retired terms."""
        for aid, t in self.tags.items():
            if t["terms"] == [self.UNCODABLE]:
                continue
            res = [cb.resolve(x) for x in t["terms"]]
            if any(r is None for r in res):
                self.retag.add(aid)
            t["terms"] = list(dict.fromkeys(r for r in res if r is not None)) or t["terms"]

    def primary(self, aid):
        t = self.tags.get(aid)
        return t["terms"][0] if t else None

    def counts(self):
        from collections import Counter
        return Counter(x for t in self.tags.values() for x in t["terms"])
