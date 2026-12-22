"""The statement tier on disk, and the governed-writer operation that publishes it.

Schema choice (documented in docs/statements.md): statements are a derived tier, not a
new record kind. A record kind would put thousands of machine statements into records/,
into approval fingerprints, status counts, the vault and the search index. Instead one
additive operation, put_statement_set, goes through Brain.submit_change and writes:

- statements/<sid>/<run>.json: one extraction run of one source (statements, subjects,
  relations within the source, the audit and the extraction report); or, for a sealed
  source, statements/<sid>/<run>.sealed, encrypted with the source's own key, plus
  statements/<sid>/<run>.index.json holding only ids, kinds, passage ids and quote
  hashes;
- statements/<sid>/current.json: which run is current for that source.

A run is identified by the source, its passage extraction and the producer (extractor
version, backend, model, prompt hash, derive settings), so an earlier run is never
rewritten. The change record keeps a stub (ids, counts, a hash), never the statements,
so no quote from a sealed source reaches changes/. Shredding a source destroys its key
and with it every statement derived from it.

Relations across sources are not stored: they are recomputed at query time from the
stored statements (retrieve.py), so reason text built from two sealed sources never
lands in a plain file.
"""

from __future__ import annotations

import hashlib
import json

from .. import quotes
from .. import sealed as sealed_mod
from ..ingest import versions
from . import model

OP = "put_statement_set"
ROOT = "statements"


def _canonical(obj) -> bytes:
    return (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode()


def set_paths(sid: str, run: str) -> dict:
    base = f"{ROOT}/{sid}/{run}"
    return {"plain": f"{base}.json", "sealed": f"{base}.sealed", "index": f"{base}.index.json", "current": f"{ROOT}/{sid}/current.json"}


def current_run(snap, sid: str) -> str | None:
    p = f"{ROOT}/{sid}/current.json"
    return snap.read_json(p)["run"] if snap.has(p) else None


def source_ids(snap) -> list[str]:
    return sorted({p.split("/")[1] for p in snap.glob(f"{ROOT}/", "/current.json")})


def load_set(snap, sid: str, run: str | None = None, keys=None) -> dict | None:
    """One run of a source's statements; None when there is none or it cannot be read
    (a sealed source whose key is unavailable or destroyed)."""
    run = run or current_run(snap, sid)
    if not run:
        return None
    paths = set_paths(sid, run)
    if snap.has(paths["plain"]):
        return snap.read_json(paths["plain"])
    if snap.has(paths["sealed"]):
        key = (keys or sealed_mod.default_keys()).get(sid)
        if key is None:
            return None
        try:
            return json.loads(sealed_mod.unseal(key, snap.read(paths["sealed"])))
        except sealed_mod.SealError:
            return None
    return None


def load_all(snap, keys=None) -> tuple[list[dict], list[str]]:
    """Current runs of every source, each statement tagged with its source_id; and the
    sources whose statements could not be read."""
    sets, unreadable = [], []
    for sid in source_ids(snap):
        s = load_set(snap, sid, keys=keys)
        if s is None:
            unreadable.append(sid)
            continue
        for st in s["statements"]:
            st["source_id"] = sid
        sets.append(s)
    return sets, unreadable


def known_vocabulary(snap, keys=None, exclude: str | None = None) -> tuple[dict, dict]:
    """Subjects and keys already used across the store, so a new source reuses them."""
    subjects, ks = {}, {}
    for s in load_all(snap, keys)[0]:
        if s["source_id"] == exclude:
            continue
        subjects.update({k: v for k, v in s.get("subjects", {}).items() if k not in subjects})
        for st in s["statements"]:
            if st.get("key") and st["key"] not in ks:
                ks[st["key"]] = st.get("value") or "(denied)"
    return subjects, ks


def sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def build_set(source_id: str, extraction: str, producer: dict, statements: list[dict], subjects: dict,
              relations: list[dict] | None = None, report: dict | None = None, audit: dict | None = None, created: str = "") -> dict:
    clean = [{k: v for k, v in st.items() if k != "source_id"} for st in statements]
    return {"source_id": source_id, "extraction": extraction, "run": model.run_key(source_id, extraction, producer),
            "status": "draft", "producer": producer, "created": created, "subjects": subjects, "statements": clean,
            "relations": relations or [], "report": report or {}, "audit": audit or {}}


def operation(stset: dict) -> dict:
    return {"op": OP, "set": stset}


def stub(op: dict) -> dict:
    s = op.get("set") or {}
    return {"op": OP, "source_id": s.get("source_id"), "run": s.get("run"), "sha256": sha(s),
            "statements": len(s.get("statements") or []), "relations": len(s.get("relations") or [])}


def contains_sealed(snap, op: dict) -> bool:
    sid = (op.get("set") or {}).get("source_id", "")
    p = f"sources/{sid}/source.json"
    return snap.has(p) and sealed_mod.is_sealed(snap.read_json(p))


def prepare(snap, op: dict, actor: dict, op_id: str, keys=None) -> tuple[list[str], dict, dict]:
    """Validate a put_statement_set operation. Returns (errors, files to write, change-record stub)."""
    s = op.get("set")
    if not isinstance(s, dict):
        return ["set is required"], {}, {}
    errs: list[str] = []
    sid = str(s.get("source_id", ""))
    meta_path = f"sources/{sid}/source.json"
    if not snap.has(meta_path):
        return [f"unknown source {sid}"], {}, {}
    if snap.has(f"sources/{sid}/shredded.json"):
        return [f"{sid} was erased; nothing can be derived from it"], {}, {}
    meta = snap.read_json(meta_path)
    is_sealed = sealed_mod.is_sealed(meta)
    key = None
    if is_sealed:
        key = (keys or sealed_mod.default_keys()).get(sid)
        if key is None:
            return [f"the key for sealed source {sid} is not available"], {}, {}
    if actor.get("kind") != "user" and s.get("status") != "draft":
        errs.append("agents write statement sets as draft only (D-055)")
    if s.get("status") not in ("draft", "needs_review", "accepted", "rejected", "superseded"):
        errs.append("status is not a known status")
    producer = s.get("producer")
    if not isinstance(producer, dict) or not producer:
        errs.append("producer is required (extractor version, backend, model, prompt hash)")
        producer = {}
    extraction = str(s.get("extraction", ""))
    run = model.run_key(sid, extraction, producer)
    if s.get("run") != run:
        errs.append(f"run must be {run}, computed from source, extraction and producer")
    paths = set_paths(sid, run)
    if snap.has(paths["plain"]) or snap.has(paths["sealed"]):
        errs.append(f"run {run} of {sid} already exists; an earlier run is never rewritten")
    sts = s.get("statements")
    rels = s.get("relations") or []
    subjects = s.get("subjects") or {}
    if not isinstance(sts, list):
        return errs + ["statements must be a list"], {}, {}
    resolver = versions.PassageResolver(snap)
    ids: set[str] = set()
    for st in sts:
        e = model.validate_statement(st)
        if st.get("id") in ids:
            e.append(f"{st.get('id')}: duplicate id")
        ids.add(st.get("id"))
        for sub in st.get("subjects") or []:
            if sub not in subjects:
                e.append(f"{st.get('id')}: subject {sub} is not listed in subjects")
        if not e:
            for n, ev in enumerate(st["evidence"]):
                pid = ev["passage"]
                if not pid.startswith(sid + ":"):
                    e.append(f"{st['id']}: evidence {pid} is not a passage of {sid}")
                    continue
                p = resolver.get(pid)
                if p is None:
                    e.append(f"{st['id']}: evidence passage {pid} does not exist")
                    continue
                g = quotes.grade(ev["quote"], p["text"])
                if g["grade"] == "none" or g["grade"] != ev.get("grade"):
                    e.append(f"{st['id']}: quote grades {g['grade']} against {pid}, recorded as {ev.get('grade')}")
                if ev.get("quote_sha256") != model.quote_sha256(ev["quote"]):
                    e.append(f"{st['id']}: quote_sha256 does not match the quote")
                if n == 0:
                    # Attribution is computed from the passage, never accepted from the producer.
                    att = model.attribution(p, meta)
                    for f in ("speaker", "turn", "said_on"):
                        if st.get(f) != att[f]:
                            e.append(f"{st['id']}: {f} must be {att[f]!r} (from the passage heading), not {st.get(f)!r}")
                    if st.get("speaker") == "User" and not model.users_own_words(p, ev["quote"]):
                        e.append(f"{st['id']}: a User statement must quote the user's own words, not a line they quoted (D-048)")
            if st.get("verified") != any(ev.get("grade") in model.VERIFIED_GRADES for ev in st["evidence"]):
                e.append(f"{st['id']}: verified must say whether any quote matched exactly or normalised")
        errs += e
    rids: set[str] = set()
    for r in rels:
        e = model.validate_relation(r, ids)
        if r.get("id") in rids:
            e.append(f"{r.get('id')}: duplicate relation id")
        rids.add(r.get("id"))
        if r.get("id") != model.relation_id(r.get("type", ""), r.get("source", ""), r.get("target", "")):
            e.append(f"{r.get('id')}: id does not match its type and ends")
        errs += e
    if errs:
        return errs, {}, {}
    body = _canonical(s)
    files: dict[str, bytes] = {paths["current"]: _canonical({"run": run, "set_by_op": op_id})}
    if is_sealed:
        files[paths["sealed"]] = sealed_mod.seal(key, body)
        files[paths["index"]] = _canonical({
            "source_id": sid, "run": run, "status": s["status"], "sealed": True,
            "statements": [{"id": st["id"], "kind": st["kind"], "passages": [e["passage"] for e in st["evidence"]],
                            "quote_sha256": [e["quote_sha256"] for e in st["evidence"]]} for st in sts],
            "relations": [{"id": r["id"], "type": r["type"], "source": r["source"], "target": r["target"], "basis": r["basis"]} for r in rels],
        })
    else:
        files[paths["plain"]] = body
    return [], files, {**stub(op), "sealed": is_sealed}


def submit(brain, stset: dict, actor: dict, op_id: str | None = None, summary: str | None = None) -> dict:
    snap = brain.snapshot()
    op_id = op_id or f"statements-{stset['source_id']}-{stset['run']}"
    return brain.submit_change({"op_id": op_id, "base_revision": snap.rev,
                                "summary": summary or f"Statements (draft) for {stset['source_id']}, run {stset['run']}",
                                "operations": [operation(stset)]}, actor)
