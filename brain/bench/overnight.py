"""`python3 -m brain.bench overnight`: the full Track 3 three-arm run and full BEAM, unattended and resumable.

Stages, in order (a finished stage is skipped on restart):

1. store: build arm C's private copy of the Brain benchmark store (armc-store) if its
   corpus or code stamp is stale, otherwise reuse it.
2. graph: arm C's full graph over the whole corpus: one transcript per programme plus
   the organisation transcript, ingested once and built one transcript at a time.
3. track3: all 100 held-out questions for arms A (Brain), B (plain files) and C (Auto
   Ontology, answering from the graph of stage 2), each answer judged blind by the
   Claude and the Codex judge.
4. beam: BEAM 100K in full (20 conversations, 400 questions) for arm A and arm C, arm C
   built with NVIDIA's protocol (verify and subject agent on), every nugget judged by
   both judges, with and without the question.

Resuming: every finished item (transcript build, answer, judgement) is written as its
own sealed checkpoint under ~/.brain-benchmark/runs/<name>/state/, so a restart redoes
only unfinished items. An item that failed because a usage limit could not be waited
out is never checkpointed. A restart resumes the latest unfinished `*-overnight` run.

Usage limits: every CLI call goes through clis.GATE, which waits for the limit to reset,
at most 12 hours in total over all sessions of a run (`--limit-cap-hours`; raising it on
a restart allows more). When the cap is spent the run stops cleanly with status
"paused"; start it again later (with a higher cap if needed) to continue.

Leaks: progress, logs and summaries hold counts, ids, scores, costs and times only.
Questions, answers and the label key stay inside sealed files. Runs use working
directories under ~/.brain-benchmark/ with session persistence off.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import random
import secrets
import shutil
import subprocess
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import REPO_ROOT, arm_c, beam, clis, crypto
from . import runner as R

STAGES = ("store", "graph", "track3", "beam")
ARMS_T3 = ("A", "B", "C")
ARMS_BEAM = ("A", "C")
JUDGES = ("claude", "codex")


class Paused(Exception):
    """The usage-limit wait cap is spent; stop cleanly and resume later."""


class Aborted(Exception):
    """A guard failed (wrong tool set, corpus mismatch); a restart would fail the same way."""


# ----- sealed checkpoints and plaintext progress ---------------------------------------------
class Checkpoints:
    """One sealed file per finished item. File names are hashes, never question text."""

    def __init__(self, root: Path, key: bytes):
        self.root, self.key = Path(root), key
        self.lock = threading.Lock()
        self._cache: dict[str, dict] = {}

    def _path(self, kind: str, key: str) -> Path:
        return self.root / kind / (hashlib.sha256(f"{kind}\0{key}".encode()).hexdigest()[:32] + ".enc")

    def all(self, kind: str) -> dict:
        if kind not in self._cache:
            out = {}
            d = self.root / kind
            for p in sorted(d.glob("*.enc")) if d.exists() else []:
                item = json.loads(crypto.unseal(p.read_bytes(), self.key))
                out[item["key"]] = item["value"]
            self._cache[kind] = out
        return self._cache[kind]

    def get(self, kind: str, key: str):
        return self.all(kind).get(key)

    def put(self, kind: str, key: str, value) -> None:
        blob = crypto.seal(json.dumps({"key": key, "value": value}).encode(), self.key)
        with self.lock:
            p = self._path(kind, key)
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".tmp")
            tmp.write_bytes(blob)
            os.chmod(tmp, 0o600)
            tmp.replace(p)
            self.all(kind)[key] = value


class Progress:
    """results/<name>/progress.json (stage status, counts, costs, waits) and run.log. Never any text."""

    def __init__(self, out: Path):
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.file = self.out / "progress.json"
        self.lock = threading.Lock()
        self.data = json.loads(self.file.read_text()) if self.file.exists() else {"stages": {}, "sessions": []}

    def save(self) -> None:
        with self.lock:
            self.data["updated"] = dt.datetime.now().isoformat(timespec="seconds")
            tmp = self.file.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, indent=2))
            tmp.replace(self.file)

    def stage(self, name: str) -> dict:
        return self.data["stages"].setdefault(name, {"status": "pending"})

    def log(self, msg: str) -> None:
        line = f"{dt.datetime.now().isoformat(timespec='seconds')} {msg}"
        with self.lock, open(self.out / "run.log", "a") as fh:
            fh.write(line + "\n")
        print(line, file=sys.stderr, flush=True)

    def add_ledger(self, stage: str, ledger: dict) -> None:
        """Accumulate a shim ledger (calls, errors, seconds, cost, tokens per phase) across sessions."""
        acc = self.stage(stage).setdefault("ledger", {})
        for phase, d in ledger.items():
            a = acc.setdefault(phase, {})
            for k, v in d.items():
                if isinstance(v, (int, float)):
                    a[k] = round((a.get(k) or 0) + v, 4)


def _check_paused() -> None:
    if clis.GATE.exhausted:
        raise Paused("usage-limit wait cap reached")


ATTEMPTS = 3  # a failed answer (timeout, crash, unknown error) is asked again; after this many tries it is kept as failed


def _final(res: dict) -> bool:
    """An answer worth keeping: it has text and no error, or it hit its own spending cap (asking again would too)."""
    err = res.get("error")
    return (not err and bool(res.get("text"))) or bool(err and "budget" in str(err))


def _answer_cli(call, guard_arm: str, label: str, prog) -> dict:
    """Ask through the Claude CLI up to ATTEMPTS times. The tool guard applies to every call that ran."""
    for attempt in range(ATTEMPTS):
        res = call()
        if res.get("error") == "usage_limit":  # before the guard: a refused call reports no tools
            raise Paused("usage-limit wait cap reached")
        if not res.get("error"):
            problem = R.guard(guard_arm, res)
            if problem:
                raise Aborted(f"tool guard failed on {label}: {problem}")
        if _final(res):
            break
        prog.log(f"{label}: attempt {attempt + 1} failed ({str(res.get('error'))[:60]})")
    return res


def _answer_c(pl, items: list[dict], scope: str, put, label: str, prog, chunk: int = 4) -> None:
    """Arm C answers through their agent, a few per worker call; failed ones are asked again, up to ATTEMPTS times."""
    pending = list(items)
    for attempt in range(ATTEMPTS):
        last, retry = attempt == ATTEMPTS - 1, []
        for i in range(0, len(pending), chunk):
            part = pending[i:i + chunk]
            before = (pl.shim.ledger.snapshot().get("answer") or {}).get("cost_usd", 0)
            res = pl.answer(part, scope)
            _check_paused()
            cost = round(((pl.shim.ledger.snapshot().get("answer") or {}).get("cost_usd", 0) - before) / len(part), 4)
            for it in part:
                a = (res.get("answers") or {}).get(it["key"]) or {"text": "", "error": res.get("error") or "no answer"}
                a = {**a, "cost_usd": cost}
                if _final(a) or last:
                    put(it["key"], a)
                else:
                    retry.append(it)
        prog.log(f"{label}: arm C answered {len(pending) - len(retry)} of {len(pending)}")
        if not retry:
            return
        pending = retry


# ----- configuration -------------------------------------------------------------------------
class Config:
    def __init__(self, model="sonnet", judge_model="sonnet", codex_model=None, build_backend="claude", build_model=None,
                 embeddings="fastembed", workers=4, beam_build_workers=3, answer_budget=2.0, judge_budget=0.5,
                 beam_answer_budget=1.0, judge_workers=6, limit_cap_hours=12.0, repo_summary=True, stages=None):
        self.model, self.judge_model, self.codex_model = model, judge_model, codex_model
        self.build_backend, self.build_model = build_backend, build_model or model
        self.embeddings, self.workers, self.beam_build_workers = embeddings, workers, beam_build_workers
        self.answer_budget, self.judge_budget, self.beam_answer_budget = answer_budget, judge_budget, beam_answer_budget
        self.judge_workers, self.limit_cap_hours, self.repo_summary = judge_workers, limit_cap_hours, repo_summary
        # Stages to run this session; the rest stay pending for a later run with the same --name.
        self.stages = tuple(stages or STAGES)
        unknown = set(self.stages) - set(STAGES)
        if unknown:
            raise SystemExit(f"unknown stages {sorted(unknown)}; choose from {list(STAGES)}")

    def public(self) -> dict:
        return {k: v for k, v in vars(self).items()}


def latest_unfinished(results: Path) -> Path | None:
    for d in sorted(results.glob("*-overnight"), reverse=True):
        p = d / "progress.json"
        if p.exists() and json.loads(p.read_text()).get("status") != "finished":
            return d
    return None


def run_name(paths: R.Paths, fresh: bool = False, name: str | None = None) -> str:
    if name:
        return name
    if not fresh and paths.results.exists():
        d = latest_unfinished(paths.results)
        if d:
            return d.name
    base = dt.date.today().isoformat() + "-overnight"
    n, out = 2, base
    while (paths.results / out).exists():
        out, n = f"{base}-{n}", n + 1
    return out


class Context:
    def __init__(self, paths: R.Paths, bpaths: beam.BeamPaths, key: bytes, name: str, cfg: Config, backend=None,
                 codex_backend=None, judge_backends=None, pipeline_cls=None, embedder_factory=None):
        self.paths, self.bpaths, self.key, self.name, self.cfg = paths, bpaths, key, name, cfg
        self.ks = crypto.MemoryKeyStore(key)  # read once: a Keychain locked hours later cannot stop the run
        self.run_dir = paths.runs / name
        self.out = paths.results / name
        self.ck = Checkpoints(self.run_dir / "state", key)
        self.progress = Progress(self.out)
        self.backend = backend or R.ClaudeCLI()
        self.codex_backend = codex_backend
        self.judge_backends = judge_backends or {}
        self.pipeline_cls = pipeline_cls or arm_c.Pipeline
        self.embedder_factory = embedder_factory or (lambda: arm_c.make_embedder(cfg.embeddings))
        self.store_paths = arm_c.private_store(paths)

    def codex(self, cwd: Path):
        return self.codex_backend or clis.make("codex", self.cfg.codex_model, cwd=cwd)

    def judge_backend(self, name: str, cwd: Path):
        if name in self.judge_backends:
            return self.judge_backends[name]
        model = self.cfg.judge_model if name == "claude" else self.cfg.codex_model
        return clis.make(name, model, cwd=cwd)

    def pipeline(self, run_dir: Path, slots: int = 4):
        answer_be = clis.make("claude", self.cfg.model, cwd=run_dir / "cli-cwd")
        build_be = clis.make(self.cfg.build_backend, self.cfg.build_model, cwd=run_dir / "cli-cwd")
        if self.pipeline_cls is arm_c.Pipeline:
            return arm_c.Pipeline(run_dir, answer_be, build_be, slots=slots, embedder=self.embedder_factory())
        return self.pipeline_cls(run_dir, answer_be, build_be)


# ----- stage 1: store --------------------------------------------------------------------------
def stage_store(ctx: Context) -> dict:
    info = R.build_store(ctx.store_paths)
    ctx.progress.log(f"store: {'reused' if info.get('reused') else 'built'}")
    emb = embed_arm_a(ctx.store_paths)
    ctx.progress.log(f"store: arm A embeddings {emb.get('embedded', 0)} new, {emb.get('total', 0)} total ({emb.get('engine')})")
    return {"reused": info.get("reused"), "seconds": info.get("seconds"), "arm_a_embeddings": emb}


def embed_arm_a(store_paths: R.Paths) -> dict:
    """Give the Brain arm the same neural embeddings arm C gets (bge-small via fastembed),
    so the comparison is fair. Incremental: unchanged items are not re-embedded."""
    from .. import engine, semantic
    from ..service import Brain

    brain = Brain(store_paths.store, store_paths.cache, writer_id="laptop-local", drafts_path=store_paths.drafts)
    res = engine.select(brain).semantic_index(semantic.get_backend("fastembed"))
    return {k: res.get(k) for k in ("embedded", "total", "engine", "backend") if k in res}


# ----- stage 2: arm C graph over the whole corpus -----------------------------------------------
def stage_graph(ctx: Context) -> dict:
    run_dir = ctx.run_dir / "track3"
    tdir = run_dir / "transcripts"
    index = arm_c.corpus_transcripts(ctx.paths.corpus, tdir, include_org=True)
    cids = sorted(index, key=int)
    st = ctx.progress.stage("graph")
    st.update(transcripts=len(cids), documents=sum(v["documents"] for v in index.values()),
              characters=sum(v["chars"] for v in index.values()))
    with ctx.pipeline(run_dir) as pl:
        try:
            if not ctx.ck.get("graph", "ingest"):
                # A fresh ingest resets the scope's vectors, so earlier builds no longer count.
                for cid in cids:
                    if ctx.ck.get("graph", f"build:{cid}"):
                        ctx.ck.put("graph", f"build:{cid}", None)
                ing = pl.ingest(tdir, arm_c.SCOPE, cids)
                _check_paused()
                if not ing.get("ok"):
                    raise RuntimeError(f"arm C ingest failed: {ing.get('error')}")
                ctx.ck.put("graph", "ingest", {"turns": ing.get("turns"), "seconds": ing.get("seconds")})
                ctx.progress.log(f"graph: ingested {ing.get('turns')} turns")
            for cid in [c for c in cids if not ctx.ck.get("graph", f"build:{c}")] * 2:  # a failed build gets one more try
                if ctx.ck.get("graph", f"build:{cid}"):
                    continue
                ctx.progress.log(f"graph: building transcript {cid} of {len(cids)}")
                before = (pl.shim.ledger.snapshot().get("build") or {}).get("errors", 0)
                res = pl.build(arm_c.SCOPE, cid, verify=True, subject_agent=True)
                _check_paused()
                errors = (pl.shim.ledger.snapshot().get("build") or {}).get("errors", 0) - before
                if res.get("ok"):
                    ctx.ck.put("graph", f"build:{cid}", {**{k: v for k, v in res.items() if k != "ok"}, "call_errors": errors})
                    st["builds_done"] = sum(1 for c in cids if ctx.ck.get("graph", f"build:{c}"))
                    ctx.progress.save()
                    ctx.progress.log(f"graph: transcript {cid} built ({res.get('statements')} statements, {errors} call errors)")
                else:
                    ctx.progress.log(f"graph: transcript {cid} failed ({str(res.get('error'))[:120]})")
        finally:
            ctx.progress.add_ledger("graph", pl.shim.ledger.snapshot())
    builds = {cid: ctx.ck.get("graph", f"build:{cid}") for cid in cids}
    failed = [cid for cid, b in builds.items() if not b]
    call_errors = sum((b or {}).get("call_errors", 0) for b in builds.values())
    if failed:
        # Carry on, so arms A and B still get their night; arm C's scores are then flagged as from a partial graph.
        ctx.progress.log(f"graph: transcripts {failed} failed twice; continuing with a partial graph (flagged invalid)")
    return {"transcripts": len(cids), "statements": sum((b or {}).get("statements") or 0 for b in builds.values()),
            "call_errors": call_errors, "failed_transcripts": failed, "graph_valid": call_errors == 0 and not failed}


# ----- stage 3: Track 3, three arms, two judges --------------------------------------------------
def _pool(workers: int, fn, items) -> None:
    """Run fn over items in threads; the first exception (Paused, Aborted) stops the rest."""
    stop = threading.Event()

    def guarded(item):
        if stop.is_set() or clis.GATE.exhausted:
            return
        try:
            fn(item)
        except BaseException:
            stop.set()
            raise

    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futures = [ex.submit(guarded, i) for i in items]
        errors = [f.exception() for f in futures if f.exception() is not None]
    for e in errors:
        if isinstance(e, (Paused, Aborted)):
            raise e
    if errors:
        raise errors[0]
    _check_paused()


def stage_track3(ctx: Context) -> dict:
    cfg, ck, prog = ctx.cfg, ctx.ck, ctx.progress
    bundle = R.open_bundle(ctx.paths, ctx.ks)
    if R.corpus_mod.corpus_hash(ctx.paths.corpus) != bundle["corpus_sha256"]:
        raise Aborted("the corpus on disk does not match the held-out bundle")
    qs = bundle["questions"]
    run_dir = ctx.run_dir / "track3"
    sp = ctx.store_paths
    st = prog.stage("track3")
    st["questions"] = len(qs)

    # Arms A and B: one probe each per session (tool guard), then every unanswered question.
    todo = [(q, a) for q in qs for a in ("A", "B") if ck.get("t3-answer", f"{q['id']}:{a}") is None]
    if todo:
        shutil.copytree(ctx.paths.corpus, run_dir / "arm-b", dirs_exist_ok=True)
        for arm in ("A", "B"):
            res = R.answer(ctx.backend, arm, None, sp, run_dir, cfg.model, 0.5)
            problem = R.guard(arm, res) or (f"probe failed: {res.get('error')}" if res.get("error") else None)
            if problem:
                _check_paused()
                raise Aborted(f"tool guard failed on the arm {arm} probe: {problem}")

        def answer_ab(task):
            q, arm = task
            res = _answer_cli(lambda: R.answer(ctx.backend, arm, q, sp, run_dir, cfg.model, cfg.answer_budget), arm,
                              f"track3 {q['id']} arm {arm}", prog)
            ck.put("t3-answer", f"{q['id']}:{arm}", res)
            prog.log(f"track3: answered {q['id']} arm {arm} ({res.get('seconds')} s, error={res.get('error')})")

        prog.log(f"track3: {len(todo)} arm A and B answers to go")
        _pool(cfg.workers, answer_ab, todo)
        shutil.rmtree(run_dir / "arm-b", ignore_errors=True)

    # Arm C: their agent, from the graph built in stage 2, a few questions per worker call.
    todo_c = [q for q in qs if ck.get("t3-answer", f"{q['id']}:C") is None]
    if todo_c:
        prog.log(f"track3: {len(todo_c)} arm C answers to go")
        with ctx.pipeline(run_dir) as pl:
            try:
                items = [{"key": q["id"], "question": R.COMMON.format(access=arm_c.ACCESS_C, question=q["question"])}
                         for q in todo_c]
                _answer_c(pl, items, arm_c.SCOPE, lambda k, a: ck.put("t3-answer", f"{k}:C", a), "track3", prog)
            finally:
                prog.add_ledger("track3", pl.shim.ledger.snapshot())

    # Judges: every answer of every arm, blind, under a random label, in random order.
    answers = {tuple(k.rsplit(":", 1)): v for k, v in ck.all("t3-answer").items()}
    codex_be = ctx.codex(run_dir / "codex-empty")
    jtasks = []
    for q in qs:
        for arm in ARMS_T3:
            label = ck.get("t3-label", f"{q['id']}:{arm}")
            if label is None:
                label = secrets.token_hex(3).upper()
                ck.put("t3-label", f"{q['id']}:{arm}", label)
            for j in JUDGES:
                if ck.get("t3-judge", f"{q['id']}:{arm}:{j}") is None:
                    jtasks.append((q, arm, label, j))
    random.SystemRandom().shuffle(jtasks)
    unscored = {"n": 0}

    def judge_one(task):
        q, arm, label, j = task
        text = (answers.get((q["id"], arm)) or {}).get("text", "")
        for _attempt in range(2):
            if j == "claude":
                v = arm_c.judge_claude(ctx.backend, q, text, label, run_dir, cfg.judge_model, cfg.judge_budget)
            else:
                v = arm_c.judge_codex(codex_be, q, text, label)
            if v.get("error") == "usage_limit":
                raise Paused("usage-limit wait cap reached")
            if v.get("judgement") is not None:
                ck.put("t3-judge", f"{q['id']}:{arm}:{j}", v)
                return
        unscored["n"] += 1  # not checkpointed: a restart tries it again
        prog.log(f"track3: judge {j} could not score {q['id']} arm {arm} ({v.get('error')})")

    if jtasks:
        prog.log(f"track3: {len(jtasks)} judgements to go")
        _pool(cfg.workers, judge_one, jtasks)

    judged: dict = {}
    for k, v in ck.all("t3-judge").items():
        qid, arm, j = k.split(":")
        judged.setdefault((qid, arm), {})[j] = v
    led = st.get("ledger") or {}
    meter = {"C": {"answer_cost_usd": (led.get("answer") or {}).get("cost_usd")}}
    rows, summary = arm_c.score_rows(qs, ARMS_T3, JUDGES, answers, judged, meter)
    graph = ctx.progress.stage("graph")
    result = {"name": ctx.name, "benchmark": "track3-three-arm", "questions": len(qs),
              "categories": R.questions_mod.category_counts(qs), "corpus_sha256": bundle["corpus_sha256"],
              "bundle_created": bundle["created"], "config": ctx.cfg.public(), "summary": summary,
              "judge_agreement": arm_c.agreement([(v.get("claude") or {}, v.get("codex") or {}) for v in judged.values()]),
              "judge_cost_usd": {"claude": round(sum((v.get("claude") or {}).get("cost_usd") or 0 for v in judged.values()), 4),
                                 "codex_tokens": sum(((v.get("codex") or {}).get("input_tokens") or 0)
                                                     + ((v.get("codex") or {}).get("output_tokens") or 0) for v in judged.values())},
              "unscored": unscored["n"] + sum(1 for r in rows for a in ARMS_T3 for j in JUDGES if r[a][j]["score"] is None),
              "arm_c_graph": {k: graph.get(k) for k in ("transcripts", "statements", "call_errors", "graph_valid", "ledger")},
              "arm_c_answer_ledger": led, "rows": rows}
    details = {"answers": {f"{k[0]}:{k[1]}": v for k, v in answers.items()},
               "judgements": {f"{k[0]}:{k[1]}": v for k, v in judged.items()},
               "labels": {v: k for k, v in ck.all("t3-label").items()}}
    (ctx.run_dir / "track3-details.enc").write_bytes(crypto.seal(json.dumps(details).encode(), ctx.key))
    (ctx.out / "track3.json").write_text(json.dumps(result, indent=2))
    return {"questions": len(qs), "unscored": result["unscored"],
            "mean_scores": {a: {j: summary[a][j]["mean_score"] for j in JUDGES} for a in ARMS_T3}}


# ----- stage 4: BEAM, arms A and C, two judges -------------------------------------------------------
def stage_beam(ctx: Context) -> dict:
    cfg, ck, prog, bp = ctx.cfg, ctx.ck, ctx.progress, ctx.bpaths
    qs = beam.select(beam.load_questions(bp), None, None, None)
    cids = sorted({q["conversation_id"] for q in qs}, key=int)
    run_dir = ctx.run_dir / "beam"
    st = prog.stage("beam")
    st.update(conversations=len(cids), questions=len(qs), nuggets=sum(len(q["rubric"]) for q in qs))

    # Arm A: one Brain store per conversation, then every unanswered question.
    for cid in cids:
        beam.build_brain_store(bp, cid)
    todo_a = [q for q in qs if ck.get("beam-answer", f"A|{beam.key_of(q)}") is None]
    if todo_a:
        prog.log(f"beam: {len(todo_a)} arm A answers to go")

        def answer_a(q):
            res = _answer_cli(lambda: beam.answer_arm_a(ctx.backend, bp, q, run_dir, cfg.model, cfg.beam_answer_budget),
                              "A", f"beam arm A {beam.key_of(q)}", prog)
            ck.put("beam-answer", f"A|{beam.key_of(q)}", {k: res.get(k) for k in ("text", "error", "turns", "cost_usd", "seconds")})

        _pool(cfg.workers, answer_a, todo_a)
        prog.log("beam: arm A answered")

    # Arm C: per conversation, their harness: ingest, graph (verify and subject agent on), agent answers.
    def ingest_c(pl, cid):
        if ck.get("beam-graph", f"ingest:{cid}"):
            return
        ck.put("beam-graph", f"build:{cid}", None)  # a fresh ingest resets the scope, so any old build no longer counts
        ing = pl.ingest(bp.data, f"beam_{bp.scale}_{cid}", [cid])
        _check_paused()
        if ing.get("ok"):
            ck.put("beam-graph", f"ingest:{cid}", {"turns": ing.get("turns")})
        else:
            prog.log(f"beam: conversation {cid} ingest failed ({str(ing.get('error'))[:120]})")

    def build_c(pl, cid):
        scope = f"beam_{bp.scale}_{cid}"
        if ck.get("beam-graph", f"ingest:{cid}") and not ck.get("beam-graph", f"build:{cid}"):
            prog.log(f"beam: building conversation {cid}")
            res = pl.build(scope, cid, verify=True, subject_agent=True)
            _check_paused()
            if res.get("ok"):
                ck.put("beam-graph", f"build:{cid}", {k: v for k, v in res.items() if k != "ok"})
                st["graphs_done"] = sum(1 for c in cids if ck.get("beam-graph", f"build:{c}"))
                prog.save()
                prog.log(f"beam: conversation {cid} built ({res.get('statements')} statements)")
            else:
                prog.log(f"beam: conversation {cid} build failed ({str(res.get('error'))[:120]})")

    todo_c = [q for q in qs if ck.get("beam-answer", f"C|{beam.key_of(q)}") is None]
    need_graph = [c for c in cids if not ck.get("beam-graph", f"build:{c}")]
    if need_graph or todo_c:
        workers = max(1, cfg.beam_build_workers)
        with ctx.pipeline(run_dir, slots=4 * workers) as pl:
            try:
                if need_graph:
                    prog.log(f"beam: {len(need_graph)} arm C graphs to build, {workers} at a time")
                    # Ingest one conversation at a time (each resets only its own scope), then build in parallel.
                    for cid in need_graph:
                        ingest_c(pl, cid)
                    st.setdefault("graphs_done", sum(1 for c in cids if ck.get("beam-graph", f"build:{c}")))
                    _pool(workers, lambda c: build_c(pl, c), need_graph)
                    again = [c for c in need_graph if not ck.get("beam-graph", f"build:{c}")]
                    for cid in again:  # one more try, one at a time
                        ingest_c(pl, cid)
                        build_c(pl, cid)
                failed = [c for c in cids if not ck.get("beam-graph", f"build:{c}")]
                st["failed_graphs"] = failed
                if failed:
                    prog.log(f"beam: graphs for conversations {failed} failed twice; their arm C answers come from no graph")
                for cid in cids:
                    items = [{"key": beam.key_of(q), "question": q["question"]} for q in todo_c if q["conversation_id"] == cid]
                    if not items:
                        continue
                    _answer_c(pl, items, f"beam_{bp.scale}_{cid}", lambda k, a: ck.put("beam-answer", f"C|{k}", a),
                              f"beam conversation {cid}", prog, chunk=10)
            finally:
                prog.add_ledger("beam", pl.shim.ledger.snapshot())

    # Judges: every nugget, both passes, both judges, in parallel threads.
    answers = ck.all("beam-answer")
    tasks = [(arm, q, j) for arm in ARMS_BEAM for q in qs for j in JUDGES
             if ck.get("beam-judge", f"{arm}|{beam.key_of(q)}|{j}") is None]
    unscored = {"n": 0}

    def judge_one(task):
        arm, q, j = task
        ask = beam.Asker(ctx.judge_backend(j, run_dir / f"judge-{j}"))
        text = (answers.get(f"{arm}|{beam.key_of(q)}") or {}).get("text") or ""
        try:
            row = beam.score_question(q, text, ask, with_question_pass=True)
        except (beam.JudgeError, ValueError) as exc:
            _check_paused()
            unscored["n"] += 1  # not checkpointed: a restart tries it again
            prog.log(f"beam: judge {j} could not score {arm}|{beam.key_of(q)} ({type(exc).__name__})")
            return
        ck.put("beam-judge", f"{arm}|{beam.key_of(q)}|{j}",
               {**row, "meter": {"calls": ask.calls, "cost_usd": round(ask.cost, 4), "tokens": ask.tokens,
                                 "seconds": round(ask.seconds, 1)}})

    if tasks:
        prog.log(f"beam: {len(tasks)} question judgements to go")
        _pool(cfg.judge_workers, judge_one, tasks)

    scored, judge_meter = [], {j: {"calls": 0, "cost_usd": 0.0, "tokens": 0, "seconds": 0.0} for j in JUDGES}
    qmap = {beam.key_of(q): q for q in qs}
    for k, v in ck.all("beam-judge").items():
        arm, key, j = k.split("|")
        q = qmap[key]
        scored.append({"arm": arm, "judge": j, "conversation_id": q["conversation_id"], "ability": q["ability"],
                       "question_index": q["question_index"], **{x: v.get(x) for x in
                                                                 ("score", "verdicts", "score_with_question",
                                                                  "verdicts_with_question", "ordering")}})
        for m in ("calls", "cost_usd", "tokens", "seconds"):
            judge_meter[j][m] = round(judge_meter[j][m] + (v.get("meter") or {}).get(m, 0), 4)
    led = st.get("ledger") or {}
    builds = [ck.get("beam-graph", f"build:{c}") or {} for c in cids]
    result = {"name": ctx.name, "benchmark": "BEAM", "scale": bp.scale, "revision": beam.REVISION,
              "questions": len(qs), "conversations": len(cids), "config": ctx.cfg.public(),
              "summary": {arm: {j: beam.summarise(scored, arm, j) for j in JUDGES} for arm in ARMS_BEAM},
              "judge_agreement": {arm: beam.agreement([r for r in scored if r["arm"] == arm], JUDGES) for arm in ARMS_BEAM},
              "answer_cost_usd": {"A": round(sum((v.get("cost_usd") or 0) for k, v in answers.items() if k.startswith("A|")), 4),
                                  "C": (led.get("answer") or {}).get("cost_usd")},
              "arm_c_graph": {"built": sum(1 for b in builds if b), "statements": sum(b.get("statements") or 0 for b in builds),
                              "failed_conversations": st.get("failed_graphs") or [], "build_ledger": led.get("build"),
                              "graph_valid": (led.get("build") or {}).get("errors", 0) == 0 and all(builds)},
              "judge_meter": judge_meter, "unscored": unscored["n"],
              "unanswered": {arm: sum(1 for q in qs if not (answers.get(f"{arm}|{beam.key_of(q)}") or {}).get("text"))
                             for arm in ARMS_BEAM},
              "published_reference": beam.PUBLISHED, "comparable_with_published": False}
    (ctx.run_dir / "beam-details.enc").write_bytes(crypto.seal(json.dumps({"answers": answers, "scored": scored}).encode(), ctx.key))
    (ctx.out / "beam.json").write_text(json.dumps(result, indent=2))
    return {"questions": len(qs), "unscored": unscored["n"],
            "overall": {a: {j: result["summary"][a][j]["overall"] for j in JUDGES} for a in ARMS_BEAM}}


# ----- summaries ---------------------------------------------------------------------------------------
def summary_markdown(ctx: Context, t3: dict | None, bm: dict | None, progress: dict) -> str:
    names = {"A": "Brain", "B": "plain files", "C": "Auto Ontology pipeline"}
    out = [f"# Overnight benchmark {ctx.name}", "",
           "Generated by `python3 -m brain.bench overnight`. Scores, counts, costs and times only; questions, answers "
           "and keys stay encrypted outside the repository.", "",
           f"- Answer model: {ctx.cfg.model}. Arm C build: {ctx.cfg.build_backend} {ctx.cfg.build_model}, verify and subject "
           f"agent on. Judges: Claude CLI ({ctx.cfg.judge_model}) and Codex CLI.",
           f"- Arm C embeddings: {ctx.cfg.embeddings}. Arm A embeddings: "
           + (lambda e: f"{e.get('backend')}, {e.get('total')} items ({e.get('engine')})" if e else "none")(
               ((progress.get("stages") or {}).get("store") or {}).get("arm_a_embeddings")) + ".", ""]
    if t3:
        out += ["## Track 3, three arms", "", f"- Questions: {t3['questions']}. Unscored judgements: {t3['unscored']}."]
        for arm, s in t3["summary"].items():
            js = "; ".join(f"{j} judge {s[j]['mean_score']} out of 10, {s[j]['correct']} fully correct" for j in JUDGES)
            out.append(f"- {names[arm]}: {js}.")
        g = t3.get("arm_c_graph") or {}
        out += [f"- Judge agreement: {t3['judge_agreement']}.",
                f"- Arm C graph: {g.get('transcripts')} transcripts, {g.get('statements')} statements, "
                f"{g.get('call_errors')} failed build calls, valid: {g.get('graph_valid')}.", ""]
        out += ["By category, Claude judge mean score:", ""]
        cats = sorted({r["category"] for r in t3["rows"]})
        for c in cats:
            rs = [r for r in t3["rows"] if r["category"] == c]
            parts = []
            for arm in ARMS_T3:
                sc = [r[arm]["claude"]["score"] for r in rs if r[arm]["claude"]["score"] is not None]
                parts.append(f"{names[arm]} {round(sum(sc) / len(sc), 2) if sc else None}")
            out.append(f"- {c} ({len(rs)}): " + ", ".join(parts) + ".")
        out.append("")
    if bm:
        out += ["## BEAM 100K, arms A and C", "", f"- Questions: {bm['questions']} in {bm['conversations']} conversations. "
                f"Unscored: {bm['unscored']}. Unanswered: {bm['unanswered']}."]
        for arm, s in bm["summary"].items():
            js = "; ".join(f"{j} judge {s[j]['overall']} (paper metric {s[j]['overall_paper_metric']}, with question "
                           f"{s[j]['overall_with_question']})" for j in JUDGES)
            out.append(f"- {names[arm]}: {js}.")
        out += [f"- Judge agreement: {bm['judge_agreement']}.",
                f"- Not comparable with the published {beam.PUBLISHED['rag_best']} (RAG) and {beam.PUBLISHED['light_best']} "
                "(LIGHT): different judges (D-054).", ""]
    out += ["## Cost, time and usage limits", ""]
    for name in STAGES:
        s = progress["stages"].get(name) or {}
        led = s.get("ledger") or {}
        calls = sum((v.get("calls") or 0) for v in led.values())
        cost = round(sum((v.get("cost_usd") or 0) for v in led.values()), 2)
        out.append(f"- {name}: {s.get('status')}, {round((s.get('seconds') or 0) / 60)} minutes"
                   + (f", {calls} shim calls, ${cost}" if led else "") + ".")
    if t3:
        ac = {a: t3["summary"][a].get("answer_cost_usd") for a in ARMS_T3}
        out.append(f"- Track 3 answers: {ac}. Claude judge ${t3['judge_cost_usd']['claude']}, Codex judge "
                   f"{t3['judge_cost_usd']['codex_tokens']} tokens.")
    if bm:
        out.append(f"- BEAM answers: {bm['answer_cost_usd']}. Judges: {bm['judge_meter']}.")
    lw = progress.get("limit_waits") or {}
    out += [f"- Usage-limit waits: {lw.get('waits', 0)}, {round((lw.get('total_waited_seconds') or 0) / 60)} minutes in total.",
            f"- Wall time: {round((progress.get('wall_seconds') or 0) / 3600, 1)} hours over {len(progress.get('sessions', []))} session(s).", ""]
    return "\n".join(out)


# ----- driver --------------------------------------------------------------------------------------------
STAGE_FNS = {"store": stage_store, "graph": stage_graph, "track3": stage_track3, "beam": stage_beam}


def run(ctx: Context) -> dict:
    prog = ctx.progress
    # The cap covers the whole run: waits in earlier sessions count against it.
    spent = (prog.data.get("limit_waits") or {}).get("total_waited_seconds", 0)
    clis.GATE.configure(cap_seconds=max(0.0, ctx.cfg.limit_cap_hours * 3600 - spent), log_path=ctx.out / "usage-limits.jsonl")
    session = {"started": dt.datetime.now().isoformat(timespec="seconds"), "pid": os.getpid()}
    prog.data.setdefault("sessions", []).append(session)
    prog.data.update(name=ctx.name, status="running", config=ctx.cfg.public())
    prog.save()
    prog.log(f"overnight {ctx.name}: session {len(prog.data['sessions'])} started")
    t_session = time.time()
    status = "finished"
    try:
        for name in STAGES:
            st = prog.stage(name)
            if st.get("status") == "done" or name not in ctx.cfg.stages:
                continue
            st["status"] = "running"
            prog.save()
            prog.log(f"stage {name}: started")
            t0 = time.time()
            try:
                st.update(STAGE_FNS[name](ctx))
                st["status"] = "done"
                prog.log(f"stage {name}: done")
            finally:
                st["seconds"] = round((st.get("seconds") or 0) + time.time() - t0)
                if st["status"] != "done":
                    st["status"] = "interrupted"
                prog.save()
    except Paused:
        status = "paused"
        prog.log("paused: the usage-limit wait cap is spent; start the same command again to resume")
    except Aborted as exc:
        status = "aborted"
        prog.log(f"aborted: {exc}")
    except Exception as exc:  # noqa: BLE001
        status = "failed"
        prog.log(f"failed: {type(exc).__name__}: {str(exc)[:300]}")
        (ctx.run_dir / "logs").mkdir(parents=True, exist_ok=True)
        with open(ctx.run_dir / "logs" / "overnight-traceback.log", "a") as fh:
            fh.write(traceback.format_exc() + "\n")
    finally:
        session.update(ended=dt.datetime.now().isoformat(timespec="seconds"), status=status, limit_waits=clis.GATE.summary())
        lw = prog.data.setdefault("limit_waits", {"waits": 0, "total_waited_seconds": 0})
        lw["waits"] += clis.GATE.waits
        lw["total_waited_seconds"] += round(clis.GATE.waited)
        prog.data["wall_seconds"] = round((prog.data.get("wall_seconds") or 0) + time.time() - t_session)
        prog.data["status"] = status
        prog.save()
    out = {"name": ctx.name, "status": status, "stages": {k: (prog.data["stages"].get(k) or {}).get("status") for k in STAGES},
           "progress": str(prog.file)}
    if status == "finished":
        t3_file = ctx.out / "track3.json"
        t3 = json.loads(t3_file.read_text()) if t3_file.exists() else None
        # A run limited with --stages may finish without BEAM (or without Track 3): summarise what exists.
        bm_file = ctx.out / "beam.json"
        bm = json.loads(bm_file.read_text()) if bm_file.exists() else None
        summary = {"name": ctx.name,
                   "track3": {k: t3[k] for k in ("questions", "summary", "judge_agreement", "judge_cost_usd",
                                                 "unscored", "arm_c_graph")} if t3 else None,
                   "beam": {k: bm[k] for k in ("questions", "conversations", "summary", "judge_agreement", "answer_cost_usd",
                                               "judge_meter", "unscored", "unanswered", "arm_c_graph")} if bm else None,
                   "stages": prog.data["stages"], "limit_waits": prog.data["limit_waits"],
                   "wall_seconds": prog.data["wall_seconds"], "sessions": len(prog.data["sessions"])}
        (ctx.out / "summary.json").write_text(json.dumps(summary, indent=2))
        md = summary_markdown(ctx, t3, bm, prog.data)
        (ctx.out / "summary.md").write_text(md)
        if ctx.cfg.repo_summary:
            dest = REPO_ROOT / "docs" / "evaluation" / "benchmark" / f"results-{ctx.name}.md"
            dest.write_text(md)
            out["repo_summary"] = str(dest)
        prog.log("overnight finished")
    return out


# ----- pidfile ---------------------------------------------------------------------------------------------
def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def acquire_lock(home: Path) -> Path:
    lock = Path(home) / "overnight.pid"
    if lock.exists():
        try:
            pid = int(lock.read_text().strip() or 0)
        except ValueError:
            pid = 0
        if pid and pid != os.getpid() and _alive(pid):
            raise SystemExit(f"another overnight run is active (pid {pid}); not starting a second one")
    lock.write_text(str(os.getpid()))
    return lock


# ----- dry run ---------------------------------------------------------------------------------------------
def dry_run(paths: R.Paths, bpaths: beam.BeamPaths, keystore, cfg: Config, name: str) -> dict:
    """Validate prerequisites without spending anything or changing any database. Counts only."""
    checks: dict = {}

    def check(label, fn):
        try:
            checks[label] = {"ok": True, **(fn() or {})}
        except Exception as exc:  # noqa: BLE001
            checks[label] = {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:200]}"}

    def postgres():
        assert arm_c._psql("SELECT 1", db="postgres") == "1"
        have = arm_c._psql("SELECT 1 FROM pg_database WHERE datname='auto_ontology_ref'", db="postgres")
        if have != "1":
            raise RuntimeError("database auto_ontology_ref missing (run `brain.bench arm-c --setup`)")
        return {"port": arm_c.DB["port"], "database": arm_c.DB["database"]}

    def extras_py():
        from .. import extras
        py = extras.extras_python()
        if not py:
            raise RuntimeError("no .venv-extras interpreter and BRAIN_EXTRAS_PYTHON unset")
        v = subprocess.run([py, "-I", "-c", "import fastembed,sys;print(fastembed.__version__)"], capture_output=True,
                           text=True, timeout=120)
        if v.returncode != 0:
            raise RuntimeError("fastembed not importable in the extras interpreter")
        return {"interpreter": py, "fastembed": v.stdout.strip()}

    def cli(binary, args):
        def f():
            p = subprocess.run([binary, *args], capture_output=True, text=True, timeout=60)
            if p.returncode != 0:
                raise RuntimeError(f"exit {p.returncode}")
            return {"binary": binary, "version": (p.stdout or p.stderr).strip().splitlines()[0][:80]}
        return f

    def shim_and_embeddings():
        import urllib.request

        from .shim import Shim
        emb = arm_c.make_embedder(cfg.embeddings)
        s = Shim(None, model_name=arm_c.MODEL_NAME, embedder=emb)
        url = s.start()
        try:
            req = urllib.request.Request(url + "/embeddings", method="POST",
                                         data=json.dumps({"model": "m", "input": ["probe one", "probe two"],
                                                          "input_type": "passage"}).encode(),
                                         headers={"Authorization": f"Bearer {s.token}", "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                vecs = [d["embedding"] for d in json.loads(r.read())["data"]]
            vt = arm_c.vector_tables(s.dims)
            env = arm_c.worker_env(url, s.token, dims=s.dims, embed_model=emb.model)
        finally:
            s.stop()
        return {"embedder": emb.model, "dims": s.dims, "vectors_returned": len(vecs), "vector_width": len(vecs[0]),
                "worker_EMBED_DIMENSIONS": env["EMBED_DIMENSIONS"], "worker_LLM_INVOKE_TIMEOUT_S": env["LLM_INVOKE_TIMEOUT_S"],
                "vdb_tables": vt["tables"], "vdb_tables_to_drop_before_ingest": vt["mismatched"]}

    def reference():
        missing = [str(p) for p in (arm_c.VENV_PY, arm_c.AO_ROOT, Path(arm_c.__file__).with_name("arm_c_worker.py"))
                   if not Path(p).exists()]
        if missing:
            raise RuntimeError(f"missing {missing}")
        return {"venv": str(arm_c.VENV_PY)}

    def bundle():
        key = keystore.get()
        if not key:
            raise RuntimeError("no benchmark key in the Keychain")
        b = R.open_bundle(paths, crypto.MemoryKeyStore(key))
        if R.corpus_mod.corpus_hash(paths.corpus) != b["corpus_sha256"]:
            raise RuntimeError("corpus does not match the held-out bundle")
        return {"questions": len(b["questions"]), "categories": R.questions_mod.category_counts(b["questions"])}

    def store():
        sp = arm_c.private_store(paths)
        want = {"corpus_sha256": R.corpus_mod.corpus_hash(paths.corpus), "brain_code": R.brain_code_hash()}
        have = json.loads(sp.stamp.read_text()) if sp.stamp.exists() else {}
        fresh = sp.store.exists() and {k: have.get(k) for k in want} == want
        return {"store": str(sp.store), "stamp": "fresh, will reuse" if fresh else "stale or missing, will rebuild (15 to 30 min)"}

    def beam_data():
        stt = beam.status(bpaths)
        if not stt.get("downloaded"):
            raise RuntimeError("BEAM 100K not downloaded")
        return {k: stt[k] for k in ("conversations", "questions", "nuggets")}

    def run_dir():
        d = paths.results / name
        p = d / "progress.json"
        if p.exists():
            data = json.loads(p.read_text())
            return {"name": name, "resumes": True, "stages": {k: (v or {}).get("status") for k, v in data.get("stages", {}).items()}}
        return {"name": name, "resumes": False}

    check("postgres_5433", postgres)
    check("extras_interpreter", extras_py)
    check("claude_cli", cli(clis.ClaudeText().binary, ["--version"]))
    check("codex_cli", cli(clis.CodexText().binary, ["--version"]))
    check("reference_environment", reference)
    check("shim_and_embeddings", shim_and_embeddings)
    check("heldout_bundle", bundle)
    check("benchmark_store", store)
    check("beam_data", beam_data)
    check("run_directory", run_dir)
    lock = paths.home / "overnight.pid"
    running = None
    if lock.exists():
        try:
            pid = int(lock.read_text().strip() or 0)
            running = pid if pid and _alive(pid) else None
        except ValueError:
            running = None
    return {"dry_run": True, "ready": all(c["ok"] for c in checks.values()) and not running,
            "already_running_pid": running, "checks": checks, "config": cfg.public(),
            "stages": list(STAGES), "limit_log": str(paths.results / name / "usage-limits.jsonl")}


def main(home=None, dry: bool = False, fresh: bool = False, name: str | None = None, **cfg_kw) -> dict:
    paths, bpaths = R.Paths(home), beam.BeamPaths(home)
    cfg = Config(**cfg_kw)
    ks = crypto.KeychainKeyStore()
    nm = run_name(paths, fresh=fresh, name=name)
    if dry:
        return dry_run(paths, bpaths, ks, cfg, nm)
    key = ks.get()
    if not key:
        raise SystemExit("No benchmark key in the Keychain. Unlock the login Keychain and try again.")
    lock = acquire_lock(paths.home)
    try:
        return run(Context(paths, bpaths, key, nm, cfg))
    finally:
        lock.unlink(missing_ok=True)
