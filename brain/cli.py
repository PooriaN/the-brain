"""Command line interface. The user's review actions live here, not in the MCP server."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from pathlib import Path

from . import engine, evaluate
from . import site as site_mod
from .service import PROJECT_ROOT, Brain, StoreError, ValidationFailed


def out(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def _sign_here(args, record: str, status: str, content_hash: str, note: str = "") -> dict:
    """Build a statement and sign it at this terminal. The key's passphrase is typed by
    the person; nothing here can supply it, which is what keeps agents from approving."""
    from . import signing
    from .store import now_iso

    if not sys.stdin.isatty():
        raise ValidationFailed(["signing must happen in a terminal (D-051)"])
    if not args.member:
        raise ValidationFailed(["say who you are with --as mbr-... (or set BRAIN_MEMBER)"])
    if not signing.key_is_protected(args.key):
        raise ValidationFailed([f"{args.key} has no passphrase; approval keys must be passphrase-protected"])
    st = signing.statement(record, status, content_hash, args.member, now_iso(), note)
    return {"statement": st, "signature": signing.sign(args.key, signing.canonical(st))}


def _member(brain: Brain, args) -> dict:
    import copy

    from . import signing
    from .service import payload_hash
    from .store import now_iso

    snap = brain.snapshot()
    current = signing.load(snap)
    if args.action == "list":
        return current or {"members": [], "note": "No members yet: approvals are unsigned until `brain member bootstrap`."}
    if args.action == "bootstrap":
        if current is not None:
            raise ValidationFailed(["members already exist; use add"])
        if not (args.id and args.name):
            raise ValidationFailed(["--id and --name are required"])
        args.member = args.id
        doc = {"members": [{"id": args.id, "name": args.name, "kind": "human", "roles": ["owner"],
                            "keys": [{"pubkey": signing.public_key(args.key), "added": now_iso(), "revoked": None}]}],
               "policy": {"default_min_approvals": 1, "spaces": {}}}
    else:
        if current is None:
            raise ValidationFailed(["no members yet: run `brain member bootstrap` first"])
        doc = copy.deepcopy({k: v for k, v in current.items() if k != "signed_change"})
        if args.action == "add":
            if not (args.id and args.name and args.pubkey_file):
                raise ValidationFailed(["--id, --name and --pubkey-file are required"])
            pub = " ".join(open(os.path.expanduser(args.pubkey_file)).read().split()[:2])
            m = signing.member(doc, args.id)
            key = {"pubkey": pub, "added": now_iso(), "revoked": None}
            if m:
                m["keys"].append(key)
            else:
                doc["members"].append({"id": args.id, "name": args.name, "kind": args.kind, "roles": args.role or (["approver"] if args.kind == "human" else ["contributor"]), "keys": [key]})
        elif args.action == "revoke":
            m = signing.member(doc, args.id or "")
            if not m:
                raise ValidationFailed([f"unknown member {args.id}"])
            for k in m["keys"]:
                k["revoked"] = k.get("revoked") or now_iso()
        elif args.action == "quorum":
            if not args.min or args.min < 1:
                raise ValidationFailed(["--min must be 1 or more"])
            if args.space:
                doc["policy"].setdefault("spaces", {})[args.space] = {"min_approvals": args.min}
            else:
                doc["policy"]["default_min_approvals"] = args.min
    signed = _sign_here(args, signing.MEMBERS, "change", payload_hash(doc))
    return brain.put_members(doc, signed)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="brain", description="The Brain (M1a local store)")
    ap.add_argument("--store", help="canonical store path (default: $BRAIN_STORE or ./store)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init", help="create the canonical store")
    sub.add_parser("status")
    sub.add_parser("migrate", help="one-time upgrade: central policy and approval fingerprints")
    sub.add_parser("verify", help="recover interrupted writes and detect out-of-band edits and commits")
    a = sub.add_parser("quarantine", help="move out-of-band edits and commits aside (kept, not deleted) and restore the trusted revision")
    a.add_argument("--dest", default=os.environ.get("BRAIN_QUARANTINE", str(PROJECT_ROOT / "quarantine")))
    a = sub.add_parser("add-source")
    a.add_argument("path")
    a.add_argument("--title")
    a.add_argument("--origin", default="user_supplied", choices=["user_supplied", "project_document", "assistant_generated", "external"])
    a.add_argument("--note")
    a.add_argument("--supersedes", help="source id this file is a newer version of")
    a = sub.add_parser("submit", help="submit a change JSON file as an agent")
    a.add_argument("file")
    a.add_argument("--actor", default="claude-code")
    a.add_argument("--draft", action="store_true", help="save as an offline draft instead of publishing")
    a.add_argument("--check", action="store_true", help="validate only; publish nothing")
    a.add_argument("--assume-ids", help="file listing record ids that other batches will create (for --check)")
    a = sub.add_parser("review", help="user review: accept or reject a record")
    a.add_argument("id")
    a.add_argument("decision", choices=["accept", "reject"])
    a.add_argument("--note", default="")
    a.add_argument("--reviewer", default=getpass.getuser())
    a.add_argument("--key", default=os.environ.get("BRAIN_SIGNING_KEY", "~/.ssh/brain_signing"), help="your signing key (D-051)")
    a.add_argument("--as", dest="member", default=os.environ.get("BRAIN_MEMBER"), help="your member id, e.g. mbr-yourname")
    a = sub.add_parser("member", help="signed approvals (D-051): list, bootstrap, add, revoke members or set a space's quorum")
    a.add_argument("action", choices=["list", "bootstrap", "add", "revoke", "quorum"])
    a.add_argument("--id", help="member id (mbr-...) to bootstrap, add or revoke")
    a.add_argument("--name")
    a.add_argument("--kind", choices=["human", "agent"], default="human")
    a.add_argument("--role", action="append", default=[])
    a.add_argument("--pubkey-file", help="the new member's public key file (.pub)")
    a.add_argument("--space", help="for quorum: a spc- id, or omit for the default")
    a.add_argument("--min", type=int, help="for quorum: approvals required")
    a.add_argument("--key", default=os.environ.get("BRAIN_SIGNING_KEY", "~/.ssh/brain_signing"), help="your signing key")
    a.add_argument("--as", dest="member", default=os.environ.get("BRAIN_MEMBER"), help="your member id (an owner)")
    a = sub.add_parser("feedback")
    a.add_argument("text")
    a.add_argument("--target", action="append", default=[])
    a = sub.add_parser("search")
    a.add_argument("query")
    a.add_argument("--type", action="append")
    a.add_argument("--source", action="append", help="restrict passage results to these sources")
    a.add_argument("-k", type=int, default=10)
    a = sub.add_parser("get")
    a.add_argument("id")
    a = sub.add_parser("passages")
    a.add_argument("source_id")
    a.add_argument("--start", type=int, default=1)
    a.add_argument("--count", type=int, default=40)
    a = sub.add_parser("context")
    a.add_argument("id")
    a.add_argument("--depth", type=int, default=2)
    a = sub.add_parser("dependents")
    a.add_argument("id")
    a = sub.add_parser("build-site")
    a.add_argument("--out", default=str(PROJECT_ROOT / "site"))
    a = sub.add_parser("render", help="generate a workbook from canonical records and verify it")
    a.add_argument("artefact")
    a.add_argument("--rev")
    a = sub.add_parser("verify-change", help="check a workbook changed exactly as the canonical change requires")
    a.add_argument("artefact")
    a.add_argument("old_rev")
    a.add_argument("new_rev", nargs="?")
    a = sub.add_parser("reconcile", help="turn edits in an exported workbook into review proposals")
    a.add_argument("artefact")
    a.add_argument("file")
    a.add_argument("--dry-run", action="store_true")
    a = sub.add_parser("project", help="Project working sets: create, status, refresh, import-notes")
    a.add_argument("action", choices=["create", "status", "refresh", "import-notes"])
    a.add_argument("folder")
    a.add_argument("--title")
    a.add_argument("--purpose", default="")
    a.add_argument("--include", action="append", default=[], help="record id to include (repeatable)")
    a.add_argument("--query", help="also include records matching this search")
    a.add_argument("--source-restricted", action="store_true")
    a = sub.add_parser("handoff", help="user: hand write authority to another writer (bumps generation)")
    a.add_argument("to_writer")
    a.add_argument("--note", default="")
    a.add_argument("--reviewer", default=getpass.getuser())
    a = sub.add_parser("drafts", help="list or replay offline drafts")
    a.add_argument("action", choices=["list", "replay"])
    a = sub.add_parser("import-conversation", help="turn a Claude Code session transcript (.jsonl) into a citable source")
    a.add_argument("jsonl")
    a.add_argument("--title", required=True)
    a = sub.add_parser("export-vault", help="generate an Obsidian vault as a graph view of the store")
    a.add_argument("--out", default=str(PROJECT_ROOT / "vault"))
    sub.add_parser("capture-session", help="hook entry point: queue the current session transcript (reads hook JSON on stdin)")
    a = sub.add_parser("intake", help="import queued session transcripts through the governed writer (guarded, sealed)")
    a.add_argument("--force", action="store_true", help="ignore the 30-minute throttle")
    a = sub.add_parser("intake-release", help="user: import (or --discard) a session the intake guard held")
    a.add_argument("session")
    a.add_argument("--discard", action="store_true")
    a = sub.add_parser("shred", help="user: erase a sealed source for good by destroying its key")
    a.add_argument("source_id")
    a.add_argument("--reason", required=True)
    a.add_argument("--yes", action="store_true", help="confirm: this cannot be undone")
    sub.add_parser("authority-audit", help="list user_stated decisions whose evidence is not the user's own words")
    a = sub.add_parser("eval")
    a.add_argument("--file", default=str(PROJECT_ROOT / "evals" / "m1a-questions.json"))
    from . import cli_m3  # M3 subcommands (ingest, reextract, semantic-*, support-check)

    cli_m3.register(sub)
    from . import cli_pg  # brain pg status|start|stop|rebuild (D-053)

    cli_pg.register(sub)
    from .statements import cli as cli_statements  # the statement layer (D-053)

    cli_statements.register(sub)
    args = ap.parse_args(argv)

    if args.cmd == "capture-session":
        from . import capture

        capture.main()
        return
    brain = Brain(args.store)
    try:
        if cli_pg.handles(args.cmd):
            cli_pg.dispatch(args, brain, out)
        elif cli_m3.handles(args.cmd):
            cli_m3.dispatch(args, brain, out)
        elif cli_statements.handles(args.cmd):
            cli_statements.dispatch(args, brain, out)
        elif args.cmd == "init":
            out(brain.init())
        elif args.cmd == "status":
            out(brain.status())
        elif args.cmd == "verify":
            res = brain.store.verify()
            out(res)
            if not res["clean"]:
                sys.exit(1)
        elif args.cmd == "migrate":
            out(brain.migrate())
        elif args.cmd == "quarantine":
            out(brain.store.quarantine(Path(args.dest)))
        elif args.cmd == "add-source":
            out(brain.add_source(path=args.path, title=args.title, origin_kind=args.origin, note=args.note, actor={"kind": "agent", "name": "cli"}, supersedes=args.supersedes))
        elif args.cmd == "submit":
            change = json.loads(Path(args.file).read_text())
            actor = {"kind": "agent", "name": args.actor}
            if args.check:
                ids = set(Path(args.assume_ids).read_text().split()) if args.assume_ids else None
                out(brain.submit_change(change, actor, dry_run=True, assume_ids=ids))
            else:
                out(brain.save_draft(change, actor) if args.draft else brain.submit_change(change, actor))
        elif args.cmd == "handoff":
            out(brain.handoff(args.to_writer, args.reviewer, args.note))
        elif args.cmd == "drafts":
            out(brain.list_drafts() if args.action == "list" else brain.replay_drafts())
        elif args.cmd == "review":
            t = brain.review_target(args.id)
            signed = None
            if t["members"] is not None:
                signed = _sign_here(args, t["record"]["id"], {"accept": "accepted", "reject": "rejected"}[args.decision], t["content_hash"], args.note)
            out(brain.review(args.id, args.decision, args.note, args.member or args.reviewer, signed))
        elif args.cmd == "member":
            out(_member(brain, args))
        elif args.cmd == "feedback":
            out(brain.add_feedback(args.text, args.target, {"kind": "user", "name": getpass.getuser()}))
        elif args.cmd == "search":
            out(engine.select(brain).search(args.query, args.type, args.source, args.k))
        elif args.cmd == "get":
            out(brain.get(args.id))
        elif args.cmd == "passages":
            out(brain.read_passages(args.source_id, args.start, args.count))
        elif args.cmd == "context":
            out(engine.select(brain).context(args.id, args.depth))
        elif args.cmd == "dependents":
            out(engine.select(brain).dependents(args.id))
        elif args.cmd == "build-site":
            res = site_mod.build(brain, Path(args.out))
            out(res)
            if res["link_problems"]:
                sys.exit(1)
        elif args.cmd == "render":
            from . import artefacts

            res = artefacts.render(brain, args.artefact, rev=args.rev)
            out(res)
            if not res["ok"]:
                sys.exit(1)
        elif args.cmd == "verify-change":
            from . import artefacts

            res = artefacts.verify_change(brain, args.artefact, args.old_rev, args.new_rev or brain.store.head())
            out(res)
            if not res["ok"]:
                sys.exit(1)
        elif args.cmd == "reconcile":
            from . import artefacts

            out(artefacts.reconcile(brain, args.artefact, Path(args.file), args.dry_run))
        elif args.cmd == "project":
            from . import project

            folder = Path(args.folder).expanduser()
            if args.action == "create":
                if not args.title:
                    raise ValidationFailed(["--title is required"])
                out(project.create(brain, folder, args.title, args.purpose, args.include, args.query, args.source_restricted))
            elif args.action == "status":
                out(project.status(brain, folder))
            elif args.action == "refresh":
                out(project.refresh(brain, folder))
            else:
                out(project.import_notes(brain, folder))
        elif args.cmd == "import-conversation":
            from . import conversation

            from . import guard

            md, n = conversation.to_markdown(Path(args.jsonl), args.title)
            checked = guard.check(md)
            if checked["verdict"] == "hold":
                out({"error": "held_by_intake_guard", "work_hits": checked["work_hits"]})
                sys.exit(2)
            res = brain.add_source(data=checked["text"].encode(), filename=Path(args.jsonl).stem + ".md", title=args.title, origin_kind="conversation",
                                   origin_uri=str(Path(args.jsonl).resolve()), note=f"Claude Code session transcript, {n} turns", actor={"kind": "agent", "name": "cli"},
                                   sealed=True, capture={"speaker_labels": conversation.SPEAKER_LABELS_VERSION, "session_id": Path(args.jsonl).stem, "turns": n,
                                                         "secrets_redacted": len(checked["secrets"])})
            out({**res, "turns": n})
        elif args.cmd == "intake":
            from . import capture

            out(capture.drain(brain, force=args.force))
        elif args.cmd == "intake-release":
            from . import capture

            out(capture.release(brain, args.session, discard=args.discard))
        elif args.cmd == "shred":
            if not args.yes:
                out({"error": "confirmation_required", "message": f"Erasing {args.source_id} destroys its key and cannot be undone. Re-run with --yes."})
                sys.exit(2)
            if not sys.stdin.isatty():
                out({"error": "interactive_only", "message": "Erasing evidence must be run by the user in a terminal."})
                sys.exit(2)
            out(brain.shred_source(args.source_id, {"kind": "user", "name": getpass.getuser()}, args.reason))
        elif args.cmd == "authority-audit":
            out(brain.authority_audit())
        elif args.cmd == "export-vault":
            from . import vault

            out(vault.export(brain, Path(args.out)))
        elif args.cmd == "eval":
            res = evaluate.run(brain, Path(args.file))
            out(res)
            if res["passed"] != res["total"]:
                sys.exit(1)
    except ValidationFailed as e:
        out({"error": e.code, "errors": e.errors})
        sys.exit(2)
    except (StoreError, KeyError, FileNotFoundError) as e:
        out({"error": getattr(e, "code", type(e).__name__), "message": str(e)})
        sys.exit(2)
