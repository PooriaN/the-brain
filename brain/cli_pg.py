"""`brain pg status|start|stop|rebuild`: the Brain's own Postgres engine (D-053)."""

from __future__ import annotations

import argparse
import sys

from .service import Brain


def handles(cmd: str) -> bool:
    return cmd == "pg"


def register(sub: argparse._SubParsersAction) -> None:
    a = sub.add_parser("pg", help="the Postgres search engine: status, start, stop or rebuild this store's index")
    a.add_argument("action", choices=["status", "start", "stop", "rebuild"])
    a.add_argument("--embeddings", action="store_true", help="rebuild: also embed everything with the semantic backend")
    a.add_argument("--backend", help="rebuild --embeddings: none, fastembed, sentence-transformers or ollama (default $BRAIN_EMBEDDINGS)")
    a.add_argument("--model")


def dispatch(args, brain: Brain, out) -> None:
    from . import engine, pg

    if args.action == "start":
        out(pg.start())
        return
    if args.action == "stop":
        out(pg.stop())
        return
    if args.action == "status":
        res = {"mode": engine.mode(), "data_dir": str(pg.data_dir())}
        try:
            pn = pg.driver()
            res["driver"] = {"name": "pg8000", "path": pn.__file__.rsplit("/", 2)[0]}
        except pg.Unavailable as e:
            res["driver"] = {"error": str(e)}
        res["server"] = pg.ping()
        sel = engine.select(brain)
        res["engine"] = sel.name
        if sel.notes:
            res["engine_notes"] = sel.notes
        if sel.name == "postgres":
            res["store"] = sel.status()
        out(res)
        return
    eng = engine.PgEngine(brain)  # rebuild needs Postgres; raises if unreachable
    res = {"index": eng.rebuild()}
    if args.embeddings:
        from . import extras, semantic

        try:
            res["vectors"] = eng.semantic_index(semantic.get_backend(args.backend, args.model), rebuild=True)
        except extras.NotInstalled as e:
            out({**res, "error": e.code, "message": str(e)})
            sys.exit(2)
    out(res)
