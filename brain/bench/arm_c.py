"""Arm C: NVIDIA Auto Ontology's conversation pipeline as a rival arm (D-053), models through the CLIs (D-054).

How it runs:
- Their code (auto-ontology at 2c485bed, with auto-ontology-eval at f590d1cc on the path)
  lives in ~/.brain-reference/ with its own interpreter (~/.brain-reference/venv). The
  Brain never imports it: arm_c_worker.py runs in that interpreter, one JSON request in,
  one JSON reply out, logs to a file in the run directory.
- Their store is a separate database, auto_ontology_ref, on the Brain's own Postgres
  (port 5433). Every POSTGRES_* variable is set explicitly; the worker never sees
  another database.
- Every model call goes to a local OpenAI-compatible shim (shim.py) bound to
  127.0.0.1, which answers through `claude -p` (default) or `codex exec`. Embeddings
  come from the Brain's local fastembed model (BAAI/bge-small-en-v1.5) through the
  shim, offline; the vector width is probed from the model and passed to their code.
  The hashed lexical embedding is only an explicit fallback.

Corpus to transcripts (their pipeline reads conversations, not documents):
- One transcript per programme, every document in date order, one session per
  document. The first turn of a session names the document (title, type, date, with the
  date as the turn's time anchor); the document text is the reply, split into turns of
  at most 4,000 characters. Steering minutes and the CSV registers, which span
  programmes, form one more "organisation" transcript.
- Per-programme transcripts keep each programme's history in one transcript, which is
  what their derive step needs to compute supersession (it works within a transcript).
  At about 120,000 tokens each they sit near the 100K BEAM scale their build is tuned for.
- All transcripts share one scope, so the agent searches the whole corpus.

Arm C answers through their own ReAct agent with conversation search on, exactly as
their BEAM harness calls it. The same blind judges as arms A and B score it.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import random
import re
import secrets
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import clis, crypto
from . import runner as R
from .shim import Shim, make_embedder

REF = Path.home() / ".brain-reference"
VENV_PY = REF / "venv" / "bin" / "python"
AO_ROOT = REF / "auto-ontology"
WORKER = Path(__file__).with_name("arm_c_worker.py")
DB = {"host": "127.0.0.1", "port": "5433", "user": "brain", "database": "auto_ontology_ref"}
SCOPE = "bench_corpus"
TURN_CHARS = 4000
MODEL_NAME = "openai/cli"  # the openai/ prefix routes their client through ChatOpenAI; no "claude" so json_schema is used

ACCESS_C = ("You can reach the records only through conversation search. Each of the organisation's documents was loaded "
            "as a session of a transcript, one transcript per programme plus one for organisation-wide documents; a session "
            "opens by naming the document, its type and its date.")

EXTRA_REDACTIONS = [
    (re.compile(r"\[?\b[Tt]urns?\s*#?\d+(?:\s*(?:[-,]|and|to)\s*\d+)*\]?"), "[ref]"),
    (re.compile(r"\b(?:bench_corpus|beam_100K_\d+)\b"), "[ref]"),
    (re.compile(r"\b[Ss]ession\s+\d+\b"), "[ref]"),
    (re.compile(r"\btranscripts?\b", re.I), "records"),
    (re.compile(r"\bconversation search\b", re.I), "search"),
]


def sanitise(text: str) -> str:
    """The runner's redactions plus arm C's citation style, applied to every arm alike."""
    text = R.sanitise(text)
    for rx, rep in EXTRA_REDACTIONS:
        text = rx.sub(rep, text)
    return text


# ----- environment ----------------------------------------------------------------------
# Their LLM client times out after LLM_INVOKE_TIMEOUT_S (default 120 s, no retries of its
# own). The shim may hold a request while it waits out a usage limit (clis.GATE, up to
# 12 hours), so the client must wait longer than that cap.
INVOKE_TIMEOUT_S = 13 * 3600
WORKER_TIMEOUT_S = 40 * 3600


def worker_env(shim_url: str, token: str, dims: int = 1024, embed_model: str = "local-hashed",
               invoke_timeout: int = INVOKE_TIMEOUT_S) -> dict:
    keep = {k: os.environ[k] for k in ("PATH", "HOME", "LANG", "TMPDIR", "USER") if k in os.environ}
    env = {**keep, "POSTGRES_HOST": DB["host"], "POSTGRES_PORT": DB["port"], "POSTGRES_USER": DB["user"],
           "POSTGRES_PASSWORD": "trust-auth-unused", "POSTGRES_DATABASE": DB["database"],
           "EMBED_DIMENSIONS": str(dims), "LLM_MAX_INFLIGHT": "4", "PYTHONNOUSERSITE": "1",
           "LLM_INVOKE_TIMEOUT_S": str(int(invoke_timeout))}
    for prefix in ("DEFAULT_MODELS", "REASONING", "NON_REASONING"):
        env.update({f"{prefix}_ENDPOINT": shim_url, f"{prefix}_API_KEY": token, f"{prefix}_MODEL": MODEL_NAME})
    env.update({"EMBED_ENDPOINT": shim_url, "EMBED_API_KEY": token, "EMBED_MODEL": embed_model,
                "RERANK_ENDPOINT": shim_url, "RERANK_API_KEY": token, "RERANK_MODEL": MODEL_NAME})
    return env


def run_worker(req: dict, env: dict, log: Path, timeout: int = WORKER_TIMEOUT_S) -> dict:
    log = Path(log).resolve()
    log.parent.mkdir(parents=True, exist_ok=True)
    if "root" in req:
        req = {**req, "root": str(Path(req["root"]).resolve())}
    req = {**req, "log": str(log)}
    try:
        proc = subprocess.run([str(VENV_PY), "-s", str(WORKER)], input=json.dumps(req).encode(), capture_output=True,
                              env=env, cwd=log.parent, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"worker timed out after {timeout} s (see {log.name})"}
    lines = [ln for ln in proc.stdout.decode(errors="replace").splitlines() if ln.startswith("{")]
    if not lines:
        return {"ok": False, "error": f"worker exit {proc.returncode}, no reply (see {log.name})"}
    return json.loads(lines[-1])


def _psql(sql: str, db: str = DB["database"]) -> str:
    psql = shutil.which("psql") or "/opt/homebrew/opt/postgresql@18/bin/psql"
    return subprocess.run([psql, "-h", "localhost", "-p", DB["port"], "-U", DB["user"], "-d", db, "-tAc", sql],
                          capture_output=True, text=True, check=True).stdout.strip()


def vector_tables(dims: int) -> dict:
    """Their vector tables in auto_ontology_ref: {table: width}, and which do not match `dims`."""
    rows = _psql("SELECT c.relname, a.atttypmod FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid "
                 "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'vdb' AND c.relkind = 'r' "
                 "AND a.attname = 'embedding' AND NOT a.attisdropped")
    widths = {r.split("|")[0]: int(r.split("|")[1]) for r in rows.splitlines() if "|" in r}
    return {"tables": widths, "mismatched": sorted(t for t, w in widths.items() if w != dims)}


def reset_vector_tables(dims: int) -> list[str]:
    """Drop their vector tables whose width is not `dims` (only in auto_ontology_ref), so a
    re-ingest with another embedding model can recreate them. Returns the tables dropped."""
    assert DB["database"] == "auto_ontology_ref" and DB["port"] == "5433"
    bad = vector_tables(dims)["mismatched"]
    for t in bad:
        _psql('DROP TABLE IF EXISTS vdb."%s"' % t.replace('"', ""))
    return bad


def setup(env_extra: dict | None = None) -> dict:
    """Create the separate database (if missing), pgvector, and their schema. Never touches `brain`."""
    psql = shutil.which("psql") or "/opt/homebrew/opt/postgresql@18/bin/psql"
    base = [psql, "-h", "localhost", "-p", DB["port"], "-U", DB["user"], "-tAc"]
    have = subprocess.run(base + ["SELECT 1 FROM pg_database WHERE datname='auto_ontology_ref'", "-d", "postgres"],
                          capture_output=True, text=True).stdout.strip()
    if have != "1":
        subprocess.run(base + ["CREATE DATABASE auto_ontology_ref", "-d", "postgres"], check=True, capture_output=True)
    subprocess.run(base + ["CREATE EXTENSION IF NOT EXISTS vector", "-d", DB["database"]], check=True, capture_output=True)
    env = worker_env("http://127.0.0.1:9/v1", "unused")
    proc = subprocess.run([str(VENV_PY), "-s", "-m", "alembic", "upgrade", "head"], cwd=AO_ROOT, env=env, capture_output=True)
    if proc.returncode != 0:
        raise SystemExit("their migrations failed: " + proc.stderr.decode(errors="replace")[-300:])
    tables = subprocess.run(base + ["SELECT count(*) FROM information_schema.tables WHERE table_schema NOT IN "
                                    "('pg_catalog','information_schema')", "-d", DB["database"]],
                            capture_output=True, text=True).stdout.strip()
    return {"database": DB["database"], "port": DB["port"], "tables": int(tables or 0)}


# ----- corpus as transcripts ---------------------------------------------------------------
def _doc_meta(path: Path, corpus: Path) -> tuple[str, str, str, str | None]:
    """(date, title, type, programme or None) from the document header."""
    from .loader import _csv_title, corpus_files  # noqa: F401  (corpus_files used by caller)
    text = path.read_text()
    folder = path.relative_to(corpus).parts[0]
    if path.suffix == ".csv":
        m = re.findall(r"(\d{4}-\d{2}-\d{2})", path.stem)
        return (m[-1] if m else "0000-00-00"), _csv_title(path), f"{folder} spreadsheet", None
    title = (re.search(r"^# (.+)$", text, re.M) or [None, path.stem])[1]
    date = (re.search(r"^Date: (\d{4}-\d{2}-\d{2})$", text, re.M) or [None, "0000-00-00"])[1]
    dtype = (re.search(r"^Type: (.+)$", text, re.M) or [None, folder])[1]
    prog = re.search(r"^Programme: (.+)$", text, re.M)
    return date, title, dtype, (prog.group(1).strip() if prog else None)


def programmes(corpus: Path) -> list[str]:
    out = set()
    for p in Path(corpus).rglob("*.md"):
        m = re.search(r"^Programme: (.+)$", p.read_text(), re.M)
        if m:
            out.add(m.group(1).strip())
    return sorted(out)


def corpus_transcripts(corpus: Path, out_root: Path, only: list[str] | None = None, include_org: bool = True,
                       max_docs: int | None = None) -> dict:
    """Write <out_root>/conversations/<id>.json. Returns {id: {programme, documents, turns, chars}}."""
    from .loader import csv_to_markdown, corpus_files
    corpus = Path(corpus)
    groups: dict[str, list] = {}
    for date, path in corpus_files(corpus):
        d, title, dtype, prog = _doc_meta(path, corpus)
        key = prog or "Organisation"
        groups.setdefault(key, []).append((d or date, title, dtype, path))
    names = [p for p in sorted(k for k in groups if k != "Organisation") if not only or p in only]
    if include_org:
        names.append("Organisation")
    conv_dir = out_root / "conversations"
    if conv_dir.exists():
        shutil.rmtree(conv_dir)
    conv_dir.mkdir(parents=True)
    index = {}
    for n, name in enumerate(names, 1):
        docs = sorted(groups.get(name, []), key=lambda t: (t[0], str(t[3])))[: max_docs or None]
        sessions = []
        for date, title, dtype, path in docs:
            text = path.read_text()
            if path.suffix == ".csv":
                text = csv_to_markdown(text, title, date)
            chunks = [text[i:i + TURN_CHARS] for i in range(0, len(text), TURN_CHARS)] or [""]
            msgs = []
            for k, chunk in enumerate(chunks):
                head = f"Document: {title}\nType: {dtype}\nDate: {date}" if k == 0 else f"(continued: {title}, part {k + 1})"
                msgs.append({"role": "user", "content": head, "time_anchor": date})
                msgs.append({"role": "assistant", "content": chunk})
            sessions.append(msgs)
        cid = str(n)
        (conv_dir / f"{cid}.json").write_text(json.dumps({"conversation_id": cid, "chat": sessions}))
        index[cid] = {"programme": name, "documents": len(docs), "turns": sum(len(s) // 2 for s in sessions),
                      "chars": sum(len(m["content"]) for s in sessions for m in s)}
    (out_root / "index.json").write_text(json.dumps(index, indent=2))
    return index


def questions_for(qs: list[dict], programme: str, progs: list[str], limit: int) -> list[dict]:
    """Questions that name this programme and no other, one per category first. In memory only."""
    def names(q):
        return {p for p in progs if re.search(rf"\b{re.escape(p)}\b", q["question"], re.I)}
    mine = [q for q in qs if names(q) == {programme}]
    picked, seen = [], set()
    for q in mine:
        if q["category"] not in seen:
            picked.append(q)
            seen.add(q["category"])
    picked += [q for q in mine if q not in picked]
    return picked[:limit]


# ----- arm C machinery ------------------------------------------------------------------------
class Pipeline:
    """A shim plus a worker environment. Use as a context manager."""

    def __init__(self, run_dir: Path, answer_backend, build_backend=None, slots: int = 4, embedder=None):
        self.run_dir = Path(run_dir)
        self.answer_backend, self.build_backend = answer_backend, build_backend or answer_backend
        self.shim = Shim(self.build_backend, model_name=MODEL_NAME, max_inflight=slots,
                         embedder=embedder if embedder is not None else make_embedder("fastembed"))

    def __enter__(self):
        url = self.shim.start()  # starts the embedder, so its width is known
        self.env = worker_env(url, self.shim.token, dims=self.shim.dims, embed_model=self.shim.embedder.model)
        return self

    def __exit__(self, *exc):
        self.shim.stop()

    def phase(self, name: str, backend=None) -> None:
        self.shim.ledger.set_phase(name)
        if backend is not None:
            self.shim.backend = backend

    def ingest(self, root: Path, scope: str, ids: list[str]) -> dict:
        self.phase("ingest")
        # Ingest embeds every turn again; tables of another width (another embedding model) must go first.
        dropped = reset_vector_tables(self.shim.dims)
        if dropped:
            (self.run_dir / "logs").mkdir(parents=True, exist_ok=True)
            with open(self.run_dir / "logs" / "vector-tables.log", "a") as fh:
                fh.write(json.dumps({"dropped": dropped, "dims": self.shim.dims}) + "\n")
        return run_worker({"cmd": "ingest", "root": str(root), "scope": scope, "ids": ids}, self.env,
                          self.run_dir / "logs" / "ingest.log")

    def build(self, scope: str, cid: str, verify: bool = True, subject_agent: bool = True) -> dict:
        self.phase("build", self.build_backend)
        return run_worker({"cmd": "build", "scope": scope, "id": cid, "verify": verify, "subject_agent": subject_agent},
                          self.env, self.run_dir / "logs" / f"build-{scope}-{cid}.log")

    def answer(self, items: list[dict], scope: str, workers: int = 2) -> dict:
        self.phase("answer", self.answer_backend)
        return run_worker({"cmd": "answer", "scope": scope, "questions": items, "workers": workers}, self.env,
                          self.run_dir / "logs" / "answer.log")


def _meter(ledger: dict, phase: str) -> dict:
    d = ledger.get(phase) or {}
    return {k: d.get(k) for k in ("calls", "errors", "retries", "seconds", "cost_usd", "input_tokens", "output_tokens")}


def beam_arm_c(paths, qs: list[dict], cids: list[str], model: str = "sonnet", run_dir: Path | None = None,
               build: dict | None = None):
    """Arm C on BEAM, as their harness does it: one scope per conversation, graph per conversation, agent answers."""
    build = build or {}
    run_dir = Path(run_dir or paths.runs / "arm-c")
    answer_be = clis.make("claude", model, cwd=run_dir / "cli-cwd")
    build_be = clis.make(build.get("backend", "claude"), build.get("model", model), cwd=run_dir / "cli-cwd")
    info, answers = {}, {}
    with Pipeline(run_dir, answer_be, build_be) as pl:
        for cid in cids:
            scope = f"beam_{paths.scale}_{cid}"
            ing = pl.ingest(paths.data, scope, [cid])
            info[cid] = {"ingest": ing}
            if not build.get("skip_graph"):
                info[cid]["graph"] = pl.build(scope, cid, verify=build.get("verify", True),
                                              subject_agent=build.get("subject_agent", True))
        from .beam import ANSWER_C, key_of
        for cid in cids:
            items = [{"key": key_of(q), "question": q["question"]} for q in qs
                     if q["conversation_id"] == cid]
            res = pl.answer(items, f"beam_{paths.scale}_{cid}")
            for k, v in (res.get("answers") or {}).items():
                answers[k] = v
            if not res.get("ok"):
                info[cid]["answer_error"] = res.get("error")
        led = pl.shim.ledger.snapshot()
    meter = {"build": _meter(led, "build"), "answer": _meter(led, "answer"), "ingest": _meter(led, "ingest"),
             "cost_usd": round(sum((led.get(p) or {}).get("cost_usd", 0) for p in led), 4),
             "graph_valid": build.get("skip_graph") is not True and (led.get("build") or {}).get("errors", 0) == 0
             and all((v.get("graph") or {}).get("ok") for v in info.values())}
    return info, answers, meter


# ----- judges ----------------------------------------------------------------------------------
# The last complete verdict object wins when a judge writes more than one (shared with the weekly runner).
parse_judgement = R.parse_judgement


def judge_codex(backend, q: dict, ans_text: str, label: str) -> dict:
    prompt = R.JUDGE.format(question=q["question"], reference=q["reference"], rubric=R.rubric_text(q["rubric"]), label=label,
                            answer=sanitise(ans_text) or "(no answer)")
    res = backend.complete(prompt)
    if res.get("commands"):
        return {**res, "judgement": None, "score": None, "correct": None, "error": "judge ran commands; refused"}
    j = parse_judgement(res.get("text", "")) if not res.get("error") else None
    return {**res, "judgement": j, **R.score(q["rubric"], j)}


def judge_claude(backend, q: dict, ans_text: str, label: str, run_dir: Path, model: str, budget: float) -> dict:
    prompt = R.JUDGE.format(question=q["question"], reference=q["reference"], rubric=R.rubric_text(q["rubric"]), label=label,
                            answer=sanitise(ans_text) or "(no answer)")
    res = backend.run(prompt, run_dir / "judge", model, tools=[], allowed=[], mcp_config={"mcpServers": {}}, budget=budget)
    j = parse_judgement(res.get("text", ""))
    return {**res, "judgement": j, **R.score(q["rubric"], j)}


def agreement(pairs: list[tuple[dict, dict]]) -> dict:
    """Agreement between two judges' verdicts on the same answers."""
    same = total = both_correct = 0
    diffs = []
    for a, b in pairs:
        ja, jb = a.get("judgement") or {}, b.get("judgement") or {}
        if not ja or not jb or a.get("score") is None or b.get("score") is None:
            continue
        for part in ("must", "should", "must_not"):
            for k in set((ja.get(part) or {})) | set((jb.get(part) or {})):
                total += 1
                same += str((ja.get(part) or {}).get(k)).lower() == str((jb.get(part) or {}).get(k)).lower()
        both_correct += a.get("correct") == b.get("correct")
        diffs.append(abs(a["score"] - b["score"]))
    n = len(diffs)
    return {"answers_judged_by_both": n, "criterion_verdict_agreement": round(same / total, 3) if total else None,
            "fully_correct_agreement": round(both_correct / n, 3) if n else None,
            "mean_abs_score_diff": round(sum(diffs) / n, 2) if n else None}


def private_store(paths: R.Paths) -> R.Paths:
    """A copy of the paths whose Brain store is arm C's own, so this run never rebuilds the weekly store."""
    import copy
    p = copy.copy(paths)
    base = paths.home / "armc-store"
    p.store, p.cache, p.drafts, p.stamp = base / "store", base / "cache", base / "drafts", base / "store-stamp.json"
    return p


def score_rows(qs: list[dict], arms, judges, answers: dict, judged: dict, meter: dict) -> tuple[list[dict], dict]:
    """Scores-only rows (id, category, per arm and judge) and the per-arm summary."""
    rows = []
    for q in qs:
        row = {"id": q["id"], "category": q["category"]}
        for arm in arms:
            a = answers.get((q["id"], arm)) or {}
            row[arm] = {"cost_usd": a.get("cost_usd"), "seconds": a.get("seconds"), "error": a.get("error"),
                        "answered": bool(a.get("text"))}
            for j in judges:
                v = (judged.get((q["id"], arm)) or {}).get(j) or {}
                row[arm][j] = {"score": v.get("score"), "correct": v.get("correct"), "cost_usd": v.get("cost_usd"),
                               "tokens": (v.get("input_tokens") or 0) + (v.get("output_tokens") or 0) if j == "codex" else None,
                               "error": v.get("error") if v.get("judgement") is None else None}
        rows.append(row)

    def arm_summary(arm):
        out = {}
        for j in judges:
            sc = [r[arm][j]["score"] for r in rows if r[arm][j]["score"] is not None]
            out[j] = {"mean_score": round(sum(sc) / len(sc), 2) if sc else None,
                      "correct": sum(1 for r in rows if r[arm][j]["correct"]), "scored": len(sc)}
        out["answer_cost_usd"] = round(sum(r[arm]["cost_usd"] or 0 for r in rows), 4)
        if arm == "C" and meter.get("C"):
            out["answer_cost_usd"] = meter["C"].get("answer_cost_usd")
        return out

    return rows, {arm: arm_summary(arm) for arm in arms}


# ----- Track 3 run with three arms ------------------------------------------------------------
def run(paths: R.Paths, keystore, programme: str | None = None, limit: int = 3, max_docs: int | None = None,
        include_org: bool = False, model: str = "sonnet", judge_model: str = "sonnet", codex_model: str | None = None,
        build_backend: str = "claude", build_model: str | None = None, arms=("A", "B", "C"), judges=("claude", "codex"),
        answer_budget: float = 2.0, judge_budget: float = 0.5, verify: bool = True, subject_agent: bool = True,
        reuse_graph: bool = False, dry_run: bool = False, backend=None, pipeline_cls=Pipeline, codex_backend=None,
        repo_summary: bool = False) -> dict:
    bundle = R.open_bundle(paths, keystore)
    if corpus_hash := R.corpus_mod.corpus_hash(paths.corpus):
        if corpus_hash != bundle["corpus_sha256"]:
            raise SystemExit("The corpus on disk does not match the held-out bundle.")
    progs = programmes(paths.corpus)
    if programme:
        chosen = [programme]
        qs = questions_for(bundle["questions"], programme, progs, limit)
    else:
        chosen = None  # full run: every programme and the organisation transcript
        qs = bundle["questions"][:limit] if limit else bundle["questions"]
        include_org = True
    plan = {"questions": len(qs), "categories": R.questions_mod.category_counts(qs), "arms": list(arms),
            "judges": list(judges), "programmes": chosen or "all", "max_docs_per_transcript": max_docs,
            "answer_model": model, "build": {"backend": build_backend, "model": build_model or model,
                                             "verify": verify, "subject_agent": subject_agent}}
    if dry_run:
        return {**plan, "dry_run": True}
    stamp = "armc-" + dt.datetime.now().strftime("%Y-%m-%d-%H%M")
    run_dir = paths.runs / stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    backend = backend or R.ClaudeCLI()
    answers: dict = {}
    probes = {}
    meter: dict = {}
    if "A" in arms or "B" in arms:
        paths = private_store(paths)
        meter["store"] = R.build_store(paths)
        if "B" in arms:
            shutil.copytree(paths.corpus, run_dir / "arm-b", dirs_exist_ok=True)
        for arm in [a for a in arms if a in ("A", "B")]:
            res = R.answer(backend, arm, None, paths, run_dir, model, 0.5)
            problem = R.guard(arm, res) or (f"probe failed: {res.get('error')}" if res.get("error") else None)
            if problem:
                raise SystemExit(f"Tool guard failed on the arm {arm} probe: {problem}.")
            probes[arm] = res.get("cost_usd")

        def do(task):
            q, arm = task
            res = R.answer(backend, arm, q, paths, run_dir, model, answer_budget)
            return q["id"], arm, res, R.guard(arm, res)

        with ThreadPoolExecutor(max_workers=4) as ex:
            for qid, arm, res, problem in ex.map(do, [(q, a) for q in qs for a in arms if a in ("A", "B")]):
                if problem:
                    raise SystemExit(f"Tool guard failed on {qid} arm {arm}: {problem}.")
                answers[(qid, arm)] = res
    if "C" in arms:
        tdir = run_dir / "transcripts"
        index = corpus_transcripts(paths.corpus, tdir, only=chosen, include_org=include_org, max_docs=max_docs)
        answer_be = clis.make("claude", model, cwd=run_dir / "cli-cwd")
        build_be = clis.make(build_backend, build_model or model, cwd=run_dir / "cli-cwd")
        t = time.time()
        with pipeline_cls(run_dir, answer_be, build_be) as pl:
            builds = {}
            ing = pl.ingest(tdir, SCOPE, sorted(index, key=int)) if not reuse_graph else {"ok": True, "reused": True}
            if not ing.get("ok"):
                raise SystemExit(f"arm C ingest failed: {ing.get('error')}")
            if not reuse_graph:
                for cid in sorted(index, key=int):
                    builds[cid] = pl.build(SCOPE, cid, verify=verify, subject_agent=subject_agent)
            items = [{"key": q["id"], "question": R.COMMON.format(access=ACCESS_C, question=q["question"])} for q in qs]
            res = pl.answer(items, SCOPE)
            for qid, v in (res.get("answers") or {}).items():
                answers[(qid, "C")] = v
            led = pl.shim.ledger.snapshot()
        meter["C"] = {"transcripts": index, "ingest": ing, "builds": builds, "ledger": {p: _meter(led, p) for p in led},
                      "build_cost_usd": round(sum((led.get(p) or {}).get("cost_usd", 0) for p in ("ingest", "build")), 4),
                      "answer_cost_usd": (led.get("answer") or {}).get("cost_usd"), "seconds": round(time.time() - t),
                      # A build whose model calls failed (for example a usage limit) may still write a partial graph.
                      "graph_valid": reuse_graph or ((led.get("build") or {}).get("errors", 0) == 0
                                                     and all(b.get("ok") for b in builds.values()))}
    # Blind judging by both judges, random labels, random order.
    labels, jtasks = {}, []
    for q in qs:
        for arm in arms:
            label = secrets.token_hex(3).upper()
            labels[label] = {"question": q["id"], "arm": arm}
            jtasks.append((q, arm, label))
    random.SystemRandom().shuffle(jtasks)
    codex_be = codex_backend or clis.make("codex", codex_model, cwd=run_dir / "codex-empty")
    judged: dict = {}

    def do_judge(task):
        q, arm, label = task
        text = (answers.get((q["id"], arm)) or {}).get("text", "")
        out = {}
        if "claude" in judges:
            out["claude"] = judge_claude(backend, q, text, label, run_dir, judge_model, judge_budget)
        if "codex" in judges:
            out["codex"] = judge_codex(codex_be, q, text, label)
        return q["id"], arm, out

    with ThreadPoolExecutor(max_workers=4) as ex:
        for qid, arm, out in ex.map(do_judge, jtasks):
            judged[(qid, arm)] = out
    rows, summary = score_rows(qs, arms, judges, answers, judged, meter)

    result = {"stamp": stamp, "limited": True if programme or limit else False, "plan": plan,
              "corpus_sha256": bundle["corpus_sha256"], "summary": summary,
              "judge_agreement": agreement([(judged[k].get("claude") or {}, judged[k].get("codex") or {}) for k in judged])
              if len(judges) == 2 else None,
              "judge_cost_usd": {"claude": round(sum((v.get("claude") or {}).get("cost_usd") or 0 for v in judged.values()), 4),
                                 "codex_tokens": sum(((v.get("codex") or {}).get("input_tokens") or 0)
                                                     + ((v.get("codex") or {}).get("output_tokens") or 0) for v in judged.values())},
              "probe_cost_usd": round(sum(v or 0 for v in probes.values()), 4), "meter": meter,
              "wall_seconds": round(time.time() - t0), "rows": rows}
    key = keystore.get()
    details = {"labels": labels, "answers": {f"{k[0]}:{k[1]}": v for k, v in answers.items()},
               "judgements": {f"{k[0]}:{k[1]}": v for k, v in judged.items()}}
    (run_dir / "details.enc").write_bytes(crypto.seal(json.dumps(details).encode(), key))
    shutil.rmtree(run_dir / "arm-b", ignore_errors=True)
    paths.results.mkdir(parents=True, exist_ok=True)
    (paths.results / f"{stamp}.json").write_text(json.dumps(result, indent=2))
    if repo_summary:
        out = R.REPO_ROOT / "docs" / "evaluation" / "benchmark" / f"results-{stamp}.md"
        out.write_text(summary_markdown(result))
        result["repo_summary"] = str(out)
    return result


def summary_markdown(res: dict) -> str:
    names = {"A": "Brain", "B": "plain files", "C": "Auto Ontology pipeline"}
    out = [f"# Three-arm result {res['stamp']}", "", "Scores and categories only; questions and answers stay encrypted.", "",
           f"- Questions: {res['plan']['questions']}, programmes: {res['plan']['programmes']}.", ""]
    for arm, s in res["summary"].items():
        js = ", ".join(f"{j} judge {v['mean_score']} ({v['correct']} fully correct)" for j, v in s.items() if isinstance(v, dict))
        out.append(f"- {names[arm]}: {js}.")
    out += ["", f"- Judge agreement: {res.get('judge_agreement')}.", f"- Wall time: {res['wall_seconds']} s.", ""]
    return "\n".join(out)
