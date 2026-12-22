"""Derived retrieval: a rebuildable SQLite FTS5 index plus task-directed context expansion.

The index is a cache built from one identified revision and is rebuilt whenever the
canonical revision moves. Losing it loses nothing.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from pathlib import Path

from .sealed import SealError, read_passages as _read_passages
from . import schema
from .service import Brain, parse_article

STOP = {"the", "a", "an", "of", "and", "or", "to", "in", "is", "for", "on", "with", "what", "how", "why", "does", "do", "be", "it", "that", "this", "as", "by", "are"}


class Index:
    def __init__(self, brain: Brain):
        self.brain = brain
        key = hashlib.sha256(str(brain.store.root).encode()).hexdigest()[:10]
        brain.cache_path.mkdir(parents=True, exist_ok=True)
        self.db_path = Path(brain.cache_path) / f"index-{key}.sqlite"

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.db_path)
        con.row_factory = sqlite3.Row
        return con

    def ensure(self, snap=None) -> tuple[sqlite3.Connection, str]:
        snap = snap or self.brain.snapshot()
        con = self._connect()
        con.execute("create table if not exists meta(k text primary key, v text)")
        row = con.execute("select v from meta where k='revision'").fetchone()
        cols = [c[1] for c in con.execute("pragma table_info(items)").fetchall()]
        if row and row[0] == snap.rev and "origin" in cols:
            return con, snap.rev
        con.executescript(
            """
            drop table if exists items;
            create virtual table items using fts5(id unindexed, type unindexed, source_id unindexed, kind unindexed, status unindexed, origin unindexed, title, body, tokenize='porter unicode61');
            """
        )
        sources = {}
        for path in snap.glob("sources/", "/source.json"):
            src = snap.read_json(path)
            sources[src["id"]] = src
            for p in _passages(snap, src["id"]):
                con.execute(
                    "insert into items values (?,?,?,?,?,?,?,?)",
                    (p["id"], "passage", src["id"], p["kind"], "", src["origin"]["kind"], " > ".join(p["heading_path"]) + " | " + src["title"], p["text"]),
                )
        for rec in self.brain.records(snap).values():
            origins = sorted({sources[e["passage"].split(":")[0]]["origin"]["kind"] for e in rec.get("evidence", []) if e["passage"].split(":")[0] in sources})
            con.execute(
                "insert into items values (?,?,?,?,?,?,?,?)",
                (rec["id"], "record", "", rec["kind"], rec["status"], ",".join(origins), schema.record_label(rec), schema.record_text(rec)),
            )
        for path in snap.glob("articles/", ".md"):
            art = parse_article(snap.read(path).decode())
            con.execute("insert into items values (?,?,?,?,?,?,?,?)", (art["id"], "article", "", "article", art["status"], "", art["title"], art["body"]))
        con.execute("insert or replace into meta values ('revision', ?)", (snap.rev,))
        con.commit()
        return con, snap.rev

    def search(self, query: str, types: list[str] | None = None, source_ids: list[str] | None = None, limit: int = 10) -> dict:
        """Search passages, records and articles.

        source_ids restricts passage results to those sources (an explicitly
        source-restricted task, D-021). Without it, search covers the whole store.
        """
        con, rev = self.ensure()
        terms = [t for t in re.findall(r"[A-Za-z0-9]+", query.lower()) if t not in STOP]
        if not terms:
            return {"revision": rev, "results": []}
        match = " OR ".join(f'"{t}"' for t in terms)
        sql = "select id, type, source_id, kind, status, origin, title, snippet(items, 7, '[', ']', ' ... ', 24) as snip, bm25(items, 0,0,0,0,0,0, 2.0, 1.0) as score from items where items match ?"
        args: list = [match]
        if types:
            sql += f" and type in ({','.join('?' * len(types))})"
            args += types
        if source_ids:
            sql += f" and (type != 'passage' or source_id in ({','.join('?' * len(source_ids))}))"
            args += source_ids
            if not types:
                sql += " and type = 'passage'"
        sql += " order by score limit ?"
        args.append(limit)
        rows = con.execute(sql, args).fetchall()
        return {
            "revision": rev,
            "restricted_to_sources": source_ids or None,
            "results": [
                {"id": r["id"], "type": r["type"], "kind": r["kind"], "status": r["status"] or None, "origin": r["origin"] or None,
                 **({"warning": "synthetic test material, not real knowledge"} if r["origin"] and set(r["origin"].split(",")) == {"synthetic_fixture"} else {}),
                 "title": r["title"], "snippet": r["snip"]}
                for r in rows
            ],
        }


class StoreGraph:
    """Records, reverse links and passages read straight from one store snapshot.

    context() asks a graph for what it needs; the Postgres engine supplies the same
    answers from its tables (engine.PgGraph), so both paths share one algorithm.
    """

    def __init__(self, brain: Brain, snap=None):
        self.snap = snap or brain.snapshot()
        self.recs = brain.records(self.snap)
        self._reverse: dict[str, list[tuple[str, str]]] | None = None
        self._sources: dict[str, dict] = {}

    def record(self, rid: str) -> dict | None:
        return self.recs.get(rid)

    def incoming(self, rid: str) -> list[tuple[str, str]]:
        if self._reverse is None:
            self._reverse = {}
            for r in self.recs.values():
                for rel in r.get("relations", []):
                    self._reverse.setdefault(rel["target"], []).append((rel["type"], r["id"]))
                if r["kind"] == "argument":
                    self._reverse.setdefault(r["conclusion"], []).append(("argued_by", r["id"]))
        return self._reverse.get(rid, [])

    def passage(self, pid: str) -> dict:
        sid = pid.split(":")[0]
        if sid not in self._sources:
            meta = self.snap.read_json(f"sources/{sid}/source.json")
            self._sources[sid] = {"meta": meta, "passages": {p["id"]: p for p in _passages(self.snap, sid)}}
        p = self._sources[sid]["passages"][pid]
        meta = self._sources[sid]["meta"]
        return {"id": pid, "text": p["text"], "heading_path": p["heading_path"], "source": meta["title"], "origin_kind": meta["origin"]["kind"]}


def context(brain: Brain, item_id: str, depth: int = 2, status_overrides: dict[str, str] | None = None, graph=None) -> dict:
    """Assemble what must be understood to use a record correctly.

    Follows basis relations (assumptions, dependencies, definitions), argument premises,
    and reverse qualifying/contradicting links, resolving cited passages. Reports gaps:
    missing rationale, missing evidence, a basis that is rejected/superseded/under review,
    and evidence that comes only from assistant-generated sources.
    status_overrides lets an evaluation ask "what if this assumption were rejected?"
    without changing canonical state. graph defaults to reading the store snapshot.
    """
    graph = graph or StoreGraph(brain)
    snap = graph.snap

    def record(rid: str) -> dict | None:
        r = graph.record(rid)
        if r is not None and status_overrides and rid in status_overrides:
            r = {**r, "status": status_overrides[rid]}
        return r

    if record(item_id) is None:
        raise KeyError(f"{item_id} is not a record")
    passage = graph.passage

    included: dict[str, dict] = {}
    edges: list[dict] = []
    gaps: list[str] = []
    frontier = [(item_id, 0, "root")]
    while frontier:
        rid, d, via = frontier.pop(0)
        if rid in included:
            continue
        r = record(rid)
        if r is None:
            continue
        ev = [{**passage(e["passage"]), "quote": e.get("quote")} for e in r.get("evidence", [])]
        included[rid] = {"record": r, "evidence": ev, "reached_via": via, "depth": d}
        if r["rationale"]["status"] == "missing":
            gaps.append(f"{rid}: rationale not recorded")
        elif r["rationale"]["status"] == "reconstructed":
            gaps.append(f"{rid}: rationale is a labelled reconstruction, not documented reasoning")
        if not ev and r["attribution"] != "proposed":
            gaps.append(f"{rid}: no source evidence")
        if ev and all(e["origin_kind"] == "synthetic_fixture" for e in ev):
            gaps.append(f"{rid}: evidence is synthetic test material, not real knowledge; do not use it as a fact about real work")
        if ev and all(e["origin_kind"] == "assistant_generated" for e in ev):
            gaps.append(f"{rid}: evidence comes only from assistant-generated sources; it cannot corroborate itself")
        if d >= depth:
            continue
        nxt = [(rel["type"], rel["target"]) for rel in r.get("relations", [])]
        if r["kind"] == "argument":
            nxt += [("premise", p) for p in r["premises"]] + [("conclusion", r["conclusion"])]
        nxt += [(f"{t} (incoming)", src) for t, src in graph.incoming(rid) if t in ("qualifies", "contradicts", "argued_by", "supersedes", "refines")]
        for t, target in nxt:
            edges.append({"from": rid, "type": t, "to": target})
            frontier.append((target, d + 1, f"{t} from {rid}"))

    warnings = []
    for rid, item in included.items():
        st = item["record"]["status"]
        if rid != item_id and st in ("rejected", "superseded", "needs_review"):
            basis = any(e["to"] == rid and e["type"] in schema.BASIS_RELATIONS | {"premise"} for e in edges)
            if basis:
                warnings.append(f"BASIS CHANGED: {rid} is {st}; conclusions that depend on it may no longer hold.")
            else:
                warnings.append(f"{rid} is {st}.")
        elif st == "needs_review":
            warnings.append(f"{rid} is awaiting review: {item['record'].get('review_question', '')}")
    cache: dict = {}
    for rid, item in included.items():
        chk = brain.approval_check(item["record"], snap, cache)
        if chk["state"] == "stale":
            warnings.append(f"APPROVAL STALE: {rid} was reviewed, but " + "; ".join(chk["reasons"]) + ". Treat as unreviewed until the user reviews it again.")
    root = record(item_id)
    return {
        "revision": snap.rev,
        "root": item_id,
        "root_status": root["status"],
        "basis_ok": not any(w.startswith("BASIS CHANGED") for w in warnings),
        "warnings": warnings,
        "gaps": gaps,
        "records": [
            {
                "id": rid,
                "kind": it["record"]["kind"],
                "status": it["record"]["status"],
                "label": schema.record_label(it["record"]),
                "scope": it["record"]["scope"],
                "qualifications": it["record"].get("qualifications", []),
                "attribution": it["record"]["attribution"],
                "rationale": it["record"]["rationale"],
                "evidence": it["evidence"],
                "reached_via": it["reached_via"],
            }
            for rid, it in included.items()
        ],
        "edges": edges,
        "limits": f"Expanded to depth {depth}. Records beyond that are not included; ask for a deeper context if needed.",
    }


def dependents(brain: Brain, record_id: str) -> list[str]:
    """Records that directly rely on record_id as basis or premise."""
    out = []
    for r in brain.records(brain.snapshot()).values():
        if any(rel["target"] == record_id and rel["type"] in schema.BASIS_RELATIONS for rel in r.get("relations", [])):
            out.append(r["id"])
        if r["kind"] == "argument" and record_id in r["premises"]:
            out.append(r["id"])
    return sorted(set(out))


def dump(obj) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False)


def _passages(snap, sid: str) -> list[dict]:
    """Passages for indexing; a sealed source whose key is unavailable is skipped, not fatal."""
    try:
        return _read_passages(snap, sid)
    except SealError:
        return []
