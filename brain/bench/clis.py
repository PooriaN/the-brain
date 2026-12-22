"""Plain text-in, text-out model calls through the two CLIs allowed by D-054.

Both backends run with no tools, no MCP servers and no session persistence, from a
working directory outside the repository. They return the reply text plus metering
(USD cost where the CLI reports it, tokens, seconds). Nothing here prints prompts or
replies.

- ClaudeText: `claude -p` with built-in tools switched off and a neutral system prompt.
- CodexText: `codex exec` in a read-only sandbox, ephemeral, ignoring the user's
  config (so no user MCP servers load). Codex is an agent and could still run a
  read-only shell command; every call reports how many commands it ran so callers
  can refuse a judgement that looked anything up.

Usage limits: a call that fails because the subscription's usage limit was reached is
not returned as an error. The process-wide GATE waits until the limit resets (the reset
time is parsed from the message where possible, otherwise it backs off up to 30
minutes at a time) and the call is retried. The total wait is capped (12 hours by
default); once the cap is spent, limit failures are returned as `usage_limit` errors
and GATE.exhausted is set, so a long run can stop cleanly and resume later. Every wait
is appended to the gate's log (times and durations only, never prompts).
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

CLAUDE_BIN = os.environ.get("BRAIN_CLAUDE_BIN") or str(Path.home() / ".local" / "bin" / "claude")
CODEX_BIN = os.environ.get("BRAIN_CODEX_BIN") or str(Path.home() / ".local" / "bin" / "codex")
NEUTRAL_SYSTEM = ("You are a language model answering through an API. Follow the instructions in the user message exactly. "
                  "You have no tools; never claim to have looked anything up.")


# ----- usage limits ----------------------------------------------------------------
LIMIT_RX = re.compile(r"usage limit|limit reached|hit your [\w -]{0,20}limit|limit will reset|out of (?:extra )?usage|"
                      r"rate[ _-]?limit|too many requests|quota exceeded", re.I)


def is_limit_message(text: str | None) -> bool:
    """A usage or rate limit, not a spending cap or a context-length error."""
    t = str(text or "")
    # Not a spending cap, a context error, or a monthly spend limit / exhausted credits (no reset to wait for).
    return bool(LIMIT_RX.search(t)) and not re.search(r"budget|context (?:length|window|limit)|too long|spend limit|"
                                                      r"usage credits", t, re.I)


_UNITS = {"d": 86400, "h": 3600, "m": 60, "s": 1}
_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_REL = re.compile(r"(?:try again|resets?|reset|available again)\s+in\s+((?:\d+\s*(?:days?|d|hours?|hrs?|h|minutes?|mins?|m|"
                  r"seconds?|secs?|s)\b[\s,]*(?:and\s+)?)+)", re.I)
_ABS = re.compile(r"(?:resets?|reset|try again|available again)\s+(?:at\s+|on\s+)?"
                  r"(?:(?P<mon>jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?,?\s*"
                  r"(?:(?P<year>\d{4}),?\s*)?(?:at\s+)?)?"
                  r"(?P<h>\d{1,2})(?::(?P<mi>\d{2}))?\s*(?P<ap>[ap]\.?\s?m\.?)?"
                  r"(?:\s*\((?P<tz>[A-Za-z_]+(?:/[A-Za-z_+-]+)+|UTC)\))?", re.I)


def parse_reset(text: str | None, now: float) -> float | None:
    """The epoch second a limit message says the limit resets, or None."""
    t = str(text or "")
    m = re.search(r"\|(\d{10})\b", t)
    if m:
        return float(m.group(1))
    m = _REL.search(t)
    if m:
        secs = sum(int(n) * _UNITS[u[0].lower()] for n, u in re.findall(r"(\d+)\s*([a-zA-Z]+)", m.group(1)))
        return now + secs if secs else None
    m = _ABS.search(t)
    if not m or not (m.group("ap") or m.group("mi")):
        return None
    hour, minute = int(m.group("h")), int(m.group("mi") or 0)
    ap = (m.group("ap") or "").lower().replace(".", "").replace(" ", "")
    if ap:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if ap == "pm" else 0)
    if hour > 23 or minute > 59:
        return None
    tz = None
    if m.group("tz"):
        try:
            from zoneinfo import ZoneInfo
            tz = ZoneInfo(m.group("tz"))
        except Exception:  # noqa: BLE001  (unknown zone: read as local time)
            tz = None
    base = dt.datetime.fromtimestamp(now, tz) if tz else dt.datetime.fromtimestamp(now).astimezone()
    if m.group("mon"):
        year = int(m.group("year") or base.year)
        try:
            when = base.replace(year=year, month=_MONTHS[m.group("mon")[:3].lower()], day=int(m.group("day")), hour=hour,
                                minute=minute, second=0, microsecond=0)
        except ValueError:
            return None
        if not m.group("year") and when.timestamp() < now - 86400:
            when = when.replace(year=year + 1)
        return when.timestamp()
    when = base.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if when.timestamp() <= now:
        when += dt.timedelta(days=1)
    return when.timestamp()


class LimitGate:
    """Waits out usage limits for every CLI call in the process, within one total cap.

    Each backend ("claude", "codex") has its own resume time: threads that hit the same
    limit wait for the same reset, and only the first one adds to the total. Without a
    parsable reset time the wait backs off 5, 10, 20, then 30 minutes at a time.
    """

    def __init__(self, cap_seconds: float = 12 * 3600, step_seconds: float = 1800, first_backoff: float = 300,
                 grace_seconds: float = 60, clock=time.time, sleep=time.sleep, log_path: Path | None = None):
        self.cap, self.step, self.first, self.grace = cap_seconds, step_seconds, first_backoff, grace_seconds
        self.clock, self.sleep, self.log_path = clock, sleep, log_path
        self.lock = threading.Lock()
        self.until: dict[str, float] = {}
        self.backoff: dict[str, int] = {}
        self.waited = 0.0
        self.waits = 0
        self.exhausted = False

    def configure(self, cap_seconds: float | None = None, log_path: Path | None = None) -> None:
        with self.lock:
            if cap_seconds is not None:
                self.cap = cap_seconds
            if log_path is not None:
                self.log_path = Path(log_path)

    def _log(self, event: dict) -> None:
        if self.log_path:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.log_path, "a") as fh:
                fh.write(json.dumps({"at": dt.datetime.now().isoformat(timespec="seconds"), **event}) + "\n")

    def note_success(self, name: str) -> None:
        self.backoff.pop(name, None)

    def wait(self, name: str, message: str | None) -> bool:
        """Sleep until the limit should have reset. False (and no sleep) once the cap is spent."""
        with self.lock:
            if self.exhausted:
                return False
            now = self.clock()
            target = self.until.get(name, 0.0)
            if target <= now:
                reset = parse_reset(message, now)
                if reset and reset > now:
                    target, basis = reset + self.grace, "reset time"
                else:
                    n = self.backoff.get(name, 0)
                    self.backoff[name] = n + 1
                    target, basis = now + min(self.step, self.first * 2 ** n), "backoff"
                extra = target - now
                if self.waited + extra > self.cap:
                    self.exhausted = True
                    self._log({"event": "usage_limit_cap_reached", "backend": name, "needed_seconds": round(extra),
                               "total_waited_seconds": round(self.waited), "cap_seconds": round(self.cap)})
                    return False
                self.waited += extra
                self.waits += 1
                self.until[name] = target
                self._log({"event": "usage_limit_wait", "backend": name, "basis": basis, "wait_seconds": round(extra),
                           "until": dt.datetime.fromtimestamp(target).isoformat(timespec="seconds"),
                           "total_waited_seconds": round(self.waited)})
        while (left := target - self.clock()) > 0:
            self.sleep(min(left, 60))
        return True

    def summary(self) -> dict:
        return {"waits": self.waits, "total_waited_seconds": round(self.waited), "cap_seconds": round(self.cap),
                "exhausted": self.exhausted}


GATE = LimitGate()


def with_limit_retry(name: str, call):
    """Run `call()` (a CLI call returning a result dict) until it is not a usage-limit failure or the gate gives up."""
    while True:
        res = call()
        if res.get("error") == "usage_limit" and GATE.wait(name, res.get("limit_message")):
            continue
        if not res.get("error"):
            GATE.note_success(name)
        return res


def _clean_env() -> dict:
    return {k: v for k, v in os.environ.items() if not k.startswith(("BRAIN_", "OPENAI_", "ANTHROPIC_API"))}


class ClaudeText:
    name = "claude"

    def __init__(self, model: str = "sonnet", binary: str | None = None, budget: float = 1.0, timeout: int = 600,
                 cwd: Path | None = None, system: str = NEUTRAL_SYSTEM):
        self.model, self.budget, self.timeout, self.system = model, budget, timeout, system
        self.binary = binary or (CLAUDE_BIN if os.path.exists(CLAUDE_BIN) else shutil.which("claude") or "claude")
        self.cwd = Path(cwd) if cwd else Path.home() / ".brain-benchmark" / "cli-cwd"

    def command(self) -> list[str]:
        return [self.binary, "-p", "--output-format", "json", "--model", self.model, "--tools", "",
                "--strict-mcp-config", "--no-session-persistence", "--setting-sources", "local",
                "--permission-mode", "dontAsk", "--disable-slash-commands", "--system-prompt", self.system,
                "--max-budget-usd", f"{self.budget:.2f}"]

    def complete(self, prompt: str) -> dict:
        return with_limit_retry(self.name, lambda: self._once(prompt))

    def _once(self, prompt: str) -> dict:
        self.cwd.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        try:
            proc = subprocess.run(self.command(), input=prompt.encode(), capture_output=True, cwd=self.cwd,
                                  env=_clean_env(), timeout=self.timeout)
        except subprocess.TimeoutExpired:
            return {"text": "", "error": "timeout", "seconds": round(time.time() - t0, 1), "backend": self.name}
        return parse_claude(proc.stdout.decode(errors="replace"), proc.returncode, round(time.time() - t0, 1),
                            proc.stderr.decode(errors="replace"))


def claude_limit(result: dict, stderr: str = "") -> str | None:
    """The limit message if a Claude CLI result (or its stderr, when there is no result) reports a usage limit."""
    if result and result.get("is_error") and "budget" not in str(result.get("subtype") or ""):
        msg = str(result.get("result") or "")
        return msg[:500] if is_limit_message(msg) else None
    if not result and is_limit_message(stderr):
        return stderr.strip()[-500:]
    return None


def parse_claude(stdout: str, returncode: int, seconds: float, stderr: str = "") -> dict:
    try:
        d = json.loads(stdout.strip().splitlines()[-1]) if stdout.strip() else {}
    except (json.JSONDecodeError, IndexError):
        d = {}
    u = d.get("usage") or {}
    err = None
    limit = claude_limit(d, stderr)
    if limit:
        # The CLI reports a usage limit as an error result with the message as text.
        err = "usage_limit"
    elif not d:
        err = f"exit {returncode}"
    elif d.get("is_error"):
        err = d.get("subtype") or "error"
    return {"text": "" if err else (d.get("result") or ""), "error": err, "cost_usd": d.get("total_cost_usd") or 0.0,
            **({"limit_message": limit} if limit else {}),
            "seconds": seconds, "input_tokens": (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0)
            + (u.get("cache_creation_input_tokens") or 0), "output_tokens": u.get("output_tokens") or 0,
            "commands": 0, "backend": "claude"}


class CodexText:
    name = "codex"

    def __init__(self, model: str = "gpt-6.3-astra", binary: str | None = None, effort: str = "low", timeout: int = 600,
                 cwd: Path | None = None):
        self.model, self.effort, self.timeout = model, effort, timeout
        self.binary = binary or (CODEX_BIN if os.path.exists(CODEX_BIN) else shutil.which("codex") or "codex")
        self.cwd = Path(cwd) if cwd else Path.home() / ".brain-benchmark" / "cli-cwd" / "codex-empty"

    def command(self) -> list[str]:
        return [self.binary, "exec", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config", "--ignore-rules",
                "-m", self.model, "-c", f'model_reasoning_effort="{self.effort}"', "-s", "read-only",
                "-C", str(self.cwd), "--json", "-"]

    def complete(self, prompt: str) -> dict:
        return with_limit_retry(self.name, lambda: self._once(prompt))

    def _once(self, prompt: str) -> dict:
        self.cwd.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        try:
            proc = subprocess.run(self.command(), input=(NEUTRAL_SYSTEM + "\n\n" + prompt).encode(), capture_output=True,
                                  cwd=self.cwd, env=_clean_env(), timeout=self.timeout)
        except subprocess.TimeoutExpired:
            return {"text": "", "error": "timeout", "seconds": round(time.time() - t0, 1), "backend": self.name}
        return parse_codex(proc.stdout.decode(errors="replace"), proc.returncode, round(time.time() - t0, 1),
                           proc.stderr.decode(errors="replace"))


def parse_codex(stdout: str, returncode: int, seconds: float, stderr: str = "") -> dict:
    text, usage, commands, failed = "", {}, 0, None
    for line in stdout.splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        item = e.get("item") or {}
        if e.get("type") == "item.completed" and item.get("type") == "agent_message":
            text = item.get("text") or ""
        elif item.get("type") and item.get("type") not in ("agent_message", "reasoning") and e.get("type") == "item.completed":
            commands += 1  # command_execution, file reads, web search, MCP calls: anything that is not plain reasoning
        elif e.get("type") == "turn.completed":
            usage = e.get("usage") or {}
        elif e.get("type") in ("turn.failed", "error"):
            failed = str((e.get("error") or {}).get("message") or e.get("message") or "error")
    err, limit = None, None
    if failed:
        limit = failed[:500] if is_limit_message(failed) else None
        err = "usage_limit" if limit else "error"
    elif not text:
        limit = stderr.strip()[-500:] if is_limit_message(stderr) else None
        err = "usage_limit" if limit else f"exit {returncode}"
    return {"text": text if not err else "", "error": err, "cost_usd": None, "seconds": seconds,
            **({"limit_message": limit} if limit else {}),
            "input_tokens": usage.get("input_tokens") or 0, "output_tokens": (usage.get("output_tokens") or 0)
            + (usage.get("reasoning_output_tokens") or 0), "commands": commands, "backend": "codex"}


def make(name: str, model: str | None = None, **kw):
    if name == "claude":
        return ClaudeText(model=model or "sonnet", **kw)
    if name == "codex":
        return CodexText(model=model or "gpt-6.3-astra", **kw)
    raise ValueError(f"unknown CLI backend {name!r} (claude or codex)")
