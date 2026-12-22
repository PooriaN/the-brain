"""A local OpenAI-compatible endpoint that answers through the Codex or Claude Code CLI (D-054).

Auto Ontology expects OpenAI-compatible chat and embedding endpoints. This shim lets
its pipeline run unchanged against the CLIs, with no API keys and no other processor:

- POST /v1/chat/completions: the messages (system, user, assistant tool calls, tool
  results) are rendered into one prompt and sent to a text backend (clis.ClaudeText
  or clis.CodexText). Tool calling and structured output are emulated: the prompt
  lists the tools or the JSON Schema and asks for one JSON object back, which is
  parsed into `tool_calls` or JSON content. A reply that does not parse is retried
  once with a correction note, then reported as a 502 so the caller's own retry
  logic sees a failure rather than a fabricated answer.
- POST /v1/embeddings: neural embeddings from the local fastembed model the Brain
  uses (BAAI/bge-small-en-v1.5, 384 dimensions), served by a persistent worker under
  the extras interpreter (embed_worker.py). The model must already be cached: the
  worker runs offline and fails rather than download. "query" and "passage" inputs
  use the model's query and passage encodings. The hashed lexical embedding
  (feature-hashed words and word pairs) remains only as an explicit fallback
  (HashedEmbedder), recorded as a confound against arm C when used.
- GET /v1/models.

Binds to 127.0.0.1 only and requires a random bearer token. Request and reply
bodies are never logged. A ledger keeps call counts, seconds, tokens and USD per
phase so build cost and answer cost can be reported separately.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import secrets
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

EMBED_DIMS = 1024
TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")
STOP = frozenset("a an and are as at be by for from has have in is it its of on or that the this to was were will with".split())


# ----- embeddings -------------------------------------------------------------------
def hashed_embedding(text: str, dims: int = EMBED_DIMS) -> list[float]:
    words = [w for w in TOKEN_RE.findall((text or "").lower()) if w not in STOP]
    feats: dict[str, int] = {}
    for w in words:
        feats[w] = feats.get(w, 0) + 1
    for a, b in zip(words, words[1:]):
        k = a + " " + b
        feats[k] = feats.get(k, 0) + 1
    vec = [0.0] * dims
    for f, tf in feats.items():
        h = hashlib.blake2b(f.encode(), digest_size=8).digest()
        idx = int.from_bytes(h[:4], "big") % dims
        sign = 1.0 if h[4] & 1 else -1.0
        vec[idx] += sign * (1.0 + math.log(tf)) * (0.5 if " " in f else 1.0)
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0:
        vec[0] = 1.0  # a blank text still needs a valid unit vector
        return vec
    return [v / norm for v in vec]


class HashedEmbedder:
    """The explicit fallback: local, lexical, no model."""

    def __init__(self, dims: int = EMBED_DIMS):
        self.dims = dims
        self.model = "local-hashed"

    def start(self) -> int:
        return self.dims

    def stop(self) -> None:
        return None

    def embed(self, texts: list[str], input_type: str | None = None, dims: int | None = None) -> list[list[float]]:
        return [hashed_embedding(str(t), dims or self.dims) for t in texts]


class EmbedderUnavailable(RuntimeError):
    pass


FASTEMBED_MODEL = "BAAI/bge-small-en-v1.5"
EMBED_WORKER = Path(__file__).with_name("embed_worker.py")


def fastembed_cache() -> str:
    return os.environ.get("FASTEMBED_CACHE_PATH") or str(Path(tempfile.gettempdir()) / "fastembed_cache")


class FastEmbedder:
    """Neural embeddings from the Brain's local fastembed model, through one persistent worker process.

    `start()` launches the worker under the extras interpreter, loads the model offline
    and returns its dimension (probed, not assumed). Calls are serialised over one pipe.
    """

    def __init__(self, model: str = FASTEMBED_MODEL, python: str | None = None, cache_dir: str | None = None,
                 script: Path | str = EMBED_WORKER, timeout: float = 600):
        self.model, self.cache_dir, self.script, self.timeout = model, cache_dir or fastembed_cache(), str(script), timeout
        if python is None:
            from .. import extras
            python = extras.extras_python()
        self.python = python
        self.dims: int | None = None
        self.proc: subprocess.Popen | None = None
        self.lock = threading.RLock()

    def _ask(self, req: dict) -> dict:
        assert self.proc and self.proc.stdin and self.proc.stdout
        self.proc.stdin.write(json.dumps(req) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            raise EmbedderUnavailable(f"embedding worker exited (code {self.proc.poll()})")
        reply = json.loads(line)
        if not reply.get("ok"):
            raise EmbedderUnavailable(f"embedding worker: {reply.get('error')}")
        return reply

    def start(self) -> int:
        if self.proc is not None:
            return self.dims  # type: ignore[return-value]
        if not self.python or not Path(self.python).exists():
            raise EmbedderUnavailable("no extras interpreter (.venv-extras or BRAIN_EXTRAS_PYTHON) for fastembed")
        env = {k: os.environ[k] for k in ("PATH", "HOME", "TMPDIR", "LANG", "USER") if k in os.environ}
        env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1")
        self.proc = subprocess.Popen([self.python, "-I", self.script], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, env=env, text=True, bufsize=1)
        try:
            with self.lock:
                self.dims = int(self._ask({"cmd": "init", "model": self.model, "cache_dir": self.cache_dir})["dims"])
        except Exception:
            self.stop()
            raise
        return self.dims

    def stop(self) -> None:
        if self.proc is not None:
            try:
                self.proc.stdin.close()  # type: ignore[union-attr]
                self.proc.wait(timeout=10)
            except Exception:  # noqa: BLE001
                self.proc.kill()
                self.proc.wait()
            if self.proc.stdout:
                self.proc.stdout.close()
            self.proc = None

    def embed(self, texts: list[str], input_type: str | None = None, dims: int | None = None) -> list[list[float]]:
        if self.proc is None:
            self.start()
        if dims and dims != self.dims:
            raise EmbedderUnavailable(f"{self.model} gives {self.dims} dimensions, not {dims}")
        req = {"cmd": "embed", "texts": [str(t) for t in texts], "input_type": input_type}
        with self.lock:
            try:
                return self._ask(req)["vectors"]
            except (OSError, ValueError, EmbedderUnavailable):
                if self.proc is not None and self.proc.poll() is None:
                    raise  # the worker is alive and refused this request
            # The worker died: start a fresh one once and try again.
            self.stop()
            self.start()
            return self._ask(req)["vectors"]


def make_embedder(kind: str = "fastembed"):
    """'fastembed' (default, neural) or 'hashed' (the explicit fallback)."""
    if kind == "hashed":
        return HashedEmbedder()
    if kind == "fastembed":
        return FastEmbedder()
    raise ValueError(f"unknown embedder {kind!r} (fastembed or hashed)")


# ----- prompt rendering -------------------------------------------------------------
def _content_text(content) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(str(p.get("text", "")) if isinstance(p, dict) else str(p) for p in content)
    return str(content)


def render_messages(messages: list[dict]) -> str:
    out = []
    for m in messages:
        role = m.get("role")
        text = _content_text(m.get("content"))
        if role in ("system", "developer"):
            out.append(f"[system]\n{text}")
        elif role == "user":
            out.append(f"[user]\n{text}")
        elif role == "assistant":
            parts = [text] if text else []
            for tc in m.get("tool_calls") or []:
                fn = tc.get("function") or {}
                parts.append(f"(called tool {fn.get('name')} with arguments {fn.get('arguments')}; call id {tc.get('id')})")
            out.append("[assistant]\n" + "\n".join(parts))
        elif role == "tool":
            out.append(f"[tool result for call id {m.get('tool_call_id')}]\n{text}")
    return "\n\n".join(out)


def tool_mode(body: dict) -> tuple[list[dict], str | None, bool]:
    """(tools, forced tool name, a tool call is required)."""
    tools = [t.get("function") or t for t in (body.get("tools") or []) if (t.get("type") in (None, "function"))]
    choice = body.get("tool_choice")
    forced = None
    if isinstance(choice, dict):
        forced = (choice.get("function") or {}).get("name")
    required = bool(forced) or choice in ("required", "any")
    if len(tools) == 1 and choice in (None, "auto") and body.get("parallel_tool_calls") is not None:
        required = True
    if len(tools) == 1 and choice is None:
        # LangChain's function-calling structured output binds one tool and no tool_choice.
        required, forced = True, tools[0].get("name")
    if choice == "none":
        return [], None, False
    return tools, forced, required


def build_prompt(body: dict) -> tuple[str, str]:
    """The prompt for the CLI, and the reply mode: 'tools', 'json' or 'text'."""
    convo = render_messages(body.get("messages") or [])
    tools, forced, required = tool_mode(body)
    rf = body.get("response_format") or {}
    if tools:
        spec = "\n".join(f"- {t.get('name')}: {t.get('description', '').strip()}\n  arguments JSON Schema: "
                         f"{json.dumps(t.get('parameters') or {}, separators=(',', ':'))}" for t in tools)
        if forced:
            rule = f'You must call the tool "{forced}". Reply with exactly {{"tool_calls": [{{"name": "{forced}", "arguments": {{...}}}}]}}.'
        elif required:
            rule = 'You must call at least one tool. Reply with exactly {"tool_calls": [{"name": "<tool>", "arguments": {...}}]}.'
        else:
            rule = ('Either call one or more tools, replying with exactly {"tool_calls": [{"name": "<tool>", "arguments": {...}}]}, '
                    'or reply without a tool, with exactly {"content": "<your reply>"}.')
        instr = (f"Tools available to you:\n{spec}\n\n{rule}\nThe arguments must satisfy the tool's JSON Schema. "
                 "Reply with that one JSON object only: no prose, no code fence.")
        return f"{convo}\n\n[instructions for this reply]\n{instr}", "tools"
    if rf.get("type") == "json_schema":
        schema = (rf.get("json_schema") or {}).get("schema") or {}
        instr = ("Reply with one JSON object that satisfies this JSON Schema, and nothing else (no prose, no code fence):\n"
                 + json.dumps(schema, separators=(",", ":")))
        return f"{convo}\n\n[instructions for this reply]\n{instr}", "json"
    if rf.get("type") == "json_object":
        return f"{convo}\n\n[instructions for this reply]\nReply with one JSON object only.", "json"
    return f"{convo}\n\n[instructions for this reply]\nWrite the assistant's next message only.", "text"


def first_json(text: str):
    dec = json.JSONDecoder()
    t = (text or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    for i, ch in enumerate(t):
        if ch in "{[":
            try:
                obj, _ = dec.raw_decode(t[i:])
                return obj
            except json.JSONDecodeError:
                continue
    return None


def parse_reply(text: str, mode: str, body: dict) -> dict | None:
    """The assistant message for `text`, or None if it does not fit the mode."""
    if mode == "text":
        return {"role": "assistant", "content": text}
    obj = first_json(text)
    if mode == "json":
        return {"role": "assistant", "content": json.dumps(obj)} if isinstance(obj, (dict, list)) else None
    tools, forced, required = tool_mode(body)
    names = {t.get("name") for t in tools}
    if not isinstance(obj, dict):
        return None
    calls = obj.get("tool_calls")
    if isinstance(calls, dict):
        calls = [calls]
    if not calls and "name" in obj and "arguments" in obj:
        calls = [obj]
    if calls:
        out = []
        for c in calls:
            if not isinstance(c, dict) or c.get("name") not in names:
                return None
            if forced and c.get("name") != forced:
                return None
            args = c.get("arguments")
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    return None
            out.append({"id": "call_" + secrets.token_hex(8), "type": "function",
                        "function": {"name": c["name"], "arguments": json.dumps(args if args is not None else {})}})
        return {"role": "assistant", "content": None, "tool_calls": out}
    if required:
        return None
    if "content" in obj:
        return {"role": "assistant", "content": _content_text(obj.get("content"))}
    return None


# ----- ledger -----------------------------------------------------------------------
class Ledger:
    def __init__(self):
        self.lock = threading.Lock()
        self.phase = "default"
        self.data: dict[str, dict] = {}

    def set_phase(self, phase: str) -> None:
        with self.lock:
            self.phase = phase

    def add(self, res: dict, kind: str = "chat") -> None:
        with self.lock:
            d = self.data.setdefault(self.phase, {"calls": 0, "errors": 0, "retries": 0, "seconds": 0.0, "cost_usd": 0.0,
                                                  "input_tokens": 0, "output_tokens": 0, "embedding_requests": 0})
            if kind == "embed":
                d["embedding_requests"] += 1
                return
            if kind == "retry":
                d["retries"] += 1
            d["calls"] += 1
            d["errors"] += 1 if res.get("error") else 0
            d["seconds"] = round(d["seconds"] + (res.get("seconds") or 0), 1)
            d["cost_usd"] = round(d["cost_usd"] + (res.get("cost_usd") or 0), 4)
            d["input_tokens"] += res.get("input_tokens") or 0
            d["output_tokens"] += res.get("output_tokens") or 0

    def snapshot(self) -> dict:
        with self.lock:
            return json.loads(json.dumps(self.data))


# ----- server -----------------------------------------------------------------------
class Shim:
    """`Shim(backend).start()` returns the base URL; `.token` is the bearer token."""

    def __init__(self, backend, model_name: str = "openai/cli", port: int = 0, max_inflight: int = 6, embedder=None):
        self.backend, self.model_name = backend, model_name
        self.embedder = embedder if embedder is not None else FastEmbedder()
        self.token = secrets.token_hex(16)
        self.ledger = Ledger()
        self.slots = threading.BoundedSemaphore(max_inflight)
        shim = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):  # never log requests
                return

            def _send(self, code: int, obj: dict | None = None, raw: bytes | None = None, ctype="application/json"):
                data = raw if raw is not None else json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _authorised(self) -> bool:
                if self.headers.get("Authorization", "") != f"Bearer {shim.token}":
                    self._send(401, {"error": {"message": "unauthorised", "type": "auth"}})
                    return False
                return True

            def do_GET(self):
                if not self._authorised():
                    return
                if self.path.rstrip("/").endswith("/models"):
                    return self._send(200, {"object": "list", "data": [{"id": shim.model_name, "object": "model"}]})
                self._send(404, {"error": {"message": "not found"}})

            def do_POST(self):
                if not self._authorised():
                    return
                try:
                    body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                except json.JSONDecodeError:
                    return self._send(400, {"error": {"message": "bad JSON"}})
                path = self.path.rstrip("/")
                if path.endswith("/embeddings"):
                    try:
                        return self._send(200, shim.embeddings(body))
                    except Exception as exc:  # noqa: BLE001  (a reply, never a dropped connection)
                        return self._send(503, {"error": {"message": f"embeddings: {type(exc).__name__}: {str(exc)[:200]}",
                                                          "type": "shim_error"}})
                if path.endswith("/chat/completions"):
                    code, obj = shim.chat(body)
                    if code == 200 and body.get("stream"):
                        return self._send(200, raw=shim.as_stream(obj), ctype="text/event-stream")
                    return self._send(code, obj)
                self._send(404, {"error": {"message": "not found"}})

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.server.daemon_threads = True
        self.thread: threading.Thread | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}/v1"

    @property
    def dims(self) -> int:
        return self.embedder.dims

    def start(self) -> str:
        """Start the embedder (its dimension is then known as `.dims`) and the server."""
        self.embedder.start()
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return self.url

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.embedder.stop()

    def embeddings(self, body: dict) -> dict:
        inp = body.get("input")
        texts = [inp] if isinstance(inp, str) else list(inp or [])
        self.ledger.add({}, kind="embed")
        vecs = self.embedder.embed([str(t) for t in texts], input_type=body.get("input_type"),
                                   dims=int(body["dimensions"]) if body.get("dimensions") else None)
        return {"object": "list", "model": self.embedder.model,
                "data": [{"object": "embedding", "index": i, "embedding": v} for i, v in enumerate(vecs)],
                "usage": {"prompt_tokens": 0, "total_tokens": 0}}

    def chat(self, body: dict) -> tuple[int, dict]:
        prompt, mode = build_prompt(body)
        message, last = None, {}
        with self.slots:
            for attempt in range(2):
                res = self.backend.complete(prompt)
                self.ledger.add(res, kind="retry" if attempt else "chat")
                last = res
                if res.get("error"):
                    break
                message = parse_reply(res.get("text", ""), mode, body)
                if message is not None:
                    break
                prompt += ("\n\n[correction]\nYour previous reply could not be parsed. Reply again with the one JSON object "
                           "the instructions ask for and nothing else.")
        if message is None:
            code = 429 if last.get("error") == "usage_limit" else 502
            return code, {"error": {"message": f"CLI backend: {last.get('error') or 'unparseable reply'}", "type": "shim_error"}}
        finish = "tool_calls" if message.get("tool_calls") else "stop"
        pt, ct = last.get("input_tokens") or 0, last.get("output_tokens") or 0
        return 200, {"id": "chatcmpl-" + secrets.token_hex(8), "object": "chat.completion", "created": int(time.time()),
                     "model": body.get("model") or self.model_name,
                     "choices": [{"index": 0, "message": message, "finish_reason": finish, "logprobs": None}],
                     "usage": {"prompt_tokens": pt, "completion_tokens": ct, "total_tokens": pt + ct}}

    @staticmethod
    def as_stream(obj: dict) -> bytes:
        ch = obj["choices"][0]
        msg = ch["message"]
        delta = {"role": "assistant", "content": msg.get("content")}
        if msg.get("tool_calls"):
            delta["tool_calls"] = [{**tc, "index": i} for i, tc in enumerate(msg["tool_calls"])]
        chunks = [{"id": obj["id"], "object": "chat.completion.chunk", "created": obj["created"], "model": obj["model"],
                   "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                  {"id": obj["id"], "object": "chat.completion.chunk", "created": obj["created"], "model": obj["model"],
                   "choices": [{"index": 0, "delta": {}, "finish_reason": ch["finish_reason"]}], "usage": obj.get("usage")}]
        return b"".join(b"data: " + json.dumps(c).encode() + b"\n\n" for c in chunks) + b"data: [DONE]\n\n"
