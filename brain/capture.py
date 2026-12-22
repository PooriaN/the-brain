"""Session capture through an intake queue (D-043, refined by D-048).

The Claude Code hook only enqueues: it writes a small ticket naming the transcript into
.brain-cache/intake/queue/ and returns. It never writes to the store, so it can never
race the governed writer or make another writer's base stale.

`brain intake` drains the queue through the governed writer: it converts each
transcript with speaker-accurate labels, runs the intake guard (secrets redacted, work
material held for the user), and adds the result as a sealed source that supersedes the
previous import of the same session. It uses no model.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from . import conversation, guard
from .service import Brain

THROTTLE_SECONDS = 30 * 60
PROJECTS = Path.home() / ".claude" / "projects"


def _transcript(payload: dict) -> Path | None:
    tp = payload.get("transcript_path")
    if tp and Path(tp).exists():
        return Path(tp)
    sid = payload.get("session_id")
    if sid:
        hits = list(PROJECTS.glob(f"*/{sid}.jsonl"))
        if hits:
            return hits[0]
    return None


def intake_dir(brain: Brain) -> Path:
    return brain.cache_path / "intake"


# ----- the hook: enqueue only ------------------------------------------------


def enqueue(payload: dict, brain: Brain | None = None, now: float | None = None) -> dict:
    brain = brain or Brain()
    path = _transcript(payload)
    if path is None:
        return {"queued": False, "reason": "no transcript found"}
    q = intake_dir(brain) / "queue"
    q.mkdir(parents=True, exist_ok=True)
    ticket = {
        "transcript": str(path.resolve()),
        "event": payload.get("hook_event_name", "manual"),
        "session_id": path.stem,
        "queued_at": now if now is not None else time.time(),
    }
    # One ticket per session: a newer one replaces the older (latest transcript wins).
    tmp = q / f".{path.stem}.tmp"
    tmp.write_text(json.dumps(ticket, indent=2))
    tmp.replace(q / f"{path.stem}.json")
    return {"queued": True, **ticket}


# ----- the importer: drain through the governed writer -------------------------


def _previous(snap, key: str) -> str | None:
    metas = [snap.read_json(p) for p in snap.glob("sources/", "/source.json")]
    superseded = {m.get("supersedes") for m in metas}
    for meta in metas:
        if meta.get("origin", {}).get("uri") == key and meta["id"] not in superseded:
            return meta["id"]
    return None


def _released_terms(brain: Brain, session_id: str) -> set[str]:
    f = intake_dir(brain) / "released.json"
    data = json.loads(f.read_text()) if f.exists() else {}
    return set(data.get(session_id, []))


def _remember_release(brain: Brain, session_id: str, terms: list[str]) -> None:
    f = intake_dir(brain) / "released.json"
    data = json.loads(f.read_text()) if f.exists() else {}
    data[session_id] = sorted(set(data.get(session_id, [])) | set(terms))
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, indent=2))


def import_transcript(brain: Brain, path: Path, event: str = "manual", config: dict | None = None, keys=None, release: bool = False) -> dict:
    sid = path.stem
    md, turns = conversation.to_markdown(path, f"Claude Code session {sid[:8]}")
    if turns == 0:
        return {"imported": False, "reason": "empty transcript"}
    if not any(who in (conversation.USER, conversation.AGENT) for who, _, _ in conversation.turns(path)):
        # A headless one-shot run (a judge or builder call) has no person or agent speaking: nothing to curate.
        return {"imported": False, "reason": "no user or agent turn"}
    checked = guard.check(md, config)
    # A user's release covers the terms they saw for this session; a new term holds it again.
    if checked["verdict"] == "hold" and {h["term"] for h in checked["work_hits"]} <= _released_terms(brain, sid):
        release = True
    if checked["verdict"] == "hold" and not release:
        return {"imported": False, "held": True, "work_hits": checked["work_hits"], "secrets_redacted": len(checked["secrets"])}
    key = str(path.resolve())
    previous = _previous(brain.snapshot(), key)
    note = f"Captured by the {event} hook through the intake queue"
    if checked["secrets"]:
        note += f"; {len(checked['secrets'])} secret(s) redacted by the intake guard"
    if release and checked["work_hits"]:
        note += "; released by the user despite work-material hits"
    res = brain.add_source(
        data=checked["text"].encode(), filename=f"{sid}.md", title=f"Claude Code session {sid[:8]} ({turns} turns)",
        origin_kind="conversation", origin_uri=key, note=note, actor={"kind": "agent", "name": "intake"},
        supersedes=previous, sealed=True, keys=keys,
        capture={"speaker_labels": conversation.SPEAKER_LABELS_VERSION, "session_id": sid, "turns": turns,
                 "secrets_redacted": len(checked["secrets"])},
    )
    return {"imported": not res.get("duplicate", False), "source_id": res["source_id"], "turns": turns, "supersedes": previous,
            "secrets_redacted": len(checked["secrets"])}


def drain(brain: Brain | None = None, now: float | None = None, config: dict | None = None, keys=None, force: bool = False) -> dict:
    """Import queued sessions. A ticket younger than the throttle waits unless its
    session ended (SessionEnd) or force is set, so a busy session is captured at most
    every 30 minutes."""
    brain = brain or Brain()
    now = now if now is not None else time.time()
    base = intake_dir(brain)
    q, held_dir = base / "queue", base / "held"
    state_file = base / "state.json"
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    results = []
    for t in sorted(q.glob("*.json")) if q.exists() else []:
        ticket = json.loads(t.read_text())
        last = state.get(ticket["session_id"])
        if not force and ticket["event"] != "SessionEnd" and last and now - last["at"] < THROTTLE_SECONDS:
            results.append({"session": ticket["session_id"][:8], "waiting": "throttled"})
            continue
        path = Path(ticket["transcript"])
        if not path.exists():
            t.unlink()
            results.append({"session": ticket["session_id"][:8], "dropped": "transcript no longer exists"})
            continue
        res = import_transcript(brain, path, ticket["event"], config, keys)
        if res.get("held"):
            held_dir.mkdir(parents=True, exist_ok=True)
            (held_dir / t.name).write_text(json.dumps({**ticket, **res}, indent=2))
        else:
            state[ticket["session_id"]] = {"at": now, "source_id": res.get("source_id")}
        # A ticket replaced during import stays for the next drain.
        if t.exists() and json.loads(t.read_text()).get("queued_at") == ticket["queued_at"]:
            t.unlink()
        results.append({"session": ticket["session_id"][:8], **res})
    base.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(state, indent=2))
    held = sorted(p.stem[:8] for p in held_dir.glob("*.json")) if held_dir.exists() else []
    return {"processed": results, "held_for_user": held}


def release(brain: Brain, session_prefix: str, discard: bool = False, config: dict | None = None, keys=None) -> dict:
    """The user's decision on held material: import it anyway, or discard it."""
    held_dir = intake_dir(brain) / "held"
    matches = list(held_dir.glob(f"{session_prefix}*.json")) if held_dir.exists() else []
    if len(matches) != 1:
        return {"error": f"expected one held session matching {session_prefix!r}, found {len(matches)}"}
    ticket = json.loads(matches[0].read_text())
    if discard:
        matches[0].unlink()
        return {"discarded": ticket["session_id"]}
    res = import_transcript(brain, Path(ticket["transcript"]), ticket["event"], config, keys, release=True)
    _remember_release(brain, ticket["session_id"], [h["term"] for h in ticket.get("work_hits", [])])
    matches[0].unlink()
    return res


def main() -> None:
    """Hook entry point: enqueue and return. Never raises."""
    log = None
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        brain = Brain()
        log = brain.cache_path / "capture.log"
        result = enqueue(payload, brain)
    except Exception as e:  # noqa: BLE001 - capture must never break the session
        result = {"queued": False, "error": f"{type(e).__name__}: {e}"}
    try:
        if log is not None:
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "a") as fh:
                fh.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **result}) + "\n")
    except OSError:
        pass
