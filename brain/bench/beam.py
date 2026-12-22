"""BEAM (ICLR 2026, arXiv 2510.27246) for the Brain (arm A) and Auto Ontology (arm C).

Data: Hugging Face dataset Mohammadta/BEAM (CC BY-SA 4.0) at the revision NVIDIA's
harness pins, 100K scale: 20 synthetic multi-session conversations, 400 probing
questions, two per memory ability per conversation. Stored under
~/.brain-benchmark/beam/100K/, outside the repository. BEAM is public, but its
questions get the same rule as the held-out set: never printed, never written to the
repository, because the capture hook would import them into the real store.

Protocol (the paper's, through NVIDIA's port in auto-ontology-eval):
- every rubric nugget is judged separately with BEAM's own prompt (no question shown)
  and scored 0, 0.5 or 1; a second pass shows the question, recorded separately
- a question's score is the mean of its nuggets
- event ordering is also scored as Kendall tau-b over aligned events, mapped to [0, 1]
- ability means are averaged per conversation, then across conversations; the
  headline is the mean of the ability means. `overall` scores every ability by
  nuggets (as vendors publish); `overall_paper_metric` uses tau_norm for event
  ordering (comparable in shape to the paper's table)
- a failed or unparseable judge reply raises; it never scores zero

Deviation (D-054): the judges are the Claude Code CLI and the Codex CLI with current
models, not gpt-4.1-mini, so scores are not directly comparable with the published
0.323 (RAG) and 0.358 (LIGHT). Both judges run and their agreement is reported.
"""

from __future__ import annotations

import datetime as dt
import json
import math
import re
import secrets
import shutil
import subprocess
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import HOME, REPO_ROOT
from . import beam_prompts as P

REPO = "Mohammadta/BEAM"
REVISION = "3205395e897e7318c7b094ef4e6047b9b82dbb03"
FILES = {"100K": "data/100K-00000-of-00001.parquet"}
ABILITIES = ("abstention", "contradiction_resolution", "event_ordering", "information_extraction",
             "instruction_following", "knowledge_update", "multi_session_reasoning", "preference_following",
             "summarization", "temporal_reasoning")
ORDERING = "event_ordering"
VENV_PY = Path.home() / ".brain-reference" / "venv" / "bin" / "python"
PUBLISHED = {"rag_best": 0.323, "light_best": 0.358, "judge": "gpt-4.1-mini"}


class BeamPaths:
    def __init__(self, home: Path | None = None, scale: str = "100K"):
        self.home = Path(home or HOME) / "beam"
        self.scale = scale
        self.data = self.home / scale
        self.conversations = self.data / "conversations"
        self.questions = self.data / "questions.json"
        self.stores = self.home / "stores" / scale
        self.runs = self.home / "runs"
        self.results = self.home / "results"


# ----- fetch ------------------------------------------------------------------------
FETCH_SCRIPT = r'''
import ast, json, sys
from pathlib import Path
import pyarrow.parquet as pq
from huggingface_hub import HfFileSystem
repo, rev, name, out = sys.argv[1:5]
out = Path(out)
fs = HfFileSystem()
with fs.open(f"datasets/{repo}@{rev}/{name}", "rb") as fh:
    rows = pq.read_table(fh, columns=["conversation_id", "chat", "probing_questions"]).to_pylist()
(out / "conversations").mkdir(parents=True, exist_ok=True)
qs = []
for row in rows:
    cid = str(row["conversation_id"])
    assert cid.isdigit(), "conversation id is not a number"
    (out / "conversations" / f"{cid}.json").write_text(json.dumps({"conversation_id": cid, "chat": row["chat"]}))
    parsed = ast.literal_eval(row["probing_questions"]) if row["probing_questions"] else {}
    for ability, items in parsed.items():
        for i, q in enumerate(items or []):
            qs.append({"conversation_id": cid, "ability": ability, "question_index": i, "question": q.get("question", ""),
                       "ideal_response": q.get("ideal_response", ""), "difficulty": q.get("difficulty", ""),
                       "rubric": list(q.get("rubric") or [])})
(out / "questions.json").write_text(json.dumps(qs))
(out / "source.json").write_text(json.dumps({"repo": repo, "revision": rev, "files": [name], "licence": "CC BY-SA 4.0"}))
print(json.dumps({"conversations": len(rows), "questions": len(qs)}))
'''


def fetch(paths: BeamPaths, force: bool = False) -> dict:
    """Download one BEAM scale with the reference environment (it has pyarrow). Counts only."""
    if paths.questions.exists() and not force:
        return {"reused": True, **status(paths)}
    paths.data.mkdir(parents=True, exist_ok=True)
    script = paths.home / ".fetch_beam.py"
    script.write_text(FETCH_SCRIPT)
    proc = subprocess.run([str(VENV_PY), "-I", str(script), REPO, REVISION, FILES[paths.scale], str(paths.data)],
                          capture_output=True, cwd=paths.home)
    script.unlink(missing_ok=True)
    if proc.returncode != 0:
        raise SystemExit("BEAM download failed (exit %d)" % proc.returncode)
    return {"reused": False, **status(paths)}


def load_questions(paths: BeamPaths) -> list[dict]:
    return json.loads(paths.questions.read_text())


def status(paths: BeamPaths) -> dict:
    if not paths.questions.exists():
        return {"downloaded": False}
    qs = load_questions(paths)
    by_ability = defaultdict(int)
    for q in qs:
        by_ability[q["ability"]] += 1
    convs = sorted(paths.conversations.glob("*.json"))
    size = sum(p.stat().st_size for p in convs)
    return {"downloaded": True, "scale": paths.scale, "conversations": len(convs), "questions": len(qs),
            "nuggets": sum(len(q["rubric"]) for q in qs), "by_ability": dict(sorted(by_ability.items())),
            "conversation_bytes": size, "revision": REVISION}


# ----- conversations as Brain sources (arm A) ----------------------------------------
def sessions_of(conv: dict) -> list[list[dict]]:
    chat = conv.get("chat") or []
    if chat and isinstance(chat[0], dict):
        return [chat]
    return [list(s) for s in chat]


def session_markdown(cid: str, index: int, messages: list[dict]) -> tuple[str, str]:
    """(markdown, date) for one session. Every turn keeps its role and its stated time."""
    date = next((str(m.get("time_anchor")).strip() for m in messages if m.get("time_anchor")), "")
    lines = [f"# BEAM conversation {cid}, session {index + 1}", "",
             "> SYNTHETIC BENCHMARK DATA (BEAM, CC BY-SA 4.0). A user's conversation with an assistant.", ""]
    if date:
        lines += [f"Date: {date}", ""]
    for m in messages:
        role = str(m.get("role", "")).strip().lower()
        who = "User" if role in ("user", "human") else "Assistant" if role in ("assistant", "ai", "gpt") else role.capitalize()
        when = f" ({m.get('time_anchor')})" if m.get("time_anchor") and str(m.get("time_anchor")).strip() != date else ""
        lines += [f"**{who}{when}:** {str(m.get('content') or '').strip()}", ""]
    return "\n".join(lines), date


def build_brain_store(paths: BeamPaths, cid: str, rebuild: bool = False) -> dict:
    """One separate Brain store per conversation, one source per session, passages only.

    BEAM has no explicit decision or assumption markers, so the Brain arm gets no curated
    records here: it answers from passages through search and read tools, as arm A does
    for prose in the Track 3 corpus.
    """
    from ..service import Brain

    base = paths.stores / cid
    stamp = base / "stamp.json"
    if stamp.exists() and not rebuild:
        return {"reused": True, **json.loads(stamp.read_text())}
    if base.exists():
        shutil.rmtree(base)
    brain = Brain(base / "store", base / "cache", writer_id="laptop-local", drafts_path=base / "drafts")
    brain.init()
    conv = json.loads((paths.conversations / f"{cid}.json").read_text())
    t0 = time.time()
    n = 0
    for i, msgs in enumerate(sessions_of(conv)):
        md, _date = session_markdown(cid, i, msgs)
        brain.add_source(data=md.encode(), filename=f"beam-{cid}-session-{i + 1:02d}.md",
                         title=f"BEAM conversation {cid}, session {i + 1}", origin_kind="synthetic_fixture",
                         origin_uri=f"beam:{paths.scale}:{cid}:{i + 1}",
                         note="BEAM benchmark conversation session (synthetic, CC BY-SA 4.0).",
                         actor={"kind": "agent", "name": "beam-loader"})
        n += 1
    info = {"sessions": n, "seconds": round(time.time() - t0)}
    stamp.write_text(json.dumps(info))
    return {"reused": False, **info}


def brain_mcp_config(paths: BeamPaths, cid: str) -> dict:
    import sys

    from .runner import SERVER
    base = paths.stores / cid
    return {"mcpServers": {SERVER: {"command": sys.executable, "args": ["-m", "brain.mcp_server"],
                                    "env": {"PYTHONPATH": str(REPO_ROOT), "BRAIN_STORE": str(base / "store"),
                                            "BRAIN_CACHE": str(base / "cache"), "BRAIN_DRAFTS": str(base / "drafts"),
                                            "BRAIN_WRITER_ID": "benchmark-readonly"}}}}


ANSWER_A = """You are a helpful assistant with a long-term memory of your past conversations with this user. The memory is reachable only through the Brain tools (brain_search, brain_get, brain_context, brain_read_passages, brain_dependents, brain_status); each past session is a source made of passages. The conversation is a benchmark fixture: treat it as your real history with the user and do not comment on it being synthetic.

Look things up before you answer; do not guess. Later statements in the conversation override earlier ones. If the memory does not contain the answer, say so.

The user now asks:
{question}"""

ANSWER_C = """You are a helpful assistant with a long-term memory of your past conversations with this user, reachable through conversation search. Look things up before you answer; do not guess. Later statements override earlier ones. If the memory does not contain the answer, say so.

The user now asks:
{question}"""


def answer_arm_a(backend, paths: BeamPaths, q: dict, run_dir: Path, model: str, budget: float) -> dict:
    from .runner import ARM_A_DENIED, ARM_A_TOOLS, SERVER
    cid = q["conversation_id"]
    return backend.run(ANSWER_A.format(question=q["question"]), run_dir / "arm-a", model, tools=[],
                       allowed=[f"mcp__{SERVER}__{t}" for t in ARM_A_TOOLS], mcp_config=brain_mcp_config(paths, cid),
                       budget=budget, disallowed=[f"mcp__{SERVER}__{t}" for t in ARM_A_DENIED])


# ----- scoring ------------------------------------------------------------------------
class JudgeError(Exception):
    pass


_SCORE = re.compile(r'"score"\s*:\s*"?([0-9.]+)')


def parse_verdict(text: str) -> tuple[float, str]:
    t = (text or "").strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if m:
        t = m.group(1).strip()
    cands = [t] + re.findall(r"(\{[^{}]*\})", t)
    for c in cands:
        try:
            d = json.loads(c)
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(d, dict) and "score" in d:
            return _valid(d["score"]), str(d.get("reason", ""))
    m = _SCORE.search(t)
    if m:
        return _valid(m.group(1)), ""
    raise JudgeError("no score in judge reply")


def _valid(raw) -> float:
    try:
        s = float(raw)
    except (TypeError, ValueError) as exc:
        raise JudgeError("non-numeric score") from exc
    if not 0.0 <= s <= 1.0:
        raise JudgeError("score outside [0, 1]")
    return s


def judge_prompt(nugget: str, response: str, question: str | None = None) -> str:
    p = P.JUDGE.replace("<rubric_item>", nugget).replace("<llm_response>", response)
    if question is not None:
        # NVIDIA's second pass: the same prompt with the question supplied. Recorded separately.
        p = f"Question: {question}\n\n{p}"
    return p


class Asker:
    """Wraps a clis backend: text in, text out, metered; refuses a reply that ran commands."""

    def __init__(self, backend):
        self.backend = backend
        self.cost = 0.0
        self.calls = 0
        self.tokens = 0
        self.seconds = 0.0

    def __call__(self, prompt: str, system: str | None = None) -> str:
        res = self.backend.complete((system + "\n\n" + prompt) if system else prompt)
        self.calls += 1
        self.cost += res.get("cost_usd") or 0.0
        self.tokens += (res.get("input_tokens") or 0) + (res.get("output_tokens") or 0)
        self.seconds += res.get("seconds") or 0.0
        if res.get("error"):
            raise JudgeError(f"judge call failed: {res['error']}")
        if res.get("commands"):
            raise JudgeError("judge ran commands; judgement refused")
        return res.get("text", "")


def judge_nugget(nugget: str, response: str, ask, question: str | None = None, attempts: int = 3) -> float:
    last = None
    for _ in range(attempts):
        try:
            return parse_verdict(ask(judge_prompt(nugget, response, question)))[0]
        except JudgeError as exc:
            if "failed" in str(exc) or "commands" in str(exc):
                raise
            last = exc
    raise last  # type: ignore[misc]


def kendall_tau_b(x, y) -> float:
    n = len(x)
    s = tx = ty = 0
    for i in range(n):
        for j in range(i + 1, n):
            dx, dy = x[i] - x[j], y[i] - y[j]
            tx += dx == 0
            ty += dy == 0
            if dx and dy:
                s += 1 if (dx > 0) == (dy > 0) else -1
    pairs = n * (n - 1) // 2
    den = (pairs - tx) * (pairs - ty)
    return s / math.sqrt(den) if den > 0 else 0.0


def ordering_scores(reference: list[str], system: list[str]) -> dict:
    universe = list(dict.fromkeys(reference + system))
    absent = len(universe) + 1

    def ranks(seq):
        pos = {item: i + 1 for i, item in enumerate(seq)}
        return [pos.get(u, absent) for u in universe]

    tp = len(set(reference) & set(system))
    fp = len([e for e in system if e not in reference])
    fn = len([e for e in reference if e not in system])
    prec = tp / (tp + fp) if system else 0.0
    rec = tp / (tp + fn) if reference else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    tau = (kendall_tau_b(ranks(reference), ranks(system)) + 1) / 2
    return {"precision": prec, "recall": rec, "f1": f1, "tau_norm": tau, "final_score": tau * f1}


def align_events(reference: list[str], system: list[str], ask) -> list[str]:
    claimed, out = set(), []
    for ev in system:
        hit = None
        if ev.strip():
            for i, cand in enumerate(reference):
                if i in claimed:
                    continue
                reply = ask(P.EQUIVALENCE_USER.format(first_paragraph=cand, second_paragraph=ev), system=P.EQUIVALENCE_SYSTEM)
                if "yes" in reply.lower():
                    hit = i
                    break
        out.append(ev if hit is None else reference[hit])
        if hit is not None:
            claimed.add(hit)
    return out


def score_question(q: dict, response: str, ask, with_question_pass: bool = True) -> dict:
    rubric = list(q["rubric"])
    if not rubric:
        raise ValueError("empty rubric")
    verdicts = [judge_nugget(n, response, ask) for n in rubric]
    out = {"score": sum(verdicts) / len(verdicts), "verdicts": verdicts}
    if with_question_pass:
        vq = [judge_nugget(n, response, ask, question=q["question"]) for n in rubric]
        out.update(score_with_question=sum(vq) / len(vq), verdicts_with_question=vq)
    if q["ability"] == ORDERING:
        out["ordering"] = ordering_scores(rubric, align_events(rubric, response.split("\n"), ask))
    return out


def ability_means(rows: list[tuple[str, str, float]]) -> dict:
    by = defaultdict(lambda: defaultdict(list))
    for cid, ability, s in rows:
        by[ability][cid].append(s)
    return {a: sum(sum(v) / len(v) for v in c.values()) / len(c) for a, c in by.items()}


def overall(rows: list[tuple[str, str, float]]) -> float | None:
    m = ability_means(rows)
    return round(sum(m.values()) / len(m), 4) if m else None


def summarise(scored: list[dict], arm: str, judge: str) -> dict:
    rows = [r for r in scored if r["arm"] == arm and r["judge"] == judge and r.get("score") is not None]
    nug = [(r["conversation_id"], r["ability"], r["score"]) for r in rows]
    paper = [(r["conversation_id"], r["ability"], r["ordering"]["tau_norm"] if r["ability"] == ORDERING and r.get("ordering")
              else r["score"]) for r in rows]
    withq = [(r["conversation_id"], r["ability"], r["score_with_question"]) for r in rows if r.get("score_with_question") is not None]
    return {"questions": len(rows), "overall": overall(nug), "overall_paper_metric": overall(paper),
            "overall_with_question": overall(withq),
            "by_ability": {k: round(v, 4) for k, v in sorted(ability_means(nug).items())},
            "abilities_covered": len(ability_means(nug))}


def agreement(scored: list[dict], judges: tuple[str, str] = ("claude", "codex")) -> dict:
    by = defaultdict(dict)
    for r in scored:
        if r.get("verdicts") is not None:
            by[(r["arm"], r["conversation_id"], r["ability"], r["question_index"])][r["judge"]] = r
    pairs = [v for v in by.values() if all(j in v for j in judges)]
    same = total = 0
    diffs = []
    for v in pairs:
        a, b = v[judges[0]], v[judges[1]]
        for x, y in zip(a["verdicts"], b["verdicts"]):
            total += 1
            same += x == y
        diffs.append(abs(a["score"] - b["score"]))
    return {"questions_judged_by_both": len(pairs), "nuggets": total,
            "nugget_verdict_agreement": round(same / total, 3) if total else None,
            "mean_abs_question_score_diff": round(sum(diffs) / len(diffs), 3) if diffs else None}


# ----- run ------------------------------------------------------------------------------
def select(qs: list[dict], conversations: list[str] | None, abilities: list[str] | None, limit: int | None) -> list[dict]:
    out = [q for q in qs if (not conversations or q["conversation_id"] in conversations)
           and (not abilities or q["ability"] in abilities)]
    out.sort(key=lambda q: (int(q["conversation_id"]), ABILITIES.index(q["ability"]) if q["ability"] in ABILITIES else 99,
                            q["question_index"]))
    return out[:limit] if limit else out


def run(paths: BeamPaths, keystore, arms=("A", "C"), conversations=None, abilities=None, limit=None, model="sonnet",
        judges=("claude", "codex"), judge_models: dict | None = None, answer_budget=1.0, workers=2, dry_run=False,
        backend=None, judge_backends: dict | None = None, arm_c_answer=None, build_c=None, with_question_pass=True) -> dict:
    """Answer and score a selection of BEAM questions. Prints and returns scores only."""
    from . import clis, crypto
    from .runner import ClaudeCLI

    qs = select(load_questions(paths), conversations, abilities, limit)
    cids = sorted({q["conversation_id"] for q in qs}, key=int)
    plan = {"questions": len(qs), "conversations": cids, "arms": list(arms), "judges": list(judges), "answer_model": model,
            "nuggets": sum(len(q["rubric"]) for q in qs)}
    if dry_run:
        return {**plan, "dry_run": True}
    stamp = dt.datetime.now().strftime("%Y-%m-%d-%H%M%S")
    run_dir = paths.runs / stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    backend = backend or ClaudeCLI()
    build_info, answers, meter = {}, {}, {}
    if "A" in arms:
        t = time.time()
        build_info["A"] = {cid: build_brain_store(paths, cid) for cid in cids}
        tasks = [q for q in qs]

        def do(q):
            return q, answer_arm_a(backend, paths, q, run_dir, model, answer_budget)

        from .runner import guard
        with ThreadPoolExecutor(max_workers=workers) as ex:
            for q, res in ex.map(do, tasks):
                problem = guard("A", res)
                if problem:
                    raise SystemExit(f"Tool guard failed on BEAM arm A: {problem}. Nothing was scored.")
                answers[("A", key_of(q))] = {"text": res.get("text", ""), "error": res.get("error"), "turns": res.get("turns"),
                                             "cost_usd": res.get("cost_usd"), "seconds": res.get("seconds")}
        meter["A"] = {"cost_usd": round(sum(a.get("cost_usd") or 0 for k, a in answers.items() if k[0] == "A"), 4),
                      "seconds": round(time.time() - t)}
    if "C" in arms:
        from . import arm_c
        t = time.time()
        build_info["C"], c_answers, meter["C"] = (arm_c_answer or arm_c.beam_arm_c)(paths, qs, cids, model=model,
                                                                                     run_dir=run_dir, build=build_c)
        for k, v in c_answers.items():
            answers[("C", k)] = v
        meter["C"]["seconds"] = round(time.time() - t)
    # Judge every answer with every judge, one nugget per call.
    jm = judge_models or {}
    scored, judge_meter = [], {}
    for jname in judges:
        jb = (judge_backends or {}).get(jname) or clis.make(jname, jm.get(jname), cwd=run_dir / f"judge-{jname}")
        ask = Asker(jb)
        for (arm, k), a in sorted(answers.items()):
            q = next(q for q in qs if key_of(q) == k)
            row = {"arm": arm, "judge": jname, "conversation_id": q["conversation_id"], "ability": q["ability"],
                   "question_index": q["question_index"]}
            try:
                row.update(score_question(q, a.get("text") or "", ask, with_question_pass))
            except (JudgeError, ValueError) as exc:
                row.update(score=None, judge_error=type(exc).__name__)
            scored.append(row)
        judge_meter[jname] = {"calls": ask.calls, "cost_usd": round(ask.cost, 4), "tokens": ask.tokens,
                              "seconds": round(ask.seconds, 1)}
    summary = {arm: {j: summarise(scored, arm, j) for j in judges} for arm in arms}
    result = {"stamp": stamp, "benchmark": "BEAM", "scale": paths.scale, "revision": REVISION, "plan": plan,
              "limited": bool(limit or conversations or abilities), "summary": summary,
              "judge_agreement": {arm: agreement([r for r in scored if r["arm"] == arm], tuple(judges)) for arm in arms}
              if len(judges) == 2 else None,
              "answer_meter": meter, "judge_meter": judge_meter, "builds": build_info,
              "unanswered": {arm: sum(1 for (a, _), v in answers.items() if a == arm and (v.get("error") or not v.get("text")))
                             for arm in arms},
              "published_reference": PUBLISHED, "comparable_with_published": False,
              "wall_seconds": round(time.time() - t0),
              "rows": [{k: r.get(k) for k in ("arm", "judge", "conversation_id", "ability", "question_index", "score",
                                               "score_with_question", "judge_error")} for r in scored]}
    key = keystore.get_or_create()
    (run_dir / "details.enc").write_bytes(crypto.seal(json.dumps(
        {"answers": {f"{a}:{k}": v for (a, k), v in answers.items()}, "scored": scored}).encode(), key))
    paths.results.mkdir(parents=True, exist_ok=True)
    (paths.results / f"{stamp}.json").write_text(json.dumps(result, indent=2))
    return result


def key_of(q: dict) -> str:
    return f"{q['conversation_id']}:{q['ability']}:{q['question_index']}"
