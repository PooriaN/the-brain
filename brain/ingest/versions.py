"""Versioned extractions of one stored source.

A source is its original bytes (immutable, ID from the hash). An extraction is one
reading of those bytes, identified by adapter name, adapter version, parameters and the
resulting method string. Re-extracting with a better adapter adds an extraction version
to the same source; it never creates a new source and never rewrites earlier passages.

On-disk layout under sources/<sid>/ in the canonical store:

- original.<ext>, source.json: unchanged from M1.
- passages.json: the legacy extraction made at add time. Never rewritten, so every
  existing citation <sid>:p<n> stays valid. No migration is needed: a source without an
  extractions/ folder simply has only this extraction, keyed "legacy".
- extractions/<key>/extraction.json: adapter, version, params, method, coverage, limits,
  passage count, and a map from the previous current extraction's passages to this one's.
- extractions/<key>/passages.json: passages with IDs <sid>:<key>:p<n>.
- extractions/current.json: {"key": ...}, the extraction search and new citations use.
  Absent means "legacy".

<key> is "x" plus eight hex digits of a hash of the identity, so re-running the same
adapter on the same source is idempotent.

Integration still needed elsewhere (outside this module, deliberately not edited here):
schema.PASSAGE_RE and CITE_RE must accept <sid>:<key>:p<n>, Brain.get and _PassageCache
must resolve through resolve_passage, and index.py must index current_passages.
"""

from __future__ import annotations

import hashlib
import json
import re

from ..service import Brain, ValidationFailed, canonical_json, payload_hash
from ..store import Snapshot, StoreError, now_iso
from . import registry

LEGACY = "legacy"
KEY_RE = re.compile(r"^x[0-9a-f]{8}$")
# Accepts legacy <sid>:p<n> and versioned <sid>:<key>:p<n>. Groups: sid, key or None, ordinal.
PASSAGE_ANY_RE = re.compile(r"^(src-[0-9a-f]{12}):(?:(x[0-9a-f]{8}):)?p(\d+)$")
LEGACY_METHOD_ADAPTERS = {"docx-stdlib-": "docx-stdlib", "markdown-blocks-": "markdown-stdlib", "text-paragraphs-": "text-stdlib",
                          "xlsx-stdlib-": "xlsx-stdlib", "csv-stdlib-": "csv-stdlib", "docling-": "docling"}


def extraction_key(adapter: str, version: str, params: dict, method: str) -> str:
    ident = json.dumps([adapter, str(version), params or {}, method], sort_keys=True, ensure_ascii=False)
    return "x" + hashlib.sha256(ident.encode()).hexdigest()[:8]


def _dir(sid: str, key: str) -> str:
    return f"sources/{sid}/extractions/{key}"


def current_key(snap: Snapshot, sid: str) -> str:
    path = f"sources/{sid}/extractions/current.json"
    return snap.read_json(path)["key"] if snap.has(path) else LEGACY


def _passages_path(sid: str, key: str) -> str:
    return f"sources/{sid}/passages.json" if key == LEGACY else f"{_dir(sid, key)}/passages.json"


def _legacy_sealed(snap: Snapshot, sid: str) -> list[dict] | None:
    """Legacy passages of a sealed source (D-048), or None if it is not sealed.
    A shredded source, or one whose key is unavailable, reads as empty."""
    if not snap.has(f"sources/{sid}/passages.sealed"):
        return None
    from .. import sealed

    try:
        return sealed.read_passages(snap, sid)
    except sealed.SealError:
        return []


def passages(snap: Snapshot, sid: str, key: str | None = None) -> list[dict]:
    key = key or current_key(snap, sid)
    if key == LEGACY and (sealed_ps := _legacy_sealed(snap, sid)) is not None:
        return [{**p, "extraction": key} for p in sealed_ps]
    path = _passages_path(sid, key)
    if not snap.has(path):
        raise StoreError(f"unknown extraction {key} of {sid}")
    return [{**p, "extraction": key} for p in snap.read_json(path)]


def current_passages(snap: Snapshot, sid: str) -> list[dict]:
    return passages(snap, sid)


def _legacy_entry(meta: dict) -> dict:
    ex = meta["extraction"]
    adapter = next((a for prefix, a in LEGACY_METHOD_ADAPTERS.items() if ex["method"].startswith(prefix)), None)
    return {"key": LEGACY, "adapter": adapter, "method": ex["method"], "coverage": ex["coverage"], "limits": ex["limits"],
            "passage_count": ex["passage_count"], "created": meta.get("received"), "op_id": meta.get("added_by_op")}


def list_extractions(snap: Snapshot, sid: str) -> list[dict]:
    path = f"sources/{sid}/source.json"
    if not snap.has(path):
        raise StoreError(f"unknown source {sid}")
    cur = current_key(snap, sid)
    out = [_legacy_entry(snap.read_json(path))]
    for p in sorted(snap.glob(f"sources/{sid}/extractions/", "/extraction.json")):
        e = snap.read_json(p)
        e.pop("carried_from", None)
        out.append(e)
    out.sort(key=lambda e: (e["key"] != LEGACY, e.get("created") or ""))
    for e in out:
        e["current"] = e["key"] == cur
    return out


class PassageResolver:
    """Resolve any passage ID ever issued, legacy or versioned, against one snapshot."""

    def __init__(self, snap: Snapshot):
        self.snap = snap
        self._by_file: dict[str, dict[str, dict]] = {}

    def get(self, pid: str) -> dict | None:
        m = PASSAGE_ANY_RE.match(pid)
        if not m:
            return None
        sid, key = m.group(1), m.group(2) or LEGACY
        path = _passages_path(sid, key)
        if path not in self._by_file:
            sealed_ps = _legacy_sealed(self.snap, sid) if key == LEGACY else None
            if sealed_ps is not None:
                self._by_file[path] = {p["id"]: {**p, "extraction": key} for p in sealed_ps}
            else:
                self._by_file[path] = {p["id"]: {**p, "extraction": key} for p in self.snap.read_json(path)} if self.snap.has(path) else {}
        return self._by_file[path].get(pid)


def resolve_passage(snap: Snapshot, pid: str) -> dict | None:
    return PassageResolver(snap).get(pid)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def _carry_map(old: list[dict], new: list[dict]) -> tuple[dict[str, str], int]:
    """Map each previous passage to the first unused new passage with the same normalised text."""
    pool: dict[str, list[str]] = {}
    for p in new:
        pool.setdefault(_norm(p["text"]), []).append(p["id"])
    mapping, missing = {}, 0
    for p in old:
        ids = pool.get(_norm(p["text"]))
        if ids:
            mapping[p["id"]] = ids.pop(0)
        else:
            missing += 1
    return mapping, missing


def _set_current_files(sid: str, key: str, op_id: str) -> dict:
    return {f"sources/{sid}/extractions/current.json": canonical_json({"key": key, "set_by_op": op_id})}


def set_current(brain: Brain, sid: str, key: str, actor: dict | None = None) -> dict:
    """Point search and new citations at an existing extraction. Old IDs keep resolving."""
    snap = brain.snapshot()
    if key != LEGACY and not snap.has(f"{_dir(sid, key)}/extraction.json"):
        raise ValidationFailed([f"unknown extraction {key} of {sid}"])
    if current_key(snap, sid) == key:
        return {"source_id": sid, "current": key, "changed": False}
    op_id = f"set-extraction-{sid}-{key}-{snap.rev[:12]}"
    change = {"type": "set_current_extraction", "actor": actor or {"kind": "agent", "name": "unknown"},
              "summary": f"Use extraction {key} of {sid}", "payload_hash": payload_hash({"sid": sid, "key": key, "base": snap.rev}),
              "source_id": sid, "extraction": key}
    receipt = brain._publish(snap, _set_current_files(sid, key, op_id), op_id, f"Use extraction {key} of {sid}", change)
    return {**receipt, "source_id": sid, "current": key, "changed": True}


def reextract(brain: Brain, sid: str, adapter: str | None = None, params: dict | None = None,
              actor: dict | None = None, make_current: bool = True) -> dict:
    """Extract a stored source again and record the result as a new extraction version."""
    snap = brain.snapshot()
    spath = f"sources/{sid}/source.json"
    if not snap.has(spath):
        raise ValidationFailed([f"unknown source {sid}"])
    meta = snap.read_json(spath)
    if meta.get("sealed"):
        # Re-extraction would write plaintext passages beside sealed ones (D-048). Sealed
        # extractions come later; until then sealed sources keep their first extraction.
        raise ValidationFailed([f"{sid} is sealed; re-extracting sealed sources is not supported yet"])
    data = snap.read(meta["original"])
    res = registry.run(data, meta["filename"], adapter, params)
    if res.get("adapter") is None:
        raise ValidationFailed(res["limits"])
    key = extraction_key(res["adapter"], res["adapter_version"], res["params"], res["method"])
    prev_key = current_key(snap, sid)
    prev = passages(snap, sid, prev_key)
    base = {"source_id": sid, "key": key, "adapter": res["adapter"], "adapter_version": res["adapter_version"],
            "method": res["method"], "coverage": res["coverage"], "limits": res["limits"]}

    if snap.has(f"{_dir(sid, key)}/extraction.json"):
        if prev_key == key or not make_current:
            return {**base, "duplicate": True, "current": prev_key, "message": "This extraction already exists; nothing was written."}
        return {**base, **set_current(brain, sid, key, actor), "duplicate": True}

    new = [{"id": f"{sid}:{key}:p{p['ordinal']}", **p} for p in res["passages"]]
    if prev_key == LEGACY and res["method"] == meta["extraction"]["method"] and [p["text"] for p in new] == [p["text"] for p in prev]:
        return {**base, "unchanged": True, "current": LEGACY,
                "message": "The legacy extraction already came from this adapter version with the same result; nothing was written."}

    op_id = f"reextract-{sid}-{key}"
    phash = payload_hash({"sid": sid, "key": key, "make_current": make_current})
    dup = brain._replay(snap, op_id, phash)
    if dup:
        return {**base, **dup}
    mapping, missing = _carry_map(prev, new)
    known = {"passages", "detection", "passed_over", "media_type", "params", "adapter", "adapter_version", "method", "coverage", "limits"}
    ext_meta = {
        **base,
        **{k: v for k, v in res.items() if k not in known},  # adapter-specific metadata, e.g. page count
        "params": res["params"],
        "media_type": res.get("media_type"),
        "passage_count": len(new),
        "created": now_iso(),
        "op_id": op_id,
        "carried_from": {"extraction": prev_key, "map": mapping, "unmatched_previous": missing},
    }
    files = {
        f"{_dir(sid, key)}/extraction.json": canonical_json(ext_meta),
        f"{_dir(sid, key)}/passages.json": canonical_json(new),
    }
    if make_current:
        files.update(_set_current_files(sid, key, op_id))
    change = {"type": "reextract_source", "actor": actor or {"kind": "agent", "name": "unknown"},
              "summary": f"Re-extract {meta['title']} with {res['adapter']} v{res['adapter_version']}",
              "payload_hash": phash, "source_id": sid, "extraction": key}
    receipt = brain._publish(snap, files, op_id, f"Re-extract source: {meta['title']} ({res['adapter']} v{res['adapter_version']})", change)
    return {
        **receipt, **base,
        "passages": len(new),
        "current": key if make_current else prev_key,
        "comparison": {
            "previous_extraction": prev_key,
            "previous_passages": len(prev),
            "new_passages": len(new),
            "previous_passages_carried_over": len(mapping),
            "previous_passages_without_exact_match": missing,
        },
    }
