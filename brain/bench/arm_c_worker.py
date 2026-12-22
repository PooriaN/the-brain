"""Arm C worker: runs inside the isolated reference environment (~/.brain-reference/venv).

Not imported by the Brain. The orchestrator (brain/bench/arm_c.py) starts it with the
reference interpreter, sets every POSTGRES_* and model variable explicitly (the model
endpoints point at the local CLI shim), sends one JSON request on stdin and reads one
JSON reply from the last line of stdout. Logging goes to a file named by the request,
never to the terminal, because the agent logs at INFO and may log question text.

Requests:
- {"cmd": "ingest", "root": dir, "scope": name, "ids": [...]}   writes turns and vectors
- {"cmd": "build", "scope": name, "id": conversation_id, "verify": bool, "subject_agent": bool}
- {"cmd": "answer", "scope": name, "questions": [{"key": k, "question": text}], "workers": n}
  replies {"answers": {k: {"text", "error", "seconds", "steps", "foreign": bool}}}
"""

from __future__ import annotations

import json
import logging
import os
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

EVAL_ROOT = os.path.expanduser("~/.brain-reference/auto-ontology-eval")


def _setup_logging(path: str | None, level: int = logging.INFO) -> None:
    logging.basicConfig(level=level, filename=path or os.devnull,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s", force=True)
    logging.getLogger("httpx").setLevel(logging.WARNING)


def ingest(req: dict) -> dict:
    if EVAL_ROOT not in sys.path:
        sys.path.insert(0, EVAL_ROOT)
    from auto_ontology_eval.ingestion.conversation_ingest import ingest_conversations

    t0 = time.time()
    n = ingest_conversations("chat", req["root"], scope=lambda _cid: req["scope"], ids=req.get("ids"), reset=True)
    return {"turns": n, "seconds": round(time.time() - t0, 1)}


def build(req: dict) -> dict:
    from auto_ontology.conversations.semantic.pipeline import populate_conversation_graph

    t0 = time.time()
    r = populate_conversation_graph(database_name=req["scope"], conversation_id=req["id"], relate=req.get("relate", True),
                                    reset_vectors=False, window_chars=int(req.get("window_chars", 12000)),
                                    check_against_turns=bool(req.get("verify", True)),
                                    subject_agent=bool(req.get("subject_agent", True)))
    return {"nodes": r.nodes, "things": r.things, "statements": r.statements, "knowledge_edges": r.knowledge_edges,
            "semantic_edges": r.semantic_edges, "derived_edges": r.derived_edges, "seconds": round(time.time() - t0, 1),
            "settings": {"verify": bool(req.get("verify", True)), "subject_agent": bool(req.get("subject_agent", True)),
                         "relate": req.get("relate", True), "window_chars": int(req.get("window_chars", 12000))}}


def _answer_one(question: str, scope: str, user: str) -> dict:
    import re

    from auto_ontology.retrieval.text_to_sql.main import get_agent_response_with_state
    from auto_ontology.retrieval.text_to_sql.state import AgentRequest

    t0 = time.time()
    try:
        out = get_agent_response_with_state(AgentRequest(user_id=user, question=question, calculation=False,
                                                         information=False, conversation=True,
                                                         path_state={"target_db": scope}, connectors=[], prediction=False))
    except Exception as exc:  # reported, never printed with the question
        return {"text": "", "error": type(exc).__name__, "seconds": round(time.time() - t0, 1), "steps": 0}
    ps = out.get("path_state") or {}
    traj = ps.get("react_trajectory") or []
    return {"text": (out.get("response") or "").strip(), "error": None, "seconds": round(time.time() - t0, 1),
            "steps": sum(1 for s in traj if s.get("role") == "tool"),
            "searched": sum(1 for s in traj if s.get("role") == "tool" and re.search(r"<turn\b", str(s.get("content") or "")))}


def answer(req: dict) -> dict:
    if EVAL_ROOT not in sys.path:
        sys.path.insert(0, EVAL_ROOT)
    from auto_ontology_eval.ingestion.conversation_ingest import EVAL_USER

    qs = req["questions"]
    with ThreadPoolExecutor(max_workers=max(1, int(req.get("workers", 2)))) as ex:
        res = list(ex.map(lambda q: _answer_one(q["question"], q.get("scope") or req["scope"], EVAL_USER), qs))
    return {"answers": {q["key"]: r for q, r in zip(qs, res)}}


def main() -> None:
    req = json.loads(sys.stdin.read())
    # Answering logs warnings only: question text must never reach a file in plain text.
    _setup_logging(req.get("log"), logging.WARNING if req.get("cmd") == "answer" else logging.INFO)
    try:
        out = {"ingest": ingest, "build": build, "answer": answer}[req["cmd"]](req)
        out["ok"] = True
    except Exception as exc:
        logging.getLogger("arm_c_worker").error("failed: %s", traceback.format_exc())
        out = {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:300]}"}
    sys.stdout.write("\n" + json.dumps(out) + "\n")


if __name__ == "__main__":
    main()
