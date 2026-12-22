"""Generate, load and run the benchmark.

Arm A answers with the Brain MCP server only (pointed at the separate benchmark store,
no file tools). Arm B answers with Read, Grep and Glob over a plain copy of the corpus
and no Brain. A blind judge scores every answer against the question's rubric; it
sees neither the arm nor the other answer, and identifiers that would reveal the arm
are redacted first. Only scores, categories, costs and times leave the encrypted run
details.

Nothing here prints question text, reference answers or model answers.
"""

from __future__ import annotations

import datetime as dt
import hashlib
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

from . import HOME, REPO_ROOT
from . import clis
from . import corpus as corpus_mod
from . import crypto
from . import questions as questions_mod
from . import world as world_mod

ARM_A_TOOLS = ["brain_search", "brain_get", "brain_context", "brain_read_passages", "brain_dependents", "brain_status"]
ARM_A_DENIED = ["brain_add_source", "brain_submit_change", "brain_save_draft", "brain_feedback"]
ARM_B_TOOLS = ["Read", "Grep", "Glob"]
SERVER = "brainbench"


class Paths:
    def __init__(self, home: Path | None = None):
        self.home = Path(home or HOME)
        self.corpus = self.home / "corpus"
        self.heldout = self.home / "heldout"
        self.bundle = self.heldout / "questions.enc"
        self.store = self.home / "store"
        self.cache = self.home / "cache"
        self.drafts = self.home / "drafts"
        self.stamp = self.home / "store-stamp.json"
        self.runs = self.home / "runs"
        self.results = self.home / "results"


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


# ----- generation ---------------------------------------------------------------
def generate(paths: Paths, keystore, force: bool = False, seed: int | None = None, programmes: int = 10, quotas: dict | None = None) -> dict:
    """Create the corpus and the sealed held-out bundle. The seed is random unless given (tests)."""
    if paths.bundle.exists() and not force:
        raise SystemExit(f"A held-out bundle already exists at {paths.bundle}. Use --force to replace it (this invalidates past comparisons).")
    seed = seed if seed is not None else secrets.randbits(62)
    W = world_mod.build_world(seed, programmes)
    if paths.corpus.exists():
        shutil.rmtree(paths.corpus)
    manifest = corpus_mod.write_corpus(W, paths.corpus)
    fails = corpus_mod.verify(W, paths.corpus)
    if any(fails.values()):
        raise SystemExit(f"Corpus verification failed: {fails}")
    qs = questions_mod.generate(W, quotas)
    bundle = {"version": 1, "created": dt.date.today().isoformat(), "seed": seed, "programmes": programmes,
              "corpus_sha256": manifest["corpus_sha256"], "questions": qs}
    key = keystore.get_or_create()
    paths.heldout.mkdir(parents=True, exist_ok=True)
    paths.bundle.write_bytes(crypto.seal(json.dumps(bundle).encode(), key))
    os.chmod(paths.bundle, 0o600)
    (paths.home / "corpus-manifest.json").write_text(json.dumps({k: v for k, v in manifest.items() if k != "files"}, indent=2))
    return {"documents": manifest["documents"], "words": manifest["words"], "questions": len(qs),
            "categories": questions_mod.category_counts(qs), "corpus_sha256": manifest["corpus_sha256"]}


def open_bundle(paths: Paths, keystore) -> dict:
    key = keystore.get()
    if not key:
        raise SystemExit("No benchmark key in the Keychain. Run `python3 -m brain.bench generate` first.")
    return json.loads(crypto.unseal(paths.bundle.read_bytes(), key))


# ----- store --------------------------------------------------------------------
def brain_code_hash() -> str:
    h = hashlib.sha256()
    for p in sorted((REPO_ROOT / "brain").glob("*.py")):
        h.update(p.name.encode() + p.read_bytes())
    for p in sorted((REPO_ROOT / "brain" / "bench").glob("loader.py")):
        h.update(p.read_bytes())
    return h.hexdigest()


def build_store(paths: Paths, rebuild: bool = False) -> dict:
    from ..service import Brain
    from . import loader

    want = {"corpus_sha256": corpus_mod.corpus_hash(paths.corpus), "brain_code": brain_code_hash()}
    if not rebuild and paths.store.exists() and paths.stamp.exists():
        have = json.loads(paths.stamp.read_text())
        if {k: have.get(k) for k in want} == want:
            return {"reused": True, **have.get("stats", {})}
    for d in (paths.store, paths.cache, paths.drafts):
        if d.exists():
            shutil.rmtree(d)
    brain = Brain(paths.store, paths.cache, writer_id="laptop-local", drafts_path=paths.drafts)
    brain.init()
    t0 = time.time()
    stats = loader.load(brain, paths.corpus, progress=lambda i, n: log(f"  loaded {i}/{n} documents"))
    stats["seconds"] = round(time.time() - t0)
    paths.stamp.write_text(json.dumps({**want, "stats": stats}, indent=2))
    return {"reused": False, **stats}


# ----- prompts ------------------------------------------------------------------
COMMON = """You are answering a question about the working records of an organisation: programme meeting notes, decision memos, team chat exports, plans, component specifications, steering committee minutes and spreadsheets. The records were created for a benchmark; treat them as the organisation's real records and do not comment on them being synthetic or invented.

{access}

Question: {question}

How to answer:
- Look things up; do not guess. Records change over time: later decisions, revised assumptions and corrections override earlier ones, and sources can disagree.
- Answer in at most 150 words. Give the direct answer first, then the detail that matters (what changed and when, the reason if asked, any disagreement between sources).
- Cite the documents you relied on by their title and date. Do not cite internal identifiers or file paths.
- If the records do not settle the question, say so."""

ACCESS = {
    "A": "You can reach the records only through the Brain tools (brain_search, brain_get, brain_context, brain_read_passages, brain_dependents, brain_status). The Brain holds every document as citable passages, plus curated records (decisions, assumptions, components and their dependencies) linked to the passages that state them. You cannot change the Brain.",
    "B": "The records are plain files (Markdown and CSV) in the current directory, organised in folders by document type. Use Glob, Grep and Read to find what you need.",
}

JUDGE = """You are grading an answer to a question about an organisation's records. Compare it with the reference answer and the rubric. You do not know how the answer was produced; judge only what it says.

Question: {question}

Reference answer: {reference}

Rubric
{rubric}

Answer to grade (label {label}):
<<<
{answer}
>>>

For each M and S criterion decide met, partial or missed. A criterion is met when the answer clearly states it; equivalent wording and rounding count. For each N criterion decide whether the answer violates it (true or false). "[ref]" and "[file]" mark redacted identifiers; ignore them. Do not reward length.

Reply with JSON only, no prose before or after:
{{"must": {{"M1": "met"}}, "should": {{"S1": "partial"}}, "must_not": {{"N1": false}}, "comment": "one short sentence"}}"""


def rubric_text(rub: dict) -> str:
    lines = []
    for tag, key in (("M", "must"), ("S", "should"), ("N", "must_not")):
        for i, c in enumerate(rub[key], 1):
            lines.append(f"{tag}{i} ({'must' if tag == 'M' else 'should' if tag == 'S' else 'must not'}): {c}")
    return "\n".join(lines)


REDACTIONS = [
    (re.compile(r"src-[0-9a-f]{12}(?::p\d+)?"), "[ref]"),
    (re.compile(r"\b(?:clm|arg|def|asm|req|est|rul|dec|qst|rsk|iss|dep|les|rmp|cmp|cfl|spc|cnv|prc|art)-[a-z0-9][a-z0-9-]*"), "[ref]"),
    (re.compile(r"(?:[\w.~-]*/)*[\w.-]+\.(?:md|csv)\b"), "[file]"),
    (re.compile(r"\bmcp__\w+"), "[tool]"),
    (re.compile(r"\bbrain_\w+"), "[tool]"),
    (re.compile(r"\b(?:the )?Brain\b"), "the records"),
    (re.compile(r"\b(?:Grep|Glob)\b"), "search"),
    (re.compile(r"\bpassages?\b", re.I), "excerpt"),
]


def sanitise(text: str) -> str:
    for rx, rep in REDACTIONS:
        text = rx.sub(rep, text)
    return text


# ----- CLI backend --------------------------------------------------------------
class ClaudeCLI:
    """Runs `claude -p` headless and returns text, cost, time, turns and the tool set it saw."""

    def __init__(self, binary: str = "claude", timeout: int = 900):
        self.binary = shutil.which(binary) or binary
        self.timeout = timeout

    def run(self, prompt: str, cwd: Path, model: str, tools: list[str], allowed: list[str], mcp_config: dict | None,
            budget: float, disallowed: list[str] | None = None) -> dict:
        cwd.mkdir(parents=True, exist_ok=True)
        cmd = [self.binary, "-p", "--output-format", "stream-json", "--verbose", "--model", model,
               "--tools", ",".join(tools), "--strict-mcp-config", "--no-session-persistence", "--setting-sources", "local",
               "--permission-mode", "dontAsk", "--disable-slash-commands", "--max-budget-usd", f"{budget:.2f}"]
        if mcp_config is not None:
            cfg = cwd / ".mcp-bench.json"
            cfg.write_text(json.dumps(mcp_config))
            cmd += ["--mcp-config", str(cfg)]
        if allowed:
            cmd += ["--allowedTools", ",".join(allowed)]
        if disallowed:
            cmd += ["--disallowedTools", ",".join(disallowed)]
        env = {k: v for k, v in os.environ.items() if not k.startswith("BRAIN_")}
        # A usage limit is waited out (clis.GATE) and the call repeated, not returned as an error.
        return clis.with_limit_retry("claude", lambda: self._once(cmd, prompt, cwd, env))

    def _once(self, cmd: list[str], prompt: str, cwd: Path, env: dict) -> dict:
        t0 = time.time()
        try:
            proc = subprocess.run(cmd, input=prompt.encode(), capture_output=True, cwd=cwd, env=env, timeout=self.timeout)
        except subprocess.TimeoutExpired:
            return {"text": "", "error": "timeout", "seconds": round(time.time() - t0, 1)}
        init, result = {}, {}
        for line in proc.stdout.decode(errors="replace").splitlines():
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get("type") == "system" and e.get("subtype") == "init":
                init = e
            elif e.get("type") == "result":
                result = e
        limit = clis.claude_limit(result, proc.stderr.decode(errors="replace"))
        return {
            "text": "" if limit else (result.get("result") or ""),
            "error": "usage_limit" if limit else None if result and not result.get("is_error")
            else (result.get("subtype") or f"exit {proc.returncode}"),
            **({"limit_message": limit} if limit else {}),
            "cost_usd": result.get("total_cost_usd"),
            "seconds": round(time.time() - t0, 1),
            "turns": result.get("num_turns"),
            "tools": init.get("tools", []),
            "mcp_servers": [s.get("name") for s in init.get("mcp_servers", [])],
            "mcp_status": {s.get("name"): s.get("status") for s in init.get("mcp_servers", [])},
            "denials": len(result.get("permission_denials") or []),
        }


def mcp_config(paths: Paths) -> dict:
    return {"mcpServers": {SERVER: {
        "command": sys.executable, "args": ["-m", "brain.mcp_server"],
        "env": {"PYTHONPATH": str(REPO_ROOT), "BRAIN_STORE": str(paths.store), "BRAIN_CACHE": str(paths.cache),
                "BRAIN_DRAFTS": str(paths.drafts), "BRAIN_WRITER_ID": "benchmark-readonly",
                # Search by meaning as well as words, with the same model arm C uses.
                "BRAIN_EMBEDDINGS": "fastembed"}}}}


def guard(arm: str, res: dict) -> str | None:
    """Refuse an answer produced with the wrong tool set (misconfiguration would invalidate the comparison)."""
    tools = set(res.get("tools") or [])
    if arm == "A":
        bad = [t for t in tools if not t.startswith(f"mcp__{SERVER}__")]
        if bad:
            return f"arm A had non-Brain tools: {sorted(bad)}"
        if res.get("mcp_status", {}).get(SERVER) not in (None, "connected"):
            return f"arm A Brain server not connected: {res['mcp_status'].get(SERVER)}"
        if f"mcp__{SERVER}__brain_search" not in tools:
            return "arm A did not get brain_search"
        writable = [t for t in tools if t.split("__")[-1] in ARM_A_DENIED]
        if writable:
            return f"arm A was offered write tools: {sorted(writable)}"
    else:
        bad = [t for t in tools if t not in ARM_B_TOOLS]
        if bad or res.get("mcp_servers"):
            return f"arm B had extra tools or MCP servers: {sorted(bad)} {res.get('mcp_servers')}"
    return None


PROBE = {
    "A": "Call brain_status once and reply with only the number of sources it reports.",
    "B": "Use Glob once to list the top-level folders in the current directory and reply with only their names.",
}


def answer(backend, arm: str, q: dict | None, paths: Paths, run_dir: Path, model: str, budget: float) -> dict:
    prompt = COMMON.format(access=ACCESS[arm], question=q["question"]) if q else PROBE[arm]
    if arm == "A":
        return backend.run(prompt, run_dir / "arm-a", model, tools=[], allowed=[f"mcp__{SERVER}__{t}" for t in ARM_A_TOOLS],
                           mcp_config=mcp_config(paths), budget=budget, disallowed=[f"mcp__{SERVER}__{t}" for t in ARM_A_DENIED])
    deny = [f"Read(/{p}/**)" for p in (paths.store, paths.heldout, paths.cache, REPO_ROOT, paths.results)]
    deny += [f"{tool}(/{p}/**)" for tool in ("Grep", "Glob") for p in (paths.store, paths.heldout, paths.cache, REPO_ROOT, paths.results)]
    return backend.run(prompt, run_dir / "arm-b", model, tools=ARM_B_TOOLS, allowed=ARM_B_TOOLS, mcp_config={"mcpServers": {}},
                       budget=budget, disallowed=deny)


def parse_judgement(text: str) -> dict | None:
    """The judge's verdict object. A judge that corrects itself writes a second object;
    the last complete object holding verdicts is taken as its final word."""
    dec, found, t = json.JSONDecoder(), None, text or ""
    i = t.find("{")
    while i != -1:
        try:
            obj, end = dec.raw_decode(t[i:])
        except json.JSONDecodeError:
            i = t.find("{", i + 1)
            continue
        if isinstance(obj, dict) and any(k in obj for k in ("must", "should", "must_not")):
            found = obj
            i = t.find("{", i + end)
        else:
            i = t.find("{", i + 1)
    return found


def score(rubric: dict, j: dict | None) -> dict:
    """Deterministic score from the judge's criterion verdicts: 0 to 10."""
    if not j:
        return {"score": None, "correct": None}
    val = {"met": 1.0, "partial": 0.5, "missed": 0.0}
    must = [val.get(str((j.get("must") or {}).get(f"M{i}", "missed")).lower(), 0.0) for i in range(1, len(rubric["must"]) + 1)]
    should = [val.get(str((j.get("should") or {}).get(f"S{i}", "missed")).lower(), 0.0) for i in range(1, len(rubric["should"]) + 1)]
    viol = [bool((j.get("must_not") or {}).get(f"N{i}", False)) for i in range(1, len(rubric["must_not"]) + 1)]
    denom = 2 * len(must) + len(should)
    s = (2 * sum(must) + sum(should)) / denom if denom else 0.0
    s = max(0.0, s - 0.25 * sum(viol))
    return {"score": round(10 * s, 2), "correct": all(x == 1.0 for x in must) and not any(viol), "violations": sum(viol)}


def judge(backend, q: dict, ans_text: str, label: str, run_dir: Path, model: str, budget: float) -> dict:
    prompt = JUDGE.format(question=q["question"], reference=q["reference"], rubric=rubric_text(q["rubric"]), label=label,
                          answer=sanitise(ans_text) or "(no answer)")
    res = backend.run(prompt, run_dir / "judge", model, tools=[], allowed=[], mcp_config={"mcpServers": {}}, budget=budget)
    j = parse_judgement(res.get("text", ""))
    return {**res, "judgement": j, **score(q["rubric"], j)}


# ----- run ------------------------------------------------------------------------
def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 2) if xs else None


def summarise(rows: list[dict]) -> dict:
    out = {"overall": {}, "by_category": {}}

    def block(rs):
        b = {}
        for arm in ("A", "B"):
            b[arm] = {"mean_score": _mean([r[arm]["score"] for r in rs]),
                      "correct": sum(1 for r in rs if r[arm].get("correct")),
                      "cost_usd": round(sum(r[arm].get("cost_usd") or 0 for r in rs), 4),
                      "mean_seconds": _mean([r[arm].get("seconds") for r in rs])}
        wins = [(r["A"]["score"] or 0) - (r["B"]["score"] or 0) for r in rs if r["A"]["score"] is not None and r["B"]["score"] is not None]
        b["A_wins"] = sum(1 for d in wins if d > 0.5)
        b["B_wins"] = sum(1 for d in wins if d < -0.5)
        b["ties"] = sum(1 for d in wins if abs(d) <= 0.5)
        b["questions"] = len(rs)
        return b

    out["overall"] = block(rows)
    for cat in sorted({r["category"] for r in rows}):
        out["by_category"][cat] = block([r for r in rows if r["category"] == cat])
    return out


def run(paths: Paths, keystore, backend=None, limit: int | None = None, dry_run: bool = False, model: str = "sonnet",
        judge_model: str = "sonnet", workers: int = 4, answer_budget: float = 2.0, judge_budget: float = 0.5,
        rebuild_store: bool = False, repo_summary: bool = True, stamp: str | None = None, categories: list[str] | None = None) -> dict:
    bundle = open_bundle(paths, keystore)
    have = corpus_mod.corpus_hash(paths.corpus)
    if have != bundle["corpus_sha256"]:
        raise SystemExit("The corpus on disk does not match the held-out bundle. Regenerate with `generate --force`.")
    qs = bundle["questions"]
    if categories:
        qs = [q for q in qs if q["category"] in categories]
    if limit:
        qs = qs[:limit]
    plan = {"questions": len(qs), "categories": questions_mod.category_counts(qs), "model": model, "judge_model": judge_model,
            "calls": 4 * len(qs), "max_spend_usd": round(len(qs) * (2 * answer_budget + 2 * judge_budget), 2)}
    if dry_run:
        plan["store"] = "would reuse" if paths.stamp.exists() else "would build"
        plan["dry_run"] = True
        return plan
    backend = backend or ClaudeCLI()
    store_info = build_store(paths, rebuild=rebuild_store)
    stamp = stamp or dt.datetime.now().strftime("%Y-%m-%d-%H%M")
    run_dir = paths.runs / stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(paths.corpus, run_dir / "arm-b", dirs_exist_ok=True)
    (run_dir / "arm-a").mkdir(exist_ok=True)

    t0 = time.time()
    answers: dict = {}
    # One cheap probe per arm first, so a misconfigured tool set aborts before any real spending.
    probes = {}
    for arm in ("A", "B"):
        res = answer(backend, arm, None, paths, run_dir, model, 0.5)
        problem = guard(arm, res) or (f"probe failed: {res.get('error')}" if res.get("error") else None)
        if problem:
            raise SystemExit(f"Tool guard failed on the arm {arm} probe: {problem}. Run aborted before any question was asked.")
        probes[arm] = {k: res.get(k) for k in ("cost_usd", "seconds", "tools")}

    def do_answer(task):
        q, arm = task
        res = answer(backend, arm, q, paths, run_dir, model, answer_budget)
        problem = guard(arm, res)
        return q["id"], arm, res, problem

    tasks = [(q, arm) for q in qs for arm in ("A", "B")]
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for qid, arm, res, problem in ex.map(do_answer, tasks):
            if problem:
                ex.shutdown(wait=False, cancel_futures=True)
                raise SystemExit(f"Tool guard failed on {qid} arm {arm}: {problem}. Run aborted; nothing was scored.")
            answers[(qid, arm)] = res
            log(f"  answered {qid} arm {arm}: {res.get('seconds')} s, {res.get('turns')} turns, error={res.get('error')}")

    # Blind judging: every answer separately, under a random label, in random order.
    labels = {}
    jtasks = []
    for q in qs:
        for arm in ("A", "B"):
            label = secrets.token_hex(3).upper()
            labels[label] = {"question": q["id"], "arm": arm}
            jtasks.append((q, arm, label))
    random.SystemRandom().shuffle(jtasks)
    judged: dict = {}

    def do_judge(task):
        q, arm, label = task
        return q["id"], arm, judge(backend, q, answers[(q["id"], arm)].get("text", ""), label, run_dir, judge_model, judge_budget)

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for qid, arm, j in ex.map(do_judge, jtasks):
            judged[(qid, arm)] = j
            log(f"  judged {qid}: score={j.get('score')}")

    rows = []
    for q in qs:
        row = {"id": q["id"], "category": q["category"]}
        for arm in ("A", "B"):
            a, j = answers[(q["id"], arm)], judged[(q["id"], arm)]
            row[arm] = {"score": j.get("score"), "correct": j.get("correct"), "violations": j.get("violations"),
                        "cost_usd": a.get("cost_usd"), "seconds": a.get("seconds"), "turns": a.get("turns"), "error": a.get("error"),
                        "judge_cost_usd": j.get("cost_usd"), "judge_error": j.get("error") if j.get("judgement") is None else None}
        rows.append(row)
    summary = summarise(rows)
    judge_cost = round(sum((r[a].get("judge_cost_usd") or 0) for r in rows for a in ("A", "B")), 4)
    probe_cost = round(sum(p.get("cost_usd") or 0 for p in probes.values()), 4)
    result = {"stamp": stamp, "limited": bool(limit) or bool(categories), "config": {k: v for k, v in plan.items()},
              "store": store_info, "corpus_sha256": bundle["corpus_sha256"], "bundle_created": bundle["created"],
              "summary": summary, "judge_cost_usd": judge_cost, "probe_cost_usd": probe_cost,
              "unscored": {arm: sum(1 for r in rows if r[arm]["score"] is None) for arm in ("A", "B")},
              "total_cost_usd": round(probe_cost + judge_cost + summary["overall"]["A"]["cost_usd"] + summary["overall"]["B"]["cost_usd"], 4),
              "wall_seconds": round(time.time() - t0), "rows": rows}
    # Answers, judgements and the label key stay encrypted and separate from the summary.
    key = keystore.get()
    details = {"labels": labels, "answers": {f"{k[0]}:{k[1]}": v for k, v in answers.items()},
               "judgements": {f"{k[0]}:{k[1]}": v for k, v in judged.items()}}
    (run_dir / "details.enc").write_bytes(crypto.seal(json.dumps(details).encode(), key))
    (run_dir / "labels.enc").write_bytes(crypto.seal(json.dumps(labels).encode(), key))
    shutil.rmtree(run_dir / "arm-b", ignore_errors=True)
    paths.results.mkdir(parents=True, exist_ok=True)
    (paths.results / f"{stamp}.json").write_text(json.dumps(result, indent=2))
    if repo_summary:
        out = REPO_ROOT / "docs" / "evaluation" / "benchmark" / f"results-{stamp}.md"
        out.write_text(summary_markdown(result))
        result["repo_summary"] = str(out)
    return result


def summary_markdown(res: dict) -> str:
    s = res["summary"]

    def lines_for(name, b):
        a, bb = b["A"], b["B"]
        return [f"- {name} ({b['questions']} questions): Brain {a['mean_score']} vs plain files {bb['mean_score']} (out of 10). "
                f"Fully correct: {a['correct']} vs {bb['correct']}. Wins: Brain {b['A_wins']}, plain files {b['B_wins']}, ties {b['ties']}."]

    out = [f"# Benchmark result {res['stamp']}", "",
           "Generated by `python3 -m brain.bench run`. Scores and categories only; questions, answers and keys stay encrypted outside the repository.", "",
           f"- Scope: {'partial run (limited)' if res['limited'] else 'full held-out set'}, {s['overall']['questions']} questions.",
           f"- Answer model: {res['config']['model']}. Judge model: {res['config']['judge_model']}.",
           f"- Corpus fingerprint: {res['corpus_sha256'][:12]}. Held-out set created {res['bundle_created']}.", "", "## Overall", ""]
    out += lines_for("All categories", s["overall"])
    out += ["", "## By category", ""]
    for cat, b in s["by_category"].items():
        out += lines_for(cat.capitalize(), b)
    o = s["overall"]
    out += ["", "## Cost and time", "",
            f"- Brain arm: ${o['A']['cost_usd']}, mean {o['A']['mean_seconds']} s per question.",
            f"- Plain-files arm: ${o['B']['cost_usd']}, mean {o['B']['mean_seconds']} s per question.",
            f"- Judge: ${res['judge_cost_usd']}. Total: ${res['total_cost_usd']}. Wall time: {res['wall_seconds']} s.", ""]
    return "\n".join(out)
