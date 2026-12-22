"""Model backends for the statement layer (D-054): the Claude Code CLI or the Codex CLI.

No API keys and no other processors. Each call runs headless in an empty temporary
folder with no tools, so source text inside a prompt cannot make the model act. Tests
use FakeBackend. A backend returns the model's text; callers parse JSON from it with
parse_json, and a reply that cannot be parsed is an error, never an empty result.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


class BackendError(Exception):
    pass


class Backend:
    name = "base"
    model: str | None = None

    def complete(self, prompt: str) -> str:  # pragma: no cover
        raise NotImplementedError

    def describe(self) -> dict:
        return {"backend": self.name, "model": self.model or "default"}


def _child_env() -> dict:
    # A nested CLI must not believe it is running inside this session.
    return {k: v for k, v in os.environ.items() if not (k == "CLAUDECODE" or k.startswith("CLAUDE_CODE_"))}


class ClaudeCliBackend(Backend):
    """`claude -p --output-format json`, isolated as brain/support.py's judge is."""

    name = "claude-cli"

    def __init__(self, model: str | None = None, command: str | None = None, timeout: float = 600):
        self.command = command or os.environ.get("BRAIN_CLAUDE_CLI", "claude")
        self.model = model or os.environ.get("BRAIN_STATEMENTS_MODEL")
        self.timeout = timeout
        self.setting_sources = os.environ.get("BRAIN_CLAUDE_SETTING_SOURCES", "project,local")

    def complete(self, prompt: str) -> str:
        exe = shutil.which(self.command)
        if not exe:
            raise BackendError(f"Claude Code CLI not found ({self.command})")
        cmd = [exe, "-p", "--output-format", "json", "--strict-mcp-config", "--no-session-persistence",
               "--setting-sources", self.setting_sources, "--tools", ""] + (["--model", self.model] if self.model else [])
        try:
            with tempfile.TemporaryDirectory(prefix="brain-statements-") as cwd:
                proc = subprocess.run(cmd, input=prompt.encode(), capture_output=True, timeout=self.timeout, cwd=cwd, env=_child_env())
        except subprocess.TimeoutExpired as e:
            raise BackendError(f"Claude Code CLI timed out after {self.timeout} s") from e
        if proc.returncode != 0:
            raise BackendError(f"Claude Code CLI failed: {proc.stderr.decode(errors='replace')[-400:]}")
        try:
            env = json.loads(proc.stdout)
        except json.JSONDecodeError as e:
            raise BackendError("Claude Code CLI did not return JSON") from e
        if env.get("is_error"):
            raise BackendError(f"Claude Code CLI reported an error: {str(env.get('result'))[:300]}")
        used = env.get("model") or next(iter(env.get("modelUsage") or {}), None)
        if used and not self.model:
            self.model = used
        return str(env.get("result", ""))


class CodexCliBackend(Backend):
    """`codex exec`, read-only sandbox, ephemeral, in an empty folder, last message to a file."""

    name = "codex-cli"

    def __init__(self, model: str | None = None, command: str | None = None, timeout: float = 900):
        self.command = command or os.environ.get("BRAIN_CODEX_CLI", "codex")
        self.model = model or os.environ.get("BRAIN_STATEMENTS_MODEL")
        self.timeout = timeout

    def complete(self, prompt: str) -> str:
        exe = shutil.which(self.command)
        if not exe:
            raise BackendError(f"Codex CLI not found ({self.command})")
        with tempfile.TemporaryDirectory(prefix="brain-statements-") as cwd:
            last = Path(cwd) / "last-message.txt"
            work = Path(cwd) / "work"
            work.mkdir()
            cmd = [exe, "exec", "--sandbox", "read-only", "--skip-git-repo-check", "--ephemeral", "--ignore-rules",
                   "--color", "never", "-C", str(work), "-o", str(last)] + (["-m", self.model] if self.model else []) + ["-"]
            try:
                proc = subprocess.run(cmd, input=prompt.encode(), capture_output=True, timeout=self.timeout, cwd=str(work))
            except subprocess.TimeoutExpired as e:
                raise BackendError(f"Codex CLI timed out after {self.timeout} s") from e
            if proc.returncode != 0:
                raise BackendError(f"Codex CLI failed: {proc.stderr.decode(errors='replace')[-400:]}")
            if not last.exists():
                raise BackendError("Codex CLI wrote no final message")
            return last.read_text()


class FakeBackend(Backend):
    """Test backend: a function from prompt to reply, or a queue of replies."""

    name = "fake"

    def __init__(self, responder=None, replies: list[str] | None = None, model: str = "fake-1"):
        self.responder = responder
        self.replies = list(replies or [])
        self.model = model
        self.prompts: list[str] = []

    def complete(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.responder:
            return self.responder(prompt)
        if not self.replies:
            raise BackendError("fake backend has no reply left")
        return self.replies.pop(0)


BACKENDS = {"claude-cli": ClaudeCliBackend, "codex-cli": CodexCliBackend}


def get_backend(name: str | None = None, model: str | None = None) -> Backend:
    name = name or os.environ.get("BRAIN_STATEMENTS_BACKEND", "claude-cli")
    if name not in BACKENDS:
        raise KeyError(f"unknown backend {name}; known: {sorted(BACKENDS)}")
    return BACKENDS[name](model=model)


def parse_json(text: str):
    """The JSON object in a model reply: a fenced block, or the outermost braces."""
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    candidates = [m.group(1)] if m else []
    a, b = text.find("{"), text.rfind("}")
    if a >= 0 and b > a:
        candidates.append(text[a:b + 1])
    for c in candidates:
        try:
            return json.loads(c)
        except json.JSONDecodeError:
            continue
    raise BackendError(f"could not read JSON from the model reply: {text[:200]!r}")


def prompt_hash(*templates: str) -> str:
    return hashlib.sha256("\n\x00\n".join(templates).encode()).hexdigest()[:16]
