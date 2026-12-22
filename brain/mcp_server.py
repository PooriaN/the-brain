"""Local stdio MCP server for The Brain (standard library only).

Protocol: newline-delimited JSON-RPC 2.0 on stdin/stdout; logs go to stderr.
Every write goes through the governed service with actor kind "agent", so an agent
cannot accept or reject records; reviews are a user action through the CLI.
"""

from __future__ import annotations

import json
import os
import sys
import traceback

from . import engine
from .service import Brain, StoreError, ValidationFailed

SERVER_INFO = {"name": "the-brain", "version": "0.1.0-m1a"}
DEFAULT_PROTOCOL = "2025-06-18"

INSTRUCTIONS = """The Brain is the user's unified professional knowledge store. Workflow when the user provides a file:
1. brain_add_source with the local path (origin_kind user_supplied unless you generated it).
2. brain_read_passages to read it; brain_search for related existing knowledge.
3. Draft records (claim, definition, assumption, argument) that keep scope, qualifications, exact evidence passages and rationale. If rationale is unknown, set rationale.status "missing"; never invent it. Mark what the source states vs what you infer vs what you propose (attribution).
4. brain_submit_change with base_revision from brain_status. Use status draft for routine capture; needs_review plus review_question only for consequential ambiguity.
Records whose evidence is synthetic_fixture are invented test material; never present them as real. Before using a conclusion in an answer, call brain_context to retrieve its definitions, assumptions, qualifications and gaps. Cite passage IDs."""

TOOLS = [
    {
        "name": "brain_status",
        "description": "Current revision (use as base_revision), counts, items needing review, and whether the store has out-of-band edits.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "brain_add_source",
        "description": "Preserve a local file as a source (hash, original bytes, extracted passages). Idempotent: the same bytes return the existing source.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute local file path"},
                "title": {"type": "string"},
                "origin_kind": {"type": "string", "enum": ["user_supplied", "project_document", "assistant_generated", "external"]},
                "origin_uri": {"type": "string"},
                "note": {"type": "string"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "brain_read_passages",
        "description": "Read a source's extracted passages in order, with stable passage IDs for citation.",
        "inputSchema": {
            "type": "object",
            "properties": {"source_id": {"type": "string"}, "start": {"type": "integer", "default": 1}, "count": {"type": "integer", "default": 40}},
            "required": ["source_id"],
        },
    },
    {
        "name": "brain_search",
        "description": "Search passages, records and articles across the whole Brain, by words and also by meaning when embeddings are configured. Pass source_ids only when the task is explicitly restricted to those sources.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "types": {"type": "array", "items": {"type": "string", "enum": ["passage", "record", "article"]}},
                "source_ids": {"type": "array", "items": {"type": "string"}},
                "limit": {"type": "integer", "default": 10},
            },
            "required": ["query"],
        },
    },
    {
        "name": "brain_get",
        "description": "Get one item by ID: record (clm-/arg-/def-/asm-), article (art-), source (src-) or passage (src-...:pN).",
        "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]},
    },
    {
        "name": "brain_context",
        "description": "Everything needed to use a record correctly: its evidence passages, assumptions, dependencies, definitions, qualifying or contradicting records, and gaps such as missing rationale or a basis that changed.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "string"}, "depth": {"type": "integer", "default": 2}},
            "required": ["id"],
        },
    },
    {
        "name": "brain_submit_change",
        "description": (
            "Atomically publish typed knowledge changes. change = {op_id, base_revision, summary, rationale:{status,text}, operations:[...]}. "
            "Operations: {op:'put_record', record:{id, kind: claim|argument|definition|assumption|requirement|estimate|rule, status: draft|needs_review, attribution: source_states|inferred|proposed, "
            "scope, statement|term+meaning|conclusion+premises+inference, qualifications:[], evidence:[{passage, quote}], rationale:{status: documented|reconstructed|missing, text}, "
            "relations:[{type: supports|contradicts|depends_on|assumes|uses_definition|qualifies|refines|supersedes|related, target}], review_question, collection}}. "
            "Kind fields: requirement statement+scope_status(in_scope|out_of_scope|to_be_decided); estimate requirement(req- id)+phase+value+unit(person_day|hour)+scenario(base|low|high)+estimate_type(estimate|allowance|actual|approved_budget); "
            "rule statement+applicability+agreement{status: agreed|candidate, participants, authority, evidence:[{passage, quote}]}. Changes to an accepted record are held as a proposal until the user accepts. "
            "{op:'put_article', article:{id:'art-...', title, status, body (Markdown citing [[src-...:pN]] or [[clm-...]])}}, {op:'set_status', id, status:'superseded'|'needs_review'|'draft'}. "
            "Reusing an op_id with the same payload returns the original receipt."
        ),
        "inputSchema": {"type": "object", "properties": {"change": {"type": "object"}}, "required": ["change"]},
    },
    {
        "name": "brain_save_draft",
        "description": "Save a change as an offline draft when this writer is not the current authority (brain_submit_change returns not_authority). The authority replays drafts later, re-checking for conflicts.",
        "inputSchema": {"type": "object", "properties": {"change": {"type": "object"}}, "required": ["change"]},
    },
    {
        "name": "brain_dependents",
        "description": "Records that rely on the given record as an assumption, dependency, definition or premise.",
        "inputSchema": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]},
    },
    {
        "name": "brain_feedback",
        "description": "Record user feedback or an observed mistake against items, to start an investigation (not to rewrite anything).",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string"}, "targets": {"type": "array", "items": {"type": "string"}}, "kind": {"type": "string"}},
            "required": ["text"],
        },
    },
]

# The statement layer (D-053, D-055): read-only questions over derived, draft statements.
STATEMENT_TOOLS = {"brain_statements_current": "current", "brain_statements_replaced": "replaced", "brain_statements_contradicts": "contradicts"}
_Q = {"type": "object", "properties": {"query": {"type": "string", "description": "A subject, a property key, a statement id (stm-...) or words of a statement"}}, "required": ["query"]}
TOOLS += [
    {"name": "brain_statements_current", "description": "What is current about X: draft statements that still hold, those replaced and by what, those contested, and what was only wanted or proposed. Cites passage ids.", "inputSchema": _Q},
    {"name": "brain_statements_replaced", "description": "What replaced Y: the chain of later statements that superseded it, ending at the current one. Cites passage ids.", "inputSchema": _Q},
    {"name": "brain_statements_contradicts", "description": "What contradicts Z: statement pairs that conflict, with the reason and whether it was computed or adjudicated. Cites passage ids.", "inputSchema": _Q},
]


class Server:
    def __init__(self, brain: Brain | None = None):
        self.brain = brain or Brain()
        self.agent = {"kind": "agent", "name": "mcp-client"}

    def call(self, name: str, a: dict):
        b = self.brain
        if name == "brain_status":
            return b.status()
        if name == "brain_add_source":
            return b.add_source(path=a["path"], title=a.get("title"), origin_kind=a.get("origin_kind", "user_supplied"), origin_uri=a.get("origin_uri"), note=a.get("note"), actor=self.agent)
        if name == "brain_read_passages":
            return b.read_passages(a["source_id"], int(a.get("start", 1)), min(int(a.get("count", 40)), 200))
        if name == "brain_search":
            eng = engine.select(b)
            # With an embedding backend configured, search by meaning and words together (hybrid).
            if os.environ.get("BRAIN_EMBEDDINGS", "none") != "none" and not a.get("source_ids"):
                return eng.semantic_search(a["query"], None, int(a.get("limit", 10)), a.get("types"))
            return eng.search(a["query"], a.get("types"), a.get("source_ids"), int(a.get("limit", 10)))
        if name == "brain_get":
            return b.get(a["id"])
        if name == "brain_context":
            return engine.select(b).context(a["id"], int(a.get("depth", 2)))
        if name == "brain_submit_change":
            change = a["change"]
            if isinstance(change, str):
                change = json.loads(change)
            return b.submit_change(change, self.agent)
        if name == "brain_save_draft":
            change = a["change"]
            if isinstance(change, str):
                change = json.loads(change)
            return b.save_draft(change, self.agent)
        if name == "brain_dependents":
            return {"id": a["id"], "dependents": engine.select(b).dependents(a["id"])}
        if name == "brain_feedback":
            return b.add_feedback(a["text"], a.get("targets"), self.agent, a.get("kind", "remark"))
        if name in STATEMENT_TOOLS:
            from .statements import retrieve

            return retrieve.ask(b.snapshot(), STATEMENT_TOOLS[name], a["query"])
        raise KeyError(f"unknown tool {name}")

    def handle(self, msg: dict) -> dict | None:
        method, mid = msg.get("method"), msg.get("id")
        if mid is None:
            return None  # notification
        try:
            if method == "initialize":
                version = (msg.get("params") or {}).get("protocolVersion") or DEFAULT_PROTOCOL
                result = {"protocolVersion": version, "capabilities": {"tools": {"listChanged": False}}, "serverInfo": SERVER_INFO, "instructions": INSTRUCTIONS}
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                p = msg.get("params") or {}
                try:
                    out = self.call(p.get("name"), p.get("arguments") or {})
                    result = {"content": [{"type": "text", "text": json.dumps(out, indent=2, ensure_ascii=False)}], "isError": False}
                except ValidationFailed as e:
                    result = {"content": [{"type": "text", "text": json.dumps({"error": e.code, "errors": e.errors}, indent=2)}], "isError": True}
                except (StoreError, KeyError, ValueError, FileNotFoundError, json.JSONDecodeError) as e:
                    result = {"content": [{"type": "text", "text": json.dumps({"error": getattr(e, "code", type(e).__name__), "message": str(e)}, indent=2)}], "isError": True}
            else:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}}
            return {"jsonrpc": "2.0", "id": mid, "result": result}
        except Exception as e:  # pragma: no cover - defensive
            traceback.print_exc(file=sys.stderr)
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": str(e)}}


def main() -> None:
    server = Server()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}) + "\n")
            sys.stdout.flush()
            continue
        resp = server.handle(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
