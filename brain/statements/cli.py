"""`brain statements extract|derive|audit|show`, kept apart from cli.py to keep its merge surface small."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import digest, pipeline, retrieve, storage
from .backend import BackendError, get_backend

ACTOR = {"kind": "agent", "name": "statements-cli"}


def handles(cmd: str) -> bool:
    return cmd == "statements"


def register(sub: argparse._SubParsersAction) -> None:
    a = sub.add_parser("statements", help="the statement layer: extract, derive, audit or show attributed statements (draft, derived)")
    s = a.add_subparsers(dest="action", required=True)
    for name, help_ in (("extract", "extract draft statements from one source through a model CLI"),
                        ("derive", "compute, adjudicate and audit relations for a source's current statements")):
        p = s.add_parser(name, help=help_)
        p.add_argument("source_id")
        p.add_argument("--backend", choices=["claude-cli", "codex-cli"], help="default $BRAIN_STATEMENTS_BACKEND or claude-cli")
        p.add_argument("--model")
        p.add_argument("--dry-run", action="store_true", help="build the set but publish nothing")
        p.add_argument("--out", help="also write the full set as JSON to this file (decrypted text: keep it out of the store)")
        if name == "extract":
            p.add_argument("--derive", action="store_true", help="derive and audit relations straight after extracting")
        else:
            p.add_argument("--no-adjudicate", action="store_true", help="only relations computed in code; no model verdicts")
    p = s.add_parser("audit", help="re-audit a source's current set (structure, quotes and, with a backend, revisions); writes nothing")
    p.add_argument("source_id")
    p.add_argument("--backend", choices=["none", "claude-cli", "codex-cli"], default="none")
    p.add_argument("--model")
    p = s.add_parser("show", help="show a source's set, its digest, or answer current/replaced/contradicts")
    p.add_argument("source_id", nargs="?")
    p.add_argument("--digest", action="store_true", help="print the Markdown review digest")
    p.add_argument("--current", metavar="X", help="what is current about X")
    p.add_argument("--replaced", metavar="Y", help="what replaced Y")
    p.add_argument("--contradicts", metavar="Z", help="what contradicts Z")


def _summary(stset: dict) -> dict:
    return {"source_id": stset["source_id"], "run": stset["run"], "statements": len(stset["statements"]),
            "relations": len(stset["relations"]), "report": stset.get("report"), "audit_dropped": len((stset.get("audit") or {}).get("dropped") or [])}


def _finish(brain, stset: dict, args, out) -> None:
    if args.out:
        Path(args.out).write_text(json.dumps(stset, indent=2, ensure_ascii=False) + "\n")
    if args.dry_run:
        out({"dry_run": True, **_summary(stset)})
        return
    out({**_summary(stset), "receipt": storage.submit(brain, stset, ACTOR)})


def dispatch(args, brain, out) -> None:
    try:
        _dispatch(args, brain, out)
    except (BackendError, ValueError) as e:
        out({"error": type(e).__name__, "message": str(e)})
        sys.exit(2)


def _dispatch(args, brain, out) -> None:
    snap = brain.snapshot()
    log = lambda m: print(m, file=sys.stderr)  # noqa: E731
    if args.action == "extract":
        backend = get_backend(args.backend, args.model)
        stset = pipeline.extract(snap, args.source_id, backend, log=log)
        if args.derive:
            if not args.dry_run:
                storage.submit(brain, stset, ACTOR)
                snap = brain.snapshot()
                stset = pipeline.derive(snap, args.source_id, backend)
            else:
                stset = pipeline.derive_set(snap, stset, backend)
        _finish(brain, stset, args, out)
    elif args.action == "derive":
        backend = get_backend(args.backend, args.model)
        _finish(brain, pipeline.derive(snap, args.source_id, backend, adjudicate=not args.no_adjudicate), args, out)
    elif args.action == "audit":
        backend = None if args.backend == "none" else get_backend(args.backend, args.model)
        out(pipeline.audit_report(snap, args.source_id, backend))
    elif args.action == "show":
        if args.current or args.replaced or args.contradicts:
            kind, q = ("current", args.current) if args.current else ("replaced", args.replaced) if args.replaced else ("contradicts", args.contradicts)
            out(retrieve.ask(snap, kind, q))
            return
        if not args.source_id:
            out({"sources_with_statements": storage.source_ids(snap)})
            return
        s = storage.load_set(snap, args.source_id)
        if s is None:
            out({"error": "no readable statement set", "source_id": args.source_id})
            sys.exit(1)
        if args.digest:
            print(digest.render(s), end="")
        else:
            out(s)

