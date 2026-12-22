"""The search and query engine: Postgres with pgvector when reachable, else SQLite (D-053).

Git stays canonical. The Postgres engine is a derived cache, one schema per store,
synced to the store's current revision before every query and rebuildable with
`brain pg rebuild`. Losing it loses nothing.

What lives in a store's schema (brain_<key>, key = hash of the store path):

- items: every passage of every extraction of every source (so any passage ID ever
  issued resolves), every record and article. Flags say which passages are searchable:
  only the current extraction of a source that no newer version supersedes. A
  generated tsvector (title weight A, body weight B, text search config brain_en:
  English stemming with accents folded) carries a GIN index.
- edges: reverse links between records, for context() and dependents().
- vec_<hash>: one vector table per embedding backend and model, keyed by item and a
  hash of the embedded text, with an HNSW cosine index. Removing an item removes its
  vectors.
- meta: revision, schema version, sealed sources skipped because their key was
  unavailable (rechecked later; D-048 says skip, not fail).

Sealed evidence (D-048): decrypted passages of a sealed source live here only as a
disposable cache. Erasing the source deletes its rows from every store schema and
rewrites the tables (VACUUM FULL) so the plaintext leaves the data files. If Postgres
is down at that moment, the purge is queued in the cache folder and applied on the
next connection.

Differences from the SQLite index (brain/index.py), on purpose: search covers each
source's current extraction rather than its first one, and leaves out superseded
sources. An explicit source restriction (--source) still searches a superseded source.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path

from . import pg, schema, sealed
from .index import STOP, Index, StoreGraph, context as _context, dependents as _dependents
from .service import Brain, parse_article

SCHEMA_VERSION = "1"
TS_CONFIG = "public.brain_en"
PENDING = "pg-pending-purge.json"
SEALED_RECHECK_SECONDS = 60
BATCH = 2000


def mode() -> str:
    m = os.environ.get("BRAIN_ENGINE", "auto").strip().lower() or "auto"
    if m not in ("auto", "postgres", "sqlite"):
        raise ValueError(f"BRAIN_ENGINE must be auto, postgres or sqlite, not {m!r}")
    return m


def store_key(brain: Brain) -> str:
    return hashlib.sha256(str(brain.store.root).encode()).hexdigest()[:10]


def select(brain: Brain):
    """The engine to use: Postgres when reachable (or required), else SQLite with a note."""
    m = mode()
    if m == "sqlite":
        return SqliteEngine(brain)
    try:
        return PgEngine(brain)
    except pg.Unavailable as e:
        if m == "postgres":
            raise
        return SqliteEngine(brain, [f"Postgres engine not used: {e}. Results come from the SQLite index; start the server with `brain pg start`."])


# ----- SQLite (fallback) ------------------------------------------------------------------
class SqliteEngine:
    name = "sqlite"

    def __init__(self, brain: Brain, notes: list[str] | None = None):
        self.brain = brain
        self.notes = notes or []

    def _tag(self, res: dict) -> dict:
        return {**res, "engine": self.name, **({"engine_notes": self.notes} if self.notes else {})}

    def search(self, query: str, types=None, source_ids=None, limit: int = 10) -> dict:
        return self._tag(Index(self.brain).search(query, types, source_ids, limit))

    def context(self, item_id: str, depth: int = 2, status_overrides=None) -> dict:
        return _context(self.brain, item_id, depth, status_overrides)

    def dependents(self, record_id: str) -> list[str]:
        return _dependents(self.brain, record_id)

    def semantic_index(self, backend, rebuild: bool = False) -> dict:
        from . import semantic

        return self._tag(semantic.VectorIndex(self.brain, backend).update(rebuild=rebuild))

    def semantic_search(self, query: str, backend=None, limit: int = 10, types=None) -> dict:
        from . import semantic

        return self._tag(semantic.hybrid_search(self.brain, query, backend, limit, types=types))


# ----- Postgres -----------------------------------------------------------------------
def _init_database(con) -> None:
    """Extensions and the text search config, shared by every store schema."""
    con.run("begin")
    try:
        con.run("select pg_advisory_xact_lock(hashtext('brain_engine_init'))")
        con.run("create extension if not exists vector")
        con.run("create extension if not exists unaccent")
        if not con.run("select 1 from pg_ts_config c join pg_namespace n on n.oid = c.cfgnamespace where n.nspname = 'public' and c.cfgname = 'brain_en'"):
            con.run(f"create text search configuration {TS_CONFIG} (copy = pg_catalog.english)")
            con.run(f"alter text search configuration {TS_CONFIG} alter mapping for hword, hword_part, word with unaccent, english_stem")
        con.run("commit")
    except Exception:
        con.run("rollback")
        raise


_initialised: set[str] = set()
_sealed_checked: dict[str, float] = {}  # per schema, per process: engines are built per query


class PgEngine:
    name = "postgres"

    def __init__(self, brain: Brain, con=None):
        self.brain = brain
        self.con = con or pg.shared_connection()
        self.notes: list[str] = []
        self.schema = f"brain_{store_key(brain)}"
        dbkey = pg.describe()
        if dbkey not in _initialised:
            _init_database(self.con)
            _initialised.add(dbkey)
        _apply_pending(self.con, brain)

    # ----- schema and sync ----------------------------------------------------------------
    def _ddl(self) -> None:
        s = self.schema
        for stmt in (
            f"create schema if not exists {s}",
            f"create table if not exists {s}.meta (k text primary key, v text)",
            f"""create table if not exists {s}.items (
                id text primary key, type text not null, source_id text, kind text, status text, origin text,
                title text, body text, cur boolean not null, superseded boolean not null, sealed boolean not null,
                doc json, row_hash text not null,
                tsv tsvector generated always as (
                    setweight(to_tsvector('{TS_CONFIG}'::regconfig, coalesce(title, '')), 'A') ||
                    setweight(to_tsvector('{TS_CONFIG}'::regconfig, coalesce(body, '')), 'B')) stored)""",
            f"create index if not exists items_tsv on {s}.items using gin (tsv)",
            f"create index if not exists items_source on {s}.items (source_id)",
            f"create table if not exists {s}.edges (seq integer not null, target text not null, type text not null, src text not null)",
            f"create index if not exists edges_target on {s}.edges (target)",
            f"create table if not exists {s}.vector_sets (backend text primary key, tbl text not null, dim integer not null, revision text)",
        ):
            self.con.run(stmt)

    def _meta(self) -> dict:
        if self.con.run("select to_regclass(:t)", t=f"{self.schema}.meta")[0][0] is None:
            return {}
        return {k: v for k, v in self.con.run(f"select k, v from {self.schema}.meta")}

    def _fresh(self, meta: dict, rev: str) -> bool:
        if meta.get("schema_version") != SCHEMA_VERSION or meta.get("revision") != rev:
            return False
        skipped = json.loads(meta.get("skipped_sealed") or "[]")
        if skipped and time.monotonic() - _sealed_checked.get(self.schema, 0.0) > SEALED_RECHECK_SECONDS:
            _sealed_checked[self.schema] = time.monotonic()
            keys = sealed.default_keys()
            if any(keys.get(sid) is not None for sid in skipped):
                return False
        return True

    def ensure(self, snap=None) -> str:
        """Bring this store's schema to the current (or given) revision; returns that revision.

        The freshness check reads the branch ref directly, so a query on an up-to-date
        index starts no git process; a sync takes a proper snapshot.
        """
        meta = self._meta()
        if self._fresh(meta, snap.rev if snap else _head(self.brain.store)):
            return meta["revision"]
        snap = snap or self.brain.snapshot()
        same_rev = meta.get("revision") == snap.rev and meta.get("schema_version") == SCHEMA_VERSION  # a returned sealed key
        self.con.run("begin")
        try:
            self.con.run("select pg_advisory_xact_lock(hashtext(:s))", s=self.schema)
            meta = self._meta()
            if meta and meta.get("schema_version") != SCHEMA_VERSION:
                self.con.run(f"drop schema {self.schema} cascade")
                meta = {}
            if same_rev or meta.get("revision") != snap.rev or meta.get("schema_version") != SCHEMA_VERSION:
                self._ddl()
                stats = self._sync(snap)
                self._set_meta(revision=snap.rev, schema_version=SCHEMA_VERSION, store_root=str(self.brain.store.root),
                               synced_at=time.strftime("%Y-%m-%dT%H:%M:%S%z"), skipped_sealed=json.dumps(stats["skipped_sealed"]),
                               last_sync=json.dumps(stats))
            self.con.run("commit")
        except Exception:
            self.con.run("rollback")
            raise
        return snap.rev

    def _set_meta(self, **kv) -> None:
        for k, v in kv.items():
            self.con.run(f"insert into {self.schema}.meta values (:k, :v) on conflict (k) do update set v = excluded.v", k=k, v=v)

    def _sync(self, snap) -> dict:
        t0 = time.perf_counter()
        rows, edges, skipped = build_rows(self.brain, snap)
        have = dict(self.con.run(f"select id, row_hash from {self.schema}.items"))
        changed = [r for r in rows if have.get(r[0]) != r[-1]]
        wanted = {r[0] for r in rows}
        removed = [i for i in have if i not in wanted]
        s = self.schema
        for k in range(0, len(removed), BATCH):
            self.con.run(f"delete from {s}.items where id = any(:ids)", ids=removed[k:k + BATCH])
        for k in range(0, len(changed), BATCH):
            cols = list(zip(*changed[k:k + BATCH]))
            self.con.run(
                f"""insert into {s}.items (id, type, source_id, kind, status, origin, title, body, cur, superseded, sealed, doc, row_hash)
                select a, b, c, d, e, f, g, h, i, j, l, m::json, n from unnest(
                    cast(:a as text[]), cast(:b as text[]), cast(:c as text[]), cast(:d as text[]), cast(:e as text[]), cast(:f as text[]),
                    cast(:g as text[]), cast(:h as text[]), cast(:i as bool[]), cast(:j as bool[]), cast(:l as bool[]), cast(:m as text[]), cast(:n as text[]))
                    as t(a, b, c, d, e, f, g, h, i, j, l, m, n)
                on conflict (id) do update set type = excluded.type, source_id = excluded.source_id, kind = excluded.kind,
                    status = excluded.status, origin = excluded.origin, title = excluded.title, body = excluded.body, cur = excluded.cur,
                    superseded = excluded.superseded, sealed = excluded.sealed, doc = excluded.doc, row_hash = excluded.row_hash""",
                **dict(zip("abcdefghijlmn", (list(c) for c in cols))),
            )
        self.con.run(f"delete from {s}.edges")
        for k in range(0, len(edges), BATCH):
            cols = list(zip(*edges[k:k + BATCH]))
            self.con.run(f"insert into {s}.edges select * from unnest(cast(:a as int[]), cast(:b as text[]), cast(:c as text[]), cast(:d as text[]))",
                         a=list(cols[0]), b=list(cols[1]), c=list(cols[2]), d=list(cols[3]))
        return {"items": len(rows), "upserted": len(changed), "removed": len(removed), "edges": len(edges),
                "skipped_sealed": skipped, "seconds": round(time.perf_counter() - t0, 3)}

    def rebuild(self) -> dict:
        """Drop this store's schema (vectors included) and build it again from the store."""
        t0 = time.perf_counter()
        self.con.run(f"drop schema if exists {self.schema} cascade")
        rev = self.ensure()
        meta = self._meta()
        return {"schema": self.schema, "revision": rev, **json.loads(meta.get("last_sync", "{}")),
                "seconds": round(time.perf_counter() - t0, 3)}

    # ----- search --------------------------------------------------------------------------
    def search(self, query: str, types=None, source_ids=None, limit: int = 10) -> dict:
        rev = self.ensure()
        terms = [t for t in re.findall(r"[A-Za-z0-9]+", query.lower()) if t not in STOP]
        if not terms:
            return {"revision": rev, "results": [], "engine": self.name}
        where = ["tsv @@ q"]
        terms = list(dict.fromkeys(terms))
        args: dict = {"tsq": " | ".join(terms), "terms": terms, "lim": int(limit)}
        if types:
            where.append("type = any(cast(:tys as text[]))")
            args["tys"] = list(types)
        if source_ids:
            args["sids"] = list(source_ids)
            where.append("(type <> 'passage' or source_id = any(cast(:sids as text[])))")
            where.append("cur and (not superseded or source_id = any(cast(:sids as text[])))")
            if not types:
                where.append("type = 'passage'")
        else:
            where.append("cur and not superseded")
        rows = self.con.run(
            # BM25-style: each term's weighted rank scaled by its inverse document frequency,
            # so a rare query word counts for more than a common one.
            f"""with q as (select to_tsquery('{TS_CONFIG}'::regconfig, :tsq) as q),
            corpus as materialized (select count(*) as n from {self.schema}.items where cur and not superseded),
            terms as materialized (
                select tq, ln(1 + (corpus.n - df.n + 0.5) / (df.n + 0.5)) as idf
                from unnest(cast(:terms as text[])) as t(term)
                cross join lateral (select to_tsquery('{TS_CONFIG}'::regconfig, t.term) as tq) x
                cross join corpus
                cross join lateral (select count(*) as n from {self.schema}.items i where i.tsv @@ x.tq and i.cur and not i.superseded) df
                where numnode(x.tq) > 0),
            hits as (
                select id, type, kind, status, origin, title, body,
                       (select sum(terms.idf * ts_rank('{{0.1, 0.2, 0.5, 1.0}}'::float4[], tsv, terms.tq, 1)) from terms where tsv @@ terms.tq) as score
                from {self.schema}.items, q where {' and '.join(where)}
                order by score desc, id limit :lim)
            select id, type, kind, status, origin, title,
                   ts_headline('{TS_CONFIG}'::regconfig, body, q.q,
                               'StartSel=[, StopSel=], MaxWords=24, MinWords=8, MaxFragments=2, FragmentDelimiter=" ... "') as snip,
                   score
            from hits, q order by score desc, id""",
            **args,
        )
        return {
            "revision": rev,
            "restricted_to_sources": source_ids or None,
            "engine": self.name,
            "results": [
                {"id": i, "type": t, "kind": k, "status": st or None, "origin": o or None,
                 **({"warning": "synthetic test material, not real knowledge"} if o and set(o.split(",")) == {"synthetic_fixture"} else {}),
                 "title": ti, "snippet": sn}
                for i, t, k, st, o, ti, sn, _ in rows
            ],
        }

    # ----- context and dependents -------------------------------------------------------------
    def context(self, item_id: str, depth: int = 2, status_overrides=None) -> dict:
        snap = self.brain.snapshot()
        self.ensure(snap)
        return _context(self.brain, item_id, depth, status_overrides, graph=PgGraph(self, snap))

    def dependents(self, record_id: str) -> list[str]:
        self.ensure()
        types = sorted(schema.BASIS_RELATIONS) + ["#premise"]
        rows = self.con.run(f"select distinct src from {self.schema}.edges where target = :t and type = any(cast(:ty as text[])) order by src",
                            t=record_id, ty=types)
        return [r[0] for r in rows]

    # ----- vectors -----------------------------------------------------------------------------
    def _vector_table(self, backend, dim: int | None = None) -> str | None:
        rows = self.con.run(f"select tbl, dim from {self.schema}.vector_sets where backend = :b", b=backend.id)
        if rows and (dim is None or rows[0][1] == dim):
            return rows[0][0]
        if dim is None:
            return None
        tbl = "vec_" + hashlib.sha256(backend.id.encode()).hexdigest()[:12]
        s = self.schema
        self.con.run(f"drop table if exists {s}.{tbl}")
        self.con.run(f"create table {s}.{tbl} (id text primary key references {s}.items (id) on delete cascade, text_hash text not null, embedding vector({int(dim)}) not null)")
        self.con.run(f"create index {tbl}_hnsw on {s}.{tbl} using hnsw (embedding vector_cosine_ops)")
        self.con.run(f"insert into {s}.vector_sets values (:b, :t, :d, null) on conflict (backend) do update set tbl = excluded.tbl, dim = excluded.dim, revision = null",
                     b=backend.id, t=tbl, d=int(dim))
        return tbl

    def semantic_index(self, backend, rebuild: bool = False, batch_size: int = 64) -> dict:
        """Embed new or changed searchable items and drop the rest. rebuild=True re-embeds everything."""
        from . import extras, semantic

        ok, why = backend.available()
        if not ok:
            raise extras.NotInstalled(why)
        snap = self.brain.snapshot()
        self.ensure(snap)
        t0 = time.perf_counter()
        items = semantic.collect_items(self.brain, snap)
        known = {r[0] for r in self.con.run(f"select id from {self.schema}.items")}
        items = [it for it in items if it["id"] in known]
        tbl = self._vector_table(backend)
        if tbl and rebuild:
            self.con.run(f"truncate {self.schema}.{tbl}")
        have = dict(self.con.run(f"select id, text_hash from {self.schema}.{tbl}")) if tbl else {}
        wanted = {it["id"] for it in items}
        todo = [it for it in items if have.get(it["id"]) != semantic.text_hash(it["text"])]
        removed = [i for i in have if i not in wanted]
        if tbl and removed:
            self.con.run(f"delete from {self.schema}.{tbl} where id = any(cast(:ids as text[]))", ids=removed)
        embed_s = 0.0
        for k in range(0, len(todo), batch_size):
            batch = todo[k:k + batch_size]
            te = time.perf_counter()
            vecs = backend.embed([it["text"] for it in batch])
            embed_s += time.perf_counter() - te
            if len(vecs) != len(batch):
                raise RuntimeError(f"backend returned {len(vecs)} vectors for {len(batch)} texts")
            tbl = self._vector_table(backend, len(vecs[0]))
            self.con.run(
                f"""insert into {self.schema}.{tbl} (id, text_hash, embedding)
                select i, h, cast(v as vector) from unnest(cast(:ids as text[]), cast(:hs as text[]), cast(:vs as text[])) as t(i, h, v)
                on conflict (id) do update set text_hash = excluded.text_hash, embedding = excluded.embedding""",
                ids=[it["id"] for it in batch], hs=[semantic.text_hash(it["text"]) for it in batch], vs=[_vec_literal(v) for v in vecs],
            )
        total = 0
        if tbl:
            self.con.run(f"update {self.schema}.vector_sets set revision = :r where backend = :b", r=snap.rev, b=backend.id)
            total = self.con.run(f"select count(*) from {self.schema}.{tbl}")[0][0]
        return {"revision": snap.rev, "backend": backend.id, "engine": self.name, "embedded": len(todo), "removed": len(removed),
                "unchanged": len(items) - len(todo), "total": total, "table": f"{self.schema}.{tbl}" if tbl else None,
                "embed_seconds": round(embed_s, 3), "seconds": round(time.perf_counter() - t0, 3)}

    def vector_search(self, backend, query: str, limit: int = 10, types=None) -> list[dict]:
        tbl = self._vector_table(backend)
        if not tbl:
            return []
        q = _vec_literal(backend.embed([query])[0])
        where = "where i.type = any(cast(:tys as text[]))" if types else ""
        args = {"q": q, "lim": int(limit), **({"tys": list(types)} if types else {})}
        self.con.run("begin")
        try:
            self.con.run(f"set local hnsw.ef_search = {min(1000, max(40, 2 * int(limit)))}")
            self.con.run("set local hnsw.iterative_scan = relaxed_order")
            rows = self.con.run(
                f"""select v.id, i.type, 1 - (v.embedding <=> cast(:q as vector)) as sim
                from {self.schema}.{tbl} v join {self.schema}.items i using (id) {where}
                order by v.embedding <=> cast(:q as vector) limit :lim""",
                **args,
            )
            self.con.run("commit")
        except Exception:
            self.con.run("rollback")
            raise
        rows = sorted(rows, key=lambda r: (-r[2], r[0]))
        return [{"id": i, "type": t, "similarity": round(float(s), 4)} for i, t, s in rows]

    def semantic_search(self, query: str, backend=None, limit: int = 10, types=None, candidates: int = 50) -> dict:
        """Postgres full text plus pgvector similarity, fused by reciprocal rank."""
        from . import semantic

        backend = backend or semantic.get_backend()
        fts = self.search(query, types, None, max(candidates, limit))
        by_id = {r["id"]: r for r in fts["results"]}
        rankings = {"fts": [r["id"] for r in fts["results"]]}
        ok, why = backend.available()
        notes, sims = [], {}
        if ok:
            got = self.con.run(f"select revision from {self.schema}.vector_sets where backend = :b", b=backend.id)
            if not got or got[0][0] != fts["revision"]:
                self.semantic_index(backend)
            vec = self.vector_search(backend, query, max(candidates, limit), types)
            rankings["vector"] = [v["id"] for v in vec]
            sims = {v["id"]: v for v in vec}
        else:
            notes.append(f"Vector ranking skipped: {why} Results are full-text only.")
        fused = semantic.rrf(rankings)[:limit]
        missing = [rid for rid, _, _ in fused if rid not in by_id]
        described = self._describe(missing) if missing else {}
        results = []
        for rid, score, ranks in fused:
            base = by_id.get(rid) or {"id": rid, "type": sims[rid]["type"], **described.get(rid, {})}
            results.append({**base, "rrf": round(score, 6), "ranks": ranks, **({"similarity": sims[rid]["similarity"]} if rid in sims else {})})
        return {"revision": fts["revision"], "backend": backend.id if ok else "none", "engine": self.name, "notes": notes, "results": results}

    def _describe(self, ids: list[str]) -> dict:
        out = {}
        for i, t, k, st, ti, body, doc in self.con.run(
            f"select id, type, kind, status, title, body, doc from {self.schema}.items where id = any(cast(:ids as text[]))", ids=ids
        ):
            if t == "passage":
                out[i] = {"title": " > ".join((doc or {}).get("heading_path") or []), "snippet": (body or "")[:240]}
            elif t == "record":
                out[i] = {"kind": k, "status": st, "title": ti}
            else:
                out[i] = {"title": ti}
        return out

    # ----- status ------------------------------------------------------------------------------
    def status(self) -> dict:
        meta = self._meta()
        head = self.brain.store.head() if self.brain.store.exists else None
        out = {"schema": self.schema, "store": str(self.brain.store.root), "revision": meta.get("revision"), "head": head,
               "fresh": bool(meta) and meta.get("revision") == head and meta.get("schema_version") == SCHEMA_VERSION,
               "synced_at": meta.get("synced_at"), "skipped_sealed": json.loads(meta.get("skipped_sealed") or "[]")}
        if meta:
            out["items"] = {t: n for t, n in self.con.run(f"select type, count(*) from {self.schema}.items group by type order by type")}
            out["searchable_passages"] = self.con.run(f"select count(*) from {self.schema}.items where type = 'passage' and cur and not superseded")[0][0]
            out["vectors"] = [{"backend": b, "table": t, "dim": d, "revision": r, "rows": self.con.run(f"select count(*) from {self.schema}.{t}")[0][0]}
                              for b, t, d, r in self.con.run(f"select backend, tbl, dim, revision from {self.schema}.vector_sets order by backend")]
            out["size"] = self.con.run("select pg_size_pretty(sum(pg_total_relation_size(c.oid))) from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = :s", s=self.schema)[0][0]
        return out


class PgGraph:
    """context()'s view of the store, answered from Postgres at one revision."""

    def __init__(self, eng: PgEngine, snap):
        self.snap = snap
        self.con = eng.con
        self.s = eng.schema
        self._recs: dict[str, dict | None] = {}

    def record(self, rid: str) -> dict | None:
        if rid not in self._recs:
            rows = self.con.run(f"select doc from {self.s}.items where id = :i and type = 'record'", i=rid)
            self._recs[rid] = rows[0][0] if rows else None
        return self._recs[rid]

    def incoming(self, rid: str) -> list[tuple[str, str]]:
        return [(t, s) for t, s in self.con.run(f"select type, src from {self.s}.edges where target = :t and type not like '#%' order by seq", t=rid)]

    def passage(self, pid: str) -> dict:
        rows = self.con.run(f"select body, origin, doc from {self.s}.items where id = :i and type = 'passage'", i=pid)
        if not rows:
            raise KeyError(pid)
        body, origin, doc = rows[0]
        return {"id": pid, "text": body, "heading_path": doc["heading_path"], "source": doc["source"], "origin_kind": origin}


# ----- building rows from the store -------------------------------------------------------------
def _row(*fields) -> tuple:
    h = hashlib.sha256(json.dumps(fields, ensure_ascii=False).encode()).hexdigest()[:24]
    return (*fields, h)


def build_rows(brain: Brain, snap) -> tuple[list[tuple], list[tuple], list[str]]:
    """Item rows, edge rows and the sealed sources skipped for want of a key."""
    from .ingest import versions

    src_paths = snap.glob("sources/", "/source.json")
    passage_files = [p for p in snap.glob("sources/", "/passages.json")]
    snap.read_many(src_paths + passage_files + snap.glob("sources/", "/extractions/current.json"))
    sources = {}
    for path in src_paths:
        meta = snap.read_json(path)
        sources[meta["id"]] = meta
    old = {m["supersedes"] for m in sources.values() if m.get("supersedes")}
    by_source: dict[str, list[str]] = {}
    for p in passage_files:
        parts = p.split("/")
        by_source.setdefault(parts[1], []).append(p)

    rows: list[tuple] = []
    seen: set[str] = set()
    skipped: list[str] = []
    for sid, meta in sources.items():
        cur = versions.current_key(snap, sid)
        origin = meta["origin"]["kind"]
        is_sealed = sealed.is_sealed(meta)
        sets: list[tuple[str, list[dict]]] = []
        if snap.has(f"sources/{sid}/passages.sealed"):
            try:
                sets.append((versions.LEGACY, sealed.read_passages(snap, sid)))
            except sealed.SealError:
                skipped.append(sid)
        for path in by_source.get(sid, []):
            parts = path.split("/")
            key = versions.LEGACY if len(parts) == 3 else parts[3]
            sets.append((key, snap.read_json(path)))
        for key, ps in sets:
            for p in ps:
                if p["id"] in seen:
                    continue
                seen.add(p["id"])
                heading = p.get("heading_path") or []
                rows.append(_row(p["id"], "passage", sid, p.get("kind", ""), "", origin, " > ".join(heading) + " | " + meta["title"], p["text"],
                                 key == cur, sid in old, is_sealed, json.dumps({"heading_path": heading, "source": meta["title"], "extraction": key}, ensure_ascii=False)))
    edges: list[tuple] = []
    for rec in brain.records(snap).values():
        origins = sorted({sources[e["passage"].split(":")[0]]["origin"]["kind"] for e in rec.get("evidence", []) if e["passage"].split(":")[0] in sources})
        rows.append(_row(rec["id"], "record", None, rec["kind"], rec["status"], ",".join(origins), schema.record_label(rec), schema.record_text(rec),
                         True, False, False, json.dumps(rec, ensure_ascii=False)))
        for rel in rec.get("relations", []):
            edges.append((len(edges), rel["target"], rel["type"], rec["id"]))
        if rec["kind"] == "argument":
            edges.append((len(edges), rec["conclusion"], "argued_by", rec["id"]))
            for prem in rec.get("premises", []):
                edges.append((len(edges), prem, "#premise", rec["id"]))
    for path in snap.glob("articles/", ".md"):
        art = parse_article(snap.read(path).decode())
        rows.append(_row(art["id"], "article", None, "article", art["status"], "", art["title"], art["body"], True, False, False, None))
    return rows, edges, sorted(skipped)


def _head(store) -> str:
    """The branch head read from the ref files (no git process); git itself if unusual."""
    try:
        head = (store.git_dir / "HEAD").read_text().strip()
        if head.startswith("ref: "):
            ref = head[5:]
            if (store.git_dir / ref).exists():
                return (store.git_dir / ref).read_text().strip()
            for line in (store.git_dir / "packed-refs").read_text().splitlines():
                if line.endswith(" " + ref):
                    return line.split()[0]
        elif re.fullmatch(r"[0-9a-f]{40}", head):
            return head
    except OSError:
        pass
    return store.head()


def _vec_literal(vec) -> str:
    return "[" + ",".join(f"{float(x):.7g}" for x in vec) + "]"


# ----- erasing sealed sources (D-048) -------------------------------------------------------------
def _pending_path(brain: Brain) -> Path:
    return Path(brain.cache_path) / PENDING


def _purge(con, source_ids: list[str]) -> dict:
    schemas = [r[0] for r in con.run(
        "select n.nspname from pg_namespace n join pg_class c on c.relnamespace = n.oid where n.nspname like 'brain\\_%' and c.relname = 'items'")]
    deleted = {}
    for s in schemas:
        con.run(f"delete from {s}.items where source_id = any(cast(:ids as text[]))", ids=source_ids)
        n = con.row_count
        if n and n > 0:
            deleted[s] = n
            # Rewrite the tables so the decrypted text leaves the data files, not just the visible rows.
            con.run(f"vacuum full {s}.items")
            for (tbl,) in con.run(f"select tbl from {s}.vector_sets"):
                con.run(f"vacuum full {s}.{tbl}")
    return deleted


def _apply_pending(con, brain: Brain) -> None:
    path = _pending_path(brain)
    if not path.exists():
        return
    ids = json.loads(path.read_text())
    if ids:
        _purge(con, ids)
    path.unlink(missing_ok=True)


def purge_source(brain: Brain, source_id: str) -> dict:
    """Delete an erased source's rows from every store schema; queue it if Postgres is down."""
    path = _pending_path(brain)
    ids = sorted(set(json.loads(path.read_text()) if path.exists() else []) | {source_id})
    try:
        con = pg.connect(timeout=1.0)
    except pg.Unavailable as e:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(ids))
        return {"purged": False, "queued": ids, "detail": str(e)}
    try:
        deleted = _purge(con, ids)
    finally:
        con.close()
    path.unlink(missing_ok=True)
    return {"purged": True, "deleted_rows": deleted}
