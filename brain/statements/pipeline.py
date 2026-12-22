"""Extract, derive and audit end to end. Builds statement sets; publishing is a separate
step through the governed writer (storage.submit), so a dry run writes nothing."""

from __future__ import annotations

from ..ingest import versions
from ..store import now_iso
from . import audit as audit_mod
from . import consolidate, derive as derive_mod, extract as extract_mod, model, relate, storage
from .backend import Backend, prompt_hash

DERIVE_VERSION = "1"


def producer_for(backend: Backend) -> dict:
    d = backend.describe()
    return {"extractor_version": model.EXTRACTOR_VERSION, "backend": d["backend"], "model": d["model"],
            "prompt": prompt_hash(extract_mod.SYSTEM, consolidate.KEYS_PROMPT)}


def extract(snap, sid: str, backend: Backend, keys=None, log=None, max_chars: int = extract_mod.WINDOW_CHARS) -> dict:
    """A draft statement set for one source (no relations yet)."""
    subjects, known_keys = storage.known_vocabulary(snap, keys, exclude=sid)
    ext = extract_mod.extract_source(snap, sid, backend, subjects, known_keys, max_chars=max_chars, log=log)
    sts, merged = consolidate.merge_duplicates(ext["statements"])
    sts, key_merges = consolidate.reconcile_keys(sts, backend, ext["subjects"])
    sts, merged2 = consolidate.merge_duplicates(sts)
    used = {s for st in sts for s in st["subjects"]}
    report = {**ext["report"], "duplicates_merged": len(merged) + len(merged2), "key_merges": key_merges, "statements": len(sts)}
    return storage.build_set(sid, ext["extraction"], producer_for(backend), sts,
                             {k: v for k, v in ext["subjects"].items() if k in used}, report=report, created=now_iso())


def derive(snap, sid: str, backend: Backend | None, keys=None, adjudicate: bool = True) -> dict:
    """A new run of a source's current set with derived, adjudicated and audited relations."""
    base = storage.load_set(snap, sid, keys=keys)
    if base is None:
        raise ValueError(f"no readable statement set for {sid}; run extract first")
    return derive_set(snap, base, backend, adjudicate)


def derive_set(snap, base: dict, backend: Backend | None, adjudicate: bool = True) -> dict:
    """Derive from a given set, published or not (a dry run derives before publishing)."""
    sid = base["source_id"]
    sts = [dict(st, source_id=sid) for st in base["statements"]]
    rels, decided = derive_mod.derive(sts)
    rel_report = {"candidates": 0}
    if adjudicate and backend is not None:
        adj, rel_report = relate.adjudicate(sts, decided, backend)
        rels += adj
    resolver = versions.PassageResolver(snap)
    kept, report = audit_mod.apply(sts, rels, resolver.get, lambda s: snap.read_json(f"sources/{s}/source.json"), backend)
    d = backend.describe() if backend else {"backend": "none", "model": "none"}
    producer = {**base["producer"], "derive": {"version": DERIVE_VERSION, "backend": d["backend"], "model": d["model"],
                                               "adjudicated": bool(adjudicate and backend), "prompt": prompt_hash(relate.PROMPT, audit_mod.PROMPT)}}
    counts: dict[str, int] = {}
    for r in kept:
        counts[r["type"]] = counts.get(r["type"], 0) + 1
    return storage.build_set(sid, base["extraction"], producer, sts, base["subjects"], relations=kept,
                             report={**base.get("report", {}), "derived_from_run": base["run"], "relations": counts, "adjudication": rel_report},
                             audit=report, created=now_iso())


def audit_report(snap, sid: str, backend: Backend | None = None, keys=None) -> dict:
    """Re-audit the current set without writing: structure, quotes and (with a backend) revisions."""
    s = storage.load_set(snap, sid, keys=keys)
    if s is None:
        raise ValueError(f"no readable statement set for {sid}")
    sts = [dict(st, source_id=sid) for st in s["statements"]]
    resolver = versions.PassageResolver(snap)
    _kept, rep = audit_mod.apply(sts, [dict(r) for r in s["relations"]], resolver.get,
                                 lambda x: snap.read_json(f"sources/{x}/source.json"), backend)
    return {"source_id": sid, "run": s["run"], **rep}
