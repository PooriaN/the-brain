"""Retrieval through statements: what is current about X, what replaced Y, what contradicts Z.

Plain functions over a snapshot, used by the MCP tools, the CLI and a benchmark arm.
Relations within a source come from its stored, audited set. Relations across sources
are recomputed here with the same code (derive.py), so they never sit in a plain file;
they carry basis "derived" and scope "cross_source", and have not been model-audited.
A set that was extracted but not yet derived gets its within-source relations computed
here too, also marked unchecked.
Every answer cites passage ids. Statements stay draft (D-055): answers say so.
"""

from __future__ import annotations

from . import derive as derive_mod
from . import model, storage


class View:
    def __init__(self, snap, keys=None):
        self.sets, self.unreadable = storage.load_all(snap, keys)
        self.statements = {st["id"]: st for s in self.sets for st in s["statements"]}
        self.subjects = {k: v for s in self.sets for k, v in s.get("subjects", {}).items()}
        self.relations = [dict(r, scope="within_source") for s in self.sets for r in s.get("relations", [])]
        # Sets not yet derived get their within-source relations computed here, unaudited.
        underived = {s["source_id"] for s in self.sets if not s.get("producer", {}).get("derive")}
        computed, _ = derive_mod.derive(list(self.statements.values()))
        have = {r["id"] for r in self.relations}
        for r in computed:
            a, b = self.statements[r["source"]], self.statements[r["target"]]
            if r["id"] in have:
                continue
            if a["source_id"] != b["source_id"]:
                self.relations.append(dict(r, scope="cross_source", audit={"verdict": "unchecked"}))
            elif a["source_id"] in underived:
                self.relations.append(dict(r, scope="within_source", audit={"verdict": "unchecked"}))

    def match(self, query: str) -> list[dict]:
        """Statements about a subject, a property key, a statement id or words of the text."""
        q = query.strip()
        if q in self.statements:
            return [self.statements[q]]
        slug, key, words = model.subject_slug(q), model.key_slug(q), model.normalise_name(q).split()
        subs = {s for s, v in self.subjects.items() if slug and (slug == s or slug in s or model.subject_slug(v.get("name", "")) == slug)}
        out = []
        for st in self.statements.values():
            text = model.normalise_name(st["text"])
            if subs & set(st["subjects"]) or (key and st.get("key") == key) or (words and all(w in text for w in words)):
                out.append(st)
        return sorted(out, key=lambda s: (s.get("said_on") or "", s["source_id"], s.get("order", 0)))


def cite(st: dict) -> dict:
    return {"id": st["id"], "text": st["text"], "kind": st["kind"], "polarity": st["polarity"], "key": st.get("key") or None,
            "value": st.get("value") or None, "subjects": st["subjects"], "speaker": st["speaker"], "speaker_basis": st.get("speaker_basis"),
            "said_on": st.get("said_on"), "occurred_on": st.get("occurred_on"), "source_id": st["source_id"],
            "citations": [e["passage"] for e in st["evidence"]], "verified_quote": st.get("verified"), "status": "draft"}


def _rel(r: dict) -> dict:
    return {k: r.get(k) for k in ("id", "type", "source", "target", "basis", "scope", "reason", "audit", "flags") if r.get(k) is not None}


def current_about(view: View, x: str) -> dict:
    hits = view.match(x)
    ids = {h["id"] for h in hits}
    replaced_by: dict[str, list[dict]] = {}
    contested: dict[str, list[dict]] = {}
    for r in view.relations:
        if r["type"] == "supersedes" and r["target"] in ids:
            replaced_by.setdefault(r["target"], []).append(r)
        if r["type"] == "contradicts" and (r["source"] in ids or r["target"] in ids):
            for end in (r["source"], r["target"]):
                contested.setdefault(end, []).append(r)
    current, replaced, unrealised = [], [], []
    for st in hits:
        item = cite(st)
        if st["id"] in contested:
            item["contested_by"] = [_rel(r) for r in contested[st["id"]]]
        if st["id"] in replaced_by:
            item["replaced_by"] = [_rel(r) for r in replaced_by[st["id"]]]
            replaced.append(item)
        elif st["kind"] in model.UNREALISED_KINDS:
            unrealised.append(item)
        else:
            current.append(item)
    return {"query": x, "current": current, "replaced": replaced, "wanted_or_proposed": unrealised,
            "unreadable_sources": view.unreadable, "note": "Statements are derived drafts (D-055); cite the passages, not the statements."}


def what_replaced(view: View, y: str) -> dict:
    out = []
    sup = {}
    for r in view.relations:
        if r["type"] == "supersedes":
            sup.setdefault(r["target"], []).append(r)
    for st in view.match(y):
        chain, cur, seen = [], st["id"], {st["id"]}
        while cur in sup:
            r = sup[cur][-1]
            chain.append({"relation": _rel(r), "replacement": cite(view.statements[r["source"]])})
            cur = r["source"]
            if cur in seen:
                break
            seen.add(cur)
        if chain:
            out.append({"statement": cite(st), "replaced_by": chain, "now_current": chain[-1]["replacement"]["id"]})
    return {"query": y, "replacements": out, "unreadable_sources": view.unreadable}


def what_contradicts(view: View, z: str) -> dict:
    ids = {st["id"] for st in view.match(z)}
    out = []
    for r in view.relations:
        if r["type"] == "contradicts" and (r["source"] in ids or r["target"] in ids):
            out.append({"relation": _rel(r), "a": cite(view.statements[r["source"]]), "b": cite(view.statements[r["target"]])})
    return {"query": z, "contradictions": out, "unreadable_sources": view.unreadable}


def ask(snap, kind: str, query: str, keys=None) -> dict:
    """One entry point for MCP tools and a benchmark arm: kind is current, replaced or contradicts."""
    view = View(snap, keys)
    fn = {"current": current_about, "replaced": what_replaced, "contradicts": what_contradicts}[kind]
    return fn(view, query)
