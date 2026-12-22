"""Turn a Claude Code session transcript into a citable Markdown source.

Only what was said is kept. Each turn is labelled by who actually produced it (D-048):

- "User": a message the person typed (origin kind "human").
- "Assistant": the main session's visible reply.
- "Agent message": a report from a subagent or another Claude session, delivered into
  the conversation as if it were a user turn. It is never the user's own words.
- "Context summary": a compaction summary written by the assistant.

Tool calls, tool results, task notifications, system reminders, injected skill text
and hidden reasoning are dropped. Each turn becomes its own heading, so every message
gets stable passage IDs. Lines the user quoted from an earlier reply keep their "> "
prefix; the validator does not accept quoted lines as the user's own words.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

SPEAKER_LABELS_VERSION = 4  # v3: a starting session's brief is an Agent message; v4: pastes get their own subheading
PASTED, TYPED = "Pasted content", "Typed text"  # neutral: a paste may be the user's own dictation
PASTE_RE = re.compile(r"\[pasted content\]\n(.*?)\n\[end of pasted content\]", re.S)
USER, ASSISTANT, AGENT, SUMMARY = "User", "Assistant", "Agent message", "Context summary"
USER_TURN_RE = re.compile(r"^Turn \d+: User \(")

DROP_TAGS = re.compile(
    r"<(system-reminder|command-[a-z]+|local-command-[a-z]+|bash-[a-z]+|task-notification|side-sessions-event)>.*?</\1>", re.S
)
PEER_PREFIX = re.compile(r"^\s*Another Claude session sent a message:\s*", re.S)
# The brief a starting session hands to a session it starts arrives as the first user-type
# entry, with no origin. It is the starting session's words, never the user's.
BRIEF_PREFIX = re.compile(r"^\s*Background \(from the session that started this one\)")
AGENT_TAG = re.compile(r"</?agent-message[^>]*>")


def _clean(text: str) -> str:
    text = DROP_TAGS.sub("", text)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    # Keep pasted content but drop the per-block ids in its tags.
    text = re.sub(r"<pasted_content id=\"[^\"]*\">", "[pasted content]\n", text)
    text = re.sub(r"</pasted_content[^>]*>", "\n[end of pasted content]", text)
    # Headings inside a message would break the one-heading-per-turn structure.
    text = re.sub(r"(?m)^#{1,6}\s+", "", text)
    return text.strip()


def _text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text")
    return ""


def speaker(entry: dict, raw: str, strict: bool = False) -> str | None:
    """Who produced a user-type entry, or None when it is system material to drop.

    strict: the transcript marks the person's turns with origin "human", so an entry
    without an origin cannot be theirs (it is a starting session's brief or similar)."""
    origin = entry.get("origin") or {}
    kind = origin.get("kind") if isinstance(origin, dict) else None
    if entry.get("isCompactSummary"):
        return SUMMARY
    if kind == "peer" or PEER_PREFIX.match(raw) or "<agent-message" in raw or BRIEF_PREFIX.match(_clean(raw)):
        return AGENT
    # Origin "human" is decisive: messages sent from the app or phone carry it and may also
    # carry hostSaysNotTyped, yet they are the person's own words.
    if kind == "human":
        return USER
    # Without an origin, host-injected turns (a side session's brief, resume notes) are not the person.
    if kind is None and (entry.get("hostSaysNotTyped") or entry.get("turnOrigin") not in (None, "human")):
        return AGENT
    if kind is not None:
        return None  # task notifications and other machine origins
    if strict:
        if entry.get("isMeta") or entry.get("sourceToolUseID") or entry.get("toolUseResult") is not None:
            return None
        return AGENT
    # Older transcripts carry no origin: fall back to the meta flag.
    if entry.get("isMeta") or entry.get("sourceToolUseID") or entry.get("toolUseResult") is not None:
        return None
    return USER


def turns(jsonl: Path) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    entries = []
    for line in Path(jsonl).read_text(encoding="utf-8").splitlines():
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    strict = any(isinstance(e.get("origin"), dict) and e["origin"].get("kind") == "human" for e in entries)
    for d in entries:
        if d.get("isSidechain"):
            continue
        t, msg = d.get("type"), d.get("message") or {}
        ts = (d.get("timestamp") or "")[:16].replace("T", " ")
        if t == "user":
            raw = _text_of(msg.get("content"))
            who = speaker(d, raw, strict)
            if who is None:
                continue
            if who == AGENT:
                raw = AGENT_TAG.sub("", PEER_PREFIX.sub("", raw))
            text = _clean(raw)
            if not text or text.startswith("[Request interrupted"):
                continue
            out.append((who, ts, text))
        elif t == "assistant":
            text = _clean("\n\n".join(c.get("text", "") for c in msg.get("content") or [] if isinstance(c, dict) and c.get("type") == "text"))
            if text:
                if out and out[-1][0] == ASSISTANT:
                    out[-1] = (ASSISTANT, out[-1][1], out[-1][2] + "\n\n" + text)
                else:
                    out.append((ASSISTANT, ts, text))
    return out


def to_markdown(jsonl: Path, title: str) -> tuple[str, int]:
    ts = turns(jsonl)
    out = [
        f"# {title}",
        "",
        f"Transcript of a Claude Code session, speaker labels v{SPEAKER_LABELS_VERSION}: User (typed by the person), "
        "Assistant, Agent message (a subagent or another session), Context summary. Tool activity omitted.",
    ]
    for i, (who, stamp, text) in enumerate(ts, 1):
        out += ["", f"## Turn {i}: {who} ({stamp} UTC)", ""]
        if who == USER and PASTE_RE.search(text):
            out += _split_pastes(text)
        else:
            out.append(text)
    return "\n".join(out) + "\n", len(ts)


def _split_pastes(text: str) -> list[str]:
    """A User turn with pasted material: each paste and each stretch of typed text gets a
    subheading, so a citation shows which it came from."""
    out, pos = [], 0
    for m in PASTE_RE.finditer(text):
        typed = text[pos : m.start()].strip()
        if typed:
            out += [f"### {TYPED}", "", typed, ""]
        out += [f"### {PASTED}", "", m.group(1).strip(), ""]
        pos = m.end()
    rest = text[pos:].strip()
    if rest:
        out += [f"### {TYPED}", "", rest, ""]
    return out


def turn_heading(heading_path: list[str]) -> str | None:
    """The 'Turn N: ...' heading a passage sits under, at any depth."""
    return next((h for h in heading_path if re.match(r"^Turn \d+: ", h)), None)


def unquoted(text: str) -> str:
    """The user's own words in a passage: lines they quoted with '>' removed."""
    return "\n".join(l for l in text.splitlines() if not l.lstrip().startswith(">"))
