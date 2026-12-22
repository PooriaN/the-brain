"""Semantic search plumbing: embedding backends, a vector cache and hybrid ranking.

- Backends embed text. "none" is the default and keeps semantic search off. fastembed,
  sentence-transformers and ollama are detected at runtime and never installed here.
- VectorIndex is a derived SQLite file under .brain-cache, one per store and backend
  model, so vectors from different models never mix. Rows are keyed by item id and a
  hash of the embedded text: an update embeds only new or changed items and drops
  removed ones. Vectors are float32 blobs (array module); cosine is pure Python over
  unit-normalised vectors.
- hybrid_search fuses the FTS5 ranking with vector similarity by reciprocal rank fusion.

Passages come from each source's current extraction (ingest/versions.py).
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
import urllib.request
from array import array
from pathlib import Path

from . import extras, schema
from .service import Brain, parse_article

RRF_K = 60


# ----- backends ---------------------------------------------------------------
class EmbeddingBackend:
    name = "base"
    model = ""

    @property
    def id(self) -> str:
        return f"{self.name}:{self.model}"

    def available(self) -> tuple[bool, str]:
        return True, ""

    def embed(self, texts: list[str]) -> list[list[float]]:  # pragma: no cover
        raise NotImplementedError


class NoneBackend(EmbeddingBackend):
    name = "none"

    def available(self) -> tuple[bool, str]:
        return False, "Semantic search is off (backend 'none'). Choose a backend with --backend or BRAIN_EMBEDDINGS."

    def embed(self, texts):
        raise extras.NotInstalled(self.available()[1])


class _LibraryBackend(EmbeddingBackend):
    module = ""
    package = ""

    def __init__(self, model: str | None = None):
        self.model = model or self.model

    def available(self) -> tuple[bool, str]:
        loc = extras.where(self.module)
        if loc:
            return True, f"{self.module} found ({loc})"
        return False, extras.not_installed_message(self.package, "this embedding backend")

    def embed(self, texts):
        loc = extras.where(self.module)
        if not loc:
            raise extras.NotInstalled(self.available()[1])
        if loc == "process":
            from . import extras_worker

            return extras_worker.embed(self.module, self.model, texts)["vectors"]
        return extras.run_worker({"cmd": "embed", "library": self.module, "model": self.model, "texts": texts})["vectors"]


class FastEmbedBackend(_LibraryBackend):
    name = "fastembed"
    module = "fastembed"
    package = "fastembed"
    model = "BAAI/bge-small-en-v1.5"


class SentenceTransformersBackend(_LibraryBackend):
    name = "sentence-transformers"
    module = "sentence_transformers"
    package = "sentence-transformers"
    model = "sentence-transformers/all-MiniLM-L6-v2"


class OllamaBackend(EmbeddingBackend):
    """A local Ollama server (http://localhost:11434). Used only when selected."""

    name = "ollama"
    model = "nomic-embed-text"

    def __init__(self, model: str | None = None, host: str | None = None):
        self.model = model or self.model
        self.host = (host or os.environ.get("OLLAMA_HOST", "http://localhost:11434")).rstrip("/")

    def _post(self, path: str, body: dict, timeout: float) -> dict:
        req = urllib.request.Request(self.host + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())

    def available(self) -> tuple[bool, str]:
        try:
            with urllib.request.urlopen(self.host + "/api/tags", timeout=1.5) as r:
                tags = json.loads(r.read())
        except OSError:
            return False, f"No Ollama server at {self.host}. Install Ollama and run `ollama pull {self.model}`."
        names = {m.get("name", "").split(":")[0] for m in tags.get("models", [])}
        if self.model.split(":")[0] not in names:
            return False, f"Ollama is running but model {self.model} is not pulled (`ollama pull {self.model}`)."
        return True, f"ollama at {self.host}"

    def embed(self, texts):
        return self._post("/api/embed", {"model": self.model, "input": texts}, timeout=300)["embeddings"]


BACKENDS = {"none": NoneBackend, "fastembed": FastEmbedBackend, "sentence-transformers": SentenceTransformersBackend, "ollama": OllamaBackend}


def get_backend(name: str | None = None, model: str | None = None) -> EmbeddingBackend:
    name = name or os.environ.get("BRAIN_EMBEDDINGS", "none")
    if name not in BACKENDS:
        raise KeyError(f"unknown embedding backend {name}; known: {sorted(BACKENDS)}")
    cls = BACKENDS[name]
    return cls() if cls is NoneBackend else cls(model)


def backends_status() -> list[dict]:
    out = []
    for name in BACKENDS:
        b = get_backend(name)
        ok, why = b.available()
        out.append({"backend": name, "model": b.model or None, "available": ok, "detail": why})
    return out


# ----- vectors ----------------------------------------------------------------
def _unit(vec) -> array:
    a = array("f", vec)
    n = math.sqrt(sum(x * x for x in a)) or 1.0
    return array("f", (x / n for x in a))


def _dot(a: array, b: array) -> float:
    return sum(x * y for x, y in zip(a, b))


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def superseded_sources(snap) -> set[str]:
    """Sources that a newer version replaces. Their passages stay citable but are not
    search results: otherwise every capture of a long session repeats the same hit."""
    return {m["supersedes"] for m in (snap.read_json(p) for p in snap.glob("sources/", "/source.json")) if m.get("supersedes")}


def collect_items(brain: Brain, snap=None) -> list[dict]:
    """Everything worth embedding at one revision: current passages of current source
    versions, records, articles."""
    from .ingest import versions

    snap = snap or brain.snapshot()
    items = []
    old = superseded_sources(snap)
    for path in snap.glob("sources/", "/source.json"):
        src = snap.read_json(path)
        if src["id"] in old:
            continue
        for p in versions.current_passages(snap, src["id"]):
            heading = " > ".join(p.get("heading_path") or [])
            items.append({"id": p["id"], "type": "passage", "text": (heading + "\n" if heading else "") + p["text"]})
    for rec in brain.records(snap).values():
        items.append({"id": rec["id"], "type": "record", "text": schema.record_label(rec) + "\n" + schema.record_text(rec)})
    for path in snap.glob("articles/", ".md"):
        art = parse_article(snap.read(path).decode())
        items.append({"id": art["id"], "type": "article", "text": art["title"] + "\n" + art["body"]})
    return items


class VectorIndex:
    def __init__(self, brain: Brain, backend: EmbeddingBackend):
        self.brain = brain
        self.backend = backend
        key = hashlib.sha256(str(brain.store.root).encode()).hexdigest()[:10]
        slug = re.sub(r"[^A-Za-z0-9]+", "-", backend.id).strip("-")
        Path(brain.cache_path).mkdir(parents=True, exist_ok=True)
        self.path = Path(brain.cache_path) / f"vectors-{key}-{slug}.sqlite"

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.path)
        con.execute("create table if not exists meta(k text primary key, v text)")
        con.execute("create table if not exists vectors(id text primary key, type text, text_hash text, backend text, dim integer, vec blob)")
        return con

    def update(self, rebuild: bool = False, batch_size: int = 64) -> dict:
        """Embed new or changed items and drop removed ones. rebuild=True re-embeds everything."""
        ok, why = self.backend.available()
        if not ok:
            raise extras.NotInstalled(why)
        snap = self.brain.snapshot()
        items = collect_items(self.brain, snap)
        con = self._connect()
        try:
            if rebuild:
                con.execute("delete from vectors")
            have = {r[0]: (r[1], r[2]) for r in con.execute("select id, text_hash, backend from vectors")}
            wanted = {it["id"]: it for it in items}
            todo = [it for it in items if have.get(it["id"]) != (text_hash(it["text"]), self.backend.id)]
            removed = [i for i in have if i not in wanted]
            con.executemany("delete from vectors where id = ?", [(i,) for i in removed])
            for k in range(0, len(todo), batch_size):
                batch = todo[k:k + batch_size]
                vecs = self.backend.embed([it["text"] for it in batch])
                if len(vecs) != len(batch):
                    raise RuntimeError(f"backend returned {len(vecs)} vectors for {len(batch)} texts")
                con.executemany(
                    "insert or replace into vectors values (?,?,?,?,?,?)",
                    [(it["id"], it["type"], text_hash(it["text"]), self.backend.id, len(v), _unit(v).tobytes()) for it, v in zip(batch, vecs)],
                )
            con.execute("insert or replace into meta values ('revision', ?)", (snap.rev,))
            con.execute("insert or replace into meta values ('backend', ?)", (self.backend.id,))
            con.commit()
            total = con.execute("select count(*) from vectors").fetchone()[0]
        finally:
            con.close()
        return {"revision": snap.rev, "backend": self.backend.id, "embedded": len(todo), "removed": len(removed),
                "unchanged": len(items) - len(todo), "total": total, "path": str(self.path)}

    def revision(self) -> str | None:
        con = self._connect()
        try:
            row = con.execute("select v from meta where k='revision'").fetchone()
            return row[0] if row else None
        finally:
            con.close()

    def search(self, query: str, limit: int = 10, types: list[str] | None = None) -> list[dict]:
        q = _unit(self.backend.embed([query])[0])
        con = self._connect()
        try:
            rows = con.execute("select id, type, vec from vectors where backend = ?", (self.backend.id,)).fetchall()
        finally:
            con.close()
        scored = []
        for rid, typ, blob in rows:
            if types and typ not in types:
                continue
            v = array("f")
            v.frombytes(blob)
            if len(v) != len(q):
                continue
            scored.append((_dot(q, v), rid, typ))
        scored.sort(key=lambda t: (-t[0], t[1]))
        return [{"id": rid, "type": typ, "similarity": round(s, 4)} for s, rid, typ in scored[:limit]]


# ----- hybrid ranking -----------------------------------------------------------
def rrf(rankings: dict[str, list[str]], k: int = RRF_K) -> list[tuple[str, float, dict[str, int]]]:
    """Reciprocal rank fusion. rankings: {name: [id, ...] best first}."""
    scores: dict[str, float] = {}
    ranks: dict[str, dict[str, int]] = {}
    for name, ids in rankings.items():
        for pos, i in enumerate(ids, 1):
            scores[i] = scores.get(i, 0.0) + 1.0 / (k + pos)
            ranks.setdefault(i, {})[name] = pos
    return sorted(((i, s, ranks[i]) for i, s in scores.items()), key=lambda t: (-t[1], t[0]))


def hybrid_search(brain: Brain, query: str, backend: EmbeddingBackend | None = None, limit: int = 10,
                  candidates: int = 50, types: list[str] | None = None) -> dict:
    """FTS5 plus vector similarity, fused by reciprocal rank. Falls back to FTS only, saying so."""
    from .index import Index

    backend = backend or get_backend()
    fts = Index(brain).search(query, types, None, max(candidates, limit))
    old = superseded_sources(brain.snapshot(fts["revision"]))
    fts["results"] = [r for r in fts["results"] if r.get("type") != "passage" or r["id"].split(":")[0] not in old]
    by_id = {r["id"]: r for r in fts["results"]}
    rankings = {"fts": [r["id"] for r in fts["results"]]}
    ok, why = backend.available()
    notes = []
    if ok:
        vi = VectorIndex(brain, backend)
        if vi.revision() != fts["revision"]:
            vi.update()
        vec = vi.search(query, max(candidates, limit), types)
        rankings["vector"] = [v["id"] for v in vec]
        sims = {v["id"]: v for v in vec}
    else:
        notes.append(f"Vector ranking skipped: {why} Results are full-text only.")
        sims = {}
    fused = rrf(rankings)[:limit]
    results = []
    snap = None
    for rid, score, ranks in fused:
        base = by_id.get(rid)
        if base is None:  # found by vector similarity only: describe it from the store
            snap = snap or brain.snapshot(fts["revision"])
            base = {"id": rid, "type": sims[rid]["type"], **_describe(brain, snap, rid, sims[rid]["type"])}
        results.append({**base, "rrf": round(score, 6), "ranks": ranks,
                        **({"similarity": sims[rid]["similarity"]} if rid in sims else {})})
    return {"revision": fts["revision"], "backend": backend.id if ok else "none", "notes": notes, "results": results}


def _describe(brain: Brain, snap, item_id: str, typ: str) -> dict:
    from .ingest import versions

    if typ == "passage":
        p = versions.resolve_passage(snap, item_id)
        return {"title": " > ".join(p.get("heading_path") or []), "snippet": p["text"][:240]} if p else {}
    if typ == "record" and snap.has(f"records/{item_id}.json"):
        rec = snap.read_json(f"records/{item_id}.json")
        return {"kind": rec["kind"], "status": rec["status"], "title": schema.record_label(rec)}
    if typ == "article" and snap.has(f"articles/{item_id}.md"):
        return {"title": parse_article(snap.read(f"articles/{item_id}.md").decode())["title"]}
    return {}
