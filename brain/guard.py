"""Intake guard (D-048): checks material before it enters the Brain.

Two kinds of finding:

- Secrets (keys, tokens, private keys, passwords in assignments). These are redacted
  automatically and the material is imported with a note: a secret never needs a
  decision, it just must not be stored.
- Work material (terms that suggest the user's employer or clients, which D-042 keeps
  out of this personal Brain). The material is held, not imported, until the user
  releases or discards it.

Work terms live in config/intake-guard.local.json, which is gitignored, so the list
itself never enters the store or the code history.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOCAL_CONFIG = PROJECT_ROOT / "config" / "intake-guard.local.json"

SECRET_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S)),
    ("Anthropic API key", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}")),
    ("OpenAI-style API key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{32,}")),
    ("OpenRouter key", re.compile(r"\bsk-or-v1-[A-Za-z0-9]{32,}")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr|github_pat)_[A-Za-z0-9_]{30,}")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}")),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("JSON web token", re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}")),
    ("password assignment", re.compile(r"(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|token)\s*[:=]\s*[\"']?(?!\*{3}|REDACTED|<)[^\s\"']{8,}")),
]


def load_config(path: Path | None = None) -> dict:
    p = path or LOCAL_CONFIG
    if p.exists():
        try:
            return json.loads(p.read_text())
        except json.JSONDecodeError:
            return {"work_terms": [], "error": f"{p} is not valid JSON"}
    return {"work_terms": []}


def redact_secrets(text: str) -> tuple[str, list[dict]]:
    found: list[dict] = []
    for label, pat in SECRET_PATTERNS:
        def sub(m, label=label):
            found.append({"type": label, "chars": len(m.group(0))})
            return f"[REDACTED {label}]"

        text = pat.sub(sub, text)
    return text, found


def work_hits(text: str, config: dict) -> list[dict]:
    hits = []
    for term in config.get("work_terms", []):
        n = len(re.findall(rf"(?i)(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", text))
        if n:
            hits.append({"term": term, "count": n})
    return hits


def check(text: str, config: dict | None = None) -> dict:
    """Return the redacted text, the secrets removed and any work-material hits.

    verdict is "pass" (clean or only secrets, which were redacted) or "hold" (work
    material found: the user decides).
    """
    cfg = config if config is not None else load_config()
    redacted, secrets = redact_secrets(text)
    hits = work_hits(redacted, cfg)
    threshold = int(cfg.get("hold_threshold", 1))
    held = sum(h["count"] for h in hits) >= threshold if hits else False
    return {"verdict": "hold" if held else "pass", "text": redacted, "secrets": secrets, "work_hits": hits}
