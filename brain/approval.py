"""Central policy and approval fingerprints.

An approval attaches to exactly what was reviewed: the record content, the text of the
passages it cites and the approval-relevant policy version. If any of these change, or a
cited text is missing from a newer version of its source (D-040), the approval is stale and the record needs
review again. The check runs whenever a record is read; nothing is silently rewritten.
"""

from __future__ import annotations

import hashlib
import json

DEFAULT_POLICY = {
    "version": 1,
    "approval_version": 1,
    "description": "Central Brain policy. Projects inherit it and cannot override it (WD-007).",
    "agent_may_set_status": ["draft", "needs_review", "superseded"],
    "user_review_required_for": ["accepted", "rejected"],
    "approval_invalidated_by": ["record_content", "cited_passage_text", "cited_text_missing_from_newer_source_version", "approval_version"],
    "assistant_generated_cannot_corroborate": True,
    "rules_require_agreement_evidence": True,
}

# Fields that are not part of what a reviewer approves.
NON_CONTENT = {"revision", "updated", "last_op", "created", "reviews", "approval", "status", "review_question", "pending_change", "signatures_pending"}


def load_policy(snap) -> dict:
    return snap.read_json("policy.json") if snap.has("policy.json") else dict(DEFAULT_POLICY)


def content_hash(rec: dict) -> str:
    body = {k: v for k, v in rec.items() if k not in NON_CONTENT}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def passage_hashes(rec: dict, passage_text) -> dict:
    out = {}
    for ev in rec.get("evidence", []) + (rec.get("agreement") or {}).get("evidence", []):
        text = passage_text(ev["passage"])
        out[ev["passage"]] = hashlib.sha256((text or "").encode()).hexdigest() if text is not None else None
    return out


def fingerprint(rec: dict, passage_text, policy: dict, by: str, at: str, op: str, **extra) -> dict:
    return {
        "content_hash": content_hash(rec),
        "passage_hashes": passage_hashes(rec, passage_text),
        "approval_version": policy.get("approval_version", 1),
        "by": by,
        "at": at,
        "op": op,
        **extra,
    }


def supersession(snap) -> dict[str, str]:
    """Map old source id -> newer source id that supersedes it."""
    out = {}
    for path in snap.glob("sources/", "/source.json"):
        meta = snap.read_json(path)
        if meta.get("supersedes"):
            out[meta["supersedes"]] = meta["id"]
    return out


def latest_version(sid: str, superseded: dict[str, str]) -> str:
    seen = set()
    while sid in superseded and sid not in seen:
        seen.add(sid)
        sid = superseded[sid]
    return sid


def check(rec: dict, passage_text, policy: dict, superseded: dict[str, str], text_in_source=None) -> dict:
    """Return {'state': none|valid|stale, 'reasons': [...]} for an accepted or rejected record."""
    appr = rec.get("approval")
    if rec.get("status") not in ("accepted", "rejected"):
        return {"state": "none", "reasons": []}
    if not appr:
        return {"state": "stale", "reasons": ["no approval fingerprint recorded"]}
    reasons = []
    if appr["content_hash"] != content_hash(rec):
        reasons.append("record content changed since it was reviewed")
    now = passage_hashes(rec, passage_text)
    for pid, h in appr.get("passage_hashes", {}).items():
        if now.get(pid) != h:
            reasons.append(f"cited passage {pid} changed or is no longer cited")
    for pid in now:
        if pid not in appr.get("passage_hashes", {}):
            reasons.append(f"new evidence {pid} added after review")
    notes = []
    for pid in now:
        sid = pid.split(":")[0]
        if sid in superseded:
            # D-040: a newer version of the source only invalidates the approval when the
            # cited text itself is no longer in the latest version.
            latest = latest_version(sid, superseded)
            text = passage_text(pid)
            if text_in_source is not None and text is not None and text_in_source(latest, text):
                notes.append(f"{sid} has a newer version {latest}; the cited text of {pid} is unchanged there")
            else:
                reasons.append(f"cited source {sid} is superseded by {latest} and the text of {pid} changed or is gone")
    if appr.get("approval_version") != policy.get("approval_version", 1):
        reasons.append("approval policy changed since review")
    return {"state": "stale" if reasons else "valid", "reasons": sorted(set(reasons)), "notes": notes}
