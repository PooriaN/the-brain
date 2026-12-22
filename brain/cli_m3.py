"""M3 command line subcommands, kept apart from cli.py to keep its merge surface small.

ingest, reextract, semantic-index, semantic-search and support-check.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .service import Brain, ValidationFailed

COMMANDS = {"ingest", "reextract", "semantic-index", "semantic-search", "support-check"}
ACTOR = {"kind": "agent", "name": "cli"}


def handles(cmd: str) -> bool:
    return cmd in COMMANDS


def _params(pairs: list[str]) -> dict:
    out = {}
    for kv in pairs or []:
        k, sep, v = kv.partition("=")
        if not sep:
            raise ValidationFailed([f"--param expects key=value, got {kv!r}"])
        out[k] = int(v) if v.lstrip("-").isdigit() else v
    return out


def register(sub: argparse._SubParsersAction) -> None:
    a = sub.add_parser("ingest", help="detect a file's type, store it and extract citable passages through the adapter registry")
    a.add_argument("path", nargs="?")
    a.add_argument("--title")
    a.add_argument("--origin", default="user_supplied", choices=["user_supplied", "project_document", "assistant_generated", "external"])
    a.add_argument("--note")
    a.add_argument("--supersedes", help="source id this file is a newer version of")
    a.add_argument("--adapter", help="use this adapter instead of the default (adds an extraction version)")
    a.add_argument("--param", action="append", default=[], help="adapter parameter key=value (repeatable)")
    a.add_argument("--detect-only", action="store_true", help="report type and adapters; store nothing")
    a.add_argument("--list-adapters", action="store_true")
    a = sub.add_parser("reextract", help="extract a stored source again as a new extraction version (old passage ids keep resolving)")
    a.add_argument("source_id")
    a.add_argument("--adapter")
    a.add_argument("--param", action="append", default=[])
    a.add_argument("--keep-current", action="store_true", help="record the extraction without making it current")
    a.add_argument("--list", action="store_true", help="list this source's extractions")
    a.add_argument("--set-current", metavar="KEY", help="make an existing extraction current")
    a = sub.add_parser("semantic-index", help="build or update the vector cache for semantic search")
    a.add_argument("--backend", help="none, fastembed, sentence-transformers or ollama (default $BRAIN_EMBEDDINGS or none)")
    a.add_argument("--model")
    a.add_argument("--rebuild", action="store_true")
    a.add_argument("--status", action="store_true", help="report which backends are available")
    a = sub.add_parser("semantic-search", help="hybrid search: full text fused with vector similarity")
    a.add_argument("query")
    a.add_argument("--backend")
    a.add_argument("--model")
    a.add_argument("--type", action="append")
    a.add_argument("-k", type=int, default=10)
    a = sub.add_parser("support-check", help="ask a judge whether cited passages support a claim (judge off by default)")
    a.add_argument("record_id", nargs="?")
    a.add_argument("--claim")
    a.add_argument("--passage", action="append", default=[])
    a.add_argument("--judge", help="none or claude-cli (default $BRAIN_SUPPORT_JUDGE or none)")


def dispatch(args, brain: Brain, out) -> None:
    from .extras import NotInstalled

    try:
        _dispatch(args, brain, out)
    except NotInstalled as e:
        out({"error": e.code, "message": str(e)})
        sys.exit(2)


def _dispatch(args, brain: Brain, out) -> None:
    if args.cmd == "ingest":
        _ingest(args, brain, out)
    elif args.cmd == "reextract":
        from .ingest import versions

        if args.list:
            out(versions.list_extractions(brain.snapshot(), args.source_id))
        elif args.set_current:
            out(versions.set_current(brain, args.source_id, args.set_current, ACTOR))
        else:
            out(versions.reextract(brain, args.source_id, args.adapter, _params(args.param), ACTOR, make_current=not args.keep_current))
    elif args.cmd == "semantic-index":
        from . import semantic

        if args.status:
            out(semantic.backends_status())
        else:
            from . import engine

            out(engine.select(brain).semantic_index(semantic.get_backend(args.backend, args.model), rebuild=args.rebuild))
    elif args.cmd == "semantic-search":
        from . import semantic

        from . import engine

        out(engine.select(brain).semantic_search(args.query, semantic.get_backend(args.backend, args.model), args.k, types=args.type))
    elif args.cmd == "support-check":
        from . import support
        from .ingest import versions

        judge = support.get_judge(args.judge)
        if args.record_id:
            out(support.check_record(brain, args.record_id, judge))
        else:
            if not args.claim:
                raise ValidationFailed(["give a record id, or --claim with one or more --passage ids"])
            res = versions.PassageResolver(brain.snapshot())
            ps = []
            for pid in args.passage:
                p = res.get(pid)
                if not p:
                    raise ValidationFailed([f"unknown passage {pid}"])
                ps.append({"id": pid, "text": p["text"]})
            out(support.check(args.claim, ps, judge))


def _ingest(args, brain: Brain, out) -> None:
    from .ingest import registry, versions

    if args.list_adapters:
        out(registry.adapters())
        return
    if not args.path:
        raise ValidationFailed(["a file path is required"])
    p = Path(args.path).expanduser()
    data = p.read_bytes()
    det = registry.detect(data, p.name)
    cands = [a.describe() for a in registry.candidates(det["media_type"])]
    if args.detect_only:
        out({"detection": det, "adapters": cands})
        return
    res = brain.add_source(path=str(p), title=args.title, origin_kind=args.origin, note=args.note, actor=ACTOR, supersedes=args.supersedes)
    report = {**res, "detection": det}
    if args.adapter or args.param:
        report["reextraction"] = versions.reextract(brain, res["source_id"], args.adapter, _params(args.param), ACTOR)
    out(report)
