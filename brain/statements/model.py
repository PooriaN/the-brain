"""The statement contract: kinds, relations, identities, attribution and validation.

Validation checks structure, attribution and evidence. It does not establish that a
statement is true; that is what review, the audit and the benchmark are for.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date

from .. import conversation as conversation_mod
from .. import quotes

# Statement kinds, ported from auto-ontology (conversations/semantic/extract.py,
# Apache-2.0, commit 2c485bed). "object" is not a kind here: things are subjects.
KINDS = ("fact", "preference", "event", "state", "target", "proposed", "request")
# Statements about a value that was never the value: a goal, a suggestion, an ask.
# They never enter a revision chain (a 60 ms goal beside a measured 180 ms is not the
# figure changing).
UNREALISED_KINDS = ("target", "proposed", "request")
POLARITIES = ("affirms", "denies")

# Relation types between statements. "source supersedes target": source is the later
# reading that replaced target. "source precedes target": source happened first.
# "source restates target": source repeats target's value later. "source qualifies
# target": source narrows or conditions target. "contradicts" is symmetric in meaning.
RELATION_TYPES = ("supersedes", "contradicts", "precedes", "restates", "qualifies")
ANTISYMMETRIC = ("supersedes", "precedes", "restates")
# derived: computed in code from keys, time and polarity. adjudicated: a model read
# both statements and gave a reason.
BASES = ("derived", "adjudicated")

SPEAKERS = (conversation_mod.USER, conversation_mod.ASSISTANT, conversation_mod.AGENT, conversation_mod.SUMMARY, "Document")
STATEMENT_ID_RE = re.compile(r"^stm-[0-9a-f]{12}$")
RELATION_ID_RE = re.compile(r"^rel-[0-9a-f]{12}$")
RUN_RE = re.compile(r"^r[0-9a-f]{10}$")
SUBJECT_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,60}$")
KEY_RE = re.compile(r"^[a-z0-9][a-z0-9_]{0,60}$")
TURN_HEADING_RE = re.compile(r"^Turn (\d+): (User|Assistant|Agent message|Context summary) \(([^)]*)\)\s*$")
EXTRACTOR_VERSION = "1"
VERIFIED_GRADES = ("exact", "normalised")


# ----- normalisation (ported: extract.normalise_name) ------------------------

def normalise_name(name: str) -> str:
    stripped = re.sub(r"[^a-z0-9]+", " ", (name or "").casefold())
    return re.sub(r"\s+", " ", stripped).strip()


def subject_slug(name: str) -> str:
    return normalise_name(name).replace(" ", "-")[:61].strip("-")


def key_slug(name: str) -> str:
    return normalise_name(name).replace(" ", "_")[:61].strip("_")


def norm_value(value: str) -> str:
    # Signs and punctuation kept: -5 and 5, or <30 and 30, are two readings.
    return " ".join((value or "").casefold().split())


_ISO = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})")
_MONTHS = {m: i for i, names in enumerate((("january", "jan"), ("february", "feb"), ("march", "mar"), ("april", "apr"), ("may",),
                                           ("june", "jun"), ("july", "jul"), ("august", "aug"), ("september", "sep", "sept"),
                                           ("october", "oct"), ("november", "nov"), ("december", "dec")), start=1) for m in names}
_WORDED = re.compile(r"([A-Za-z]{3,9})[\s\-/]+(\d{1,2})(?:st|nd|rd|th)?[\s\-,/]+(\d{4})")
_DAY_FIRST = re.compile(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9}),?\s+(\d{4})")


def parse_date(value: str | None) -> date | None:
    """A date from ISO, 'March 10 2024' or '10 March 2024' form, or None (ported: extract.parse_date)."""
    if not value:
        return None
    text = str(value).strip()
    try:
        if m := _ISO.search(text):
            return date(*(int(x) for x in m.groups()))
        if m := _DAY_FIRST.search(text):
            day, name, year = m.groups()
        elif m := _WORDED.search(text):
            name, day, year = m.groups()
        else:
            return None
        month = _MONTHS.get(name.casefold(), 0)
        return date(int(year), month, int(day)) if month else None
    except ValueError:
        return None


# ----- identities -------------------------------------------------------------

def _h(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def statement_id(source_id: str, passage: str, quote: str, value: str = "", polarity: str = "affirms", kind: str = "") -> str:
    """Deterministic from what the source fixes (passage, quote, value, polarity, kind), not from
    the model's wording or its property key, so a re-run or a key merge keeps the id."""
    q, _ = quotes.normalise(quote)
    return "stm-" + _h(source_id, passage, q, norm_value(value), polarity, kind)[:12]


def relation_id(rtype: str, source: str, target: str) -> str:
    ends = sorted((source, target)) if rtype == "contradicts" else [source, target]
    return "rel-" + _h(rtype, *ends)[:12]


def run_key(source_id: str, extraction: str, producer: dict) -> str:
    """One extraction run: source, passage extraction and producer (extractor, backend, model, prompt)."""
    return "r" + _h(source_id, extraction, producer)[:10]


def quote_sha256(quote: str) -> str:
    q, _ = quotes.normalise(quote or "")
    return hashlib.sha256(q.encode()).hexdigest()


# ----- attribution: computed from the source, never taken from the model ---------

def turn_of(passage: dict) -> dict | None:
    """The turn a conversation passage belongs to: number, speaker and timestamp."""
    hp = passage.get("heading_path") or []
    # v4 adds "Pasted content" / "Typed text" subheadings under a turn, so look at any depth.
    heading = conversation_mod.turn_heading(hp)
    m = TURN_HEADING_RE.match(heading) if heading else None
    if not m:
        return None
    stamp = m.group(3).replace(" UTC", "").strip()
    return {"turn": int(m.group(1)), "speaker": m.group(2), "said_on": stamp or None,
            "pasted": conversation_mod.PASTED in hp}


def attribution(passage: dict, source_meta: dict) -> dict:
    """Who said a passage and when, from the passage heading and the source's capture metadata.

    Speaker labels v2 and later (D-048) say who produced each turn. Transcripts imported
    before v2 label every non-assistant turn "User", so their speaker is reported with
    basis turn_heading_v1 and is weaker evidence of the user's own words.
    """
    t = turn_of(passage)
    if source_meta.get("origin", {}).get("kind") == "conversation" and t:
        # The labelling version is recorded as is: v1 labelled every non-assistant turn
        # "User"; v2 and later label who produced each turn. Only a "Turn N: User"
        # heading is ever read as the user's own words.
        v = int((source_meta.get("capture") or {}).get("speaker_labels", 1) or 1)
        basis = f"turn_heading_v{v}"
        out = {"speaker": t["speaker"], "speaker_basis": basis, "turn": t["turn"], "said_on": t["said_on"]}
        if t.get("pasted"):
            out["pasted"] = True  # pasted material: the user confirms authorship on review (D-048)
        return out
    received = (source_meta.get("received") or "")[:10] or None
    return {"speaker": "Document", "speaker_basis": "source_origin", "turn": None, "said_on": received}


def users_own_words(passage: dict, quote: str) -> bool:
    """The quote is in the user's own words: outside any lines they quoted with '>'."""
    own = conversation_mod.unquoted(passage.get("text", ""))
    return quotes.at_least(quotes.grade(quote, own), "normalised")


# ----- validation --------------------------------------------------------------

def validate_statement(st: dict) -> list[str]:
    errs: list[str] = []
    sid = st.get("id", "?")
    if not STATEMENT_ID_RE.match(str(st.get("id", ""))):
        errs.append(f"{sid}: id must look like stm-<12 hex>")
    if st.get("kind") not in KINDS:
        errs.append(f"{sid}: kind must be one of {list(KINDS)}")
    if not str(st.get("text", "")).strip():
        errs.append(f"{sid}: text is required")
    if st.get("polarity") not in POLARITIES:
        errs.append(f"{sid}: polarity must be affirms or denies")
    if st.get("speaker") not in SPEAKERS:
        errs.append(f"{sid}: speaker must be one of {list(SPEAKERS)}")
    subs = st.get("subjects")
    if not isinstance(subs, list) or not all(isinstance(s, str) and SUBJECT_RE.match(s) for s in subs):
        errs.append(f"{sid}: subjects must be a list of slugs")
    key, value = st.get("key", ""), st.get("value", "")
    if key and not KEY_RE.match(key):
        errs.append(f"{sid}: key must be lower_snake_case")
    if bool(key) != bool(str(value).strip()) and st.get("polarity") == "affirms":
        errs.append(f"{sid}: key and value go together")
    if st.get("occurred_on") and parse_date(st["occurred_on"]) is None:
        errs.append(f"{sid}: occurred_on must be an ISO date")
    ev = st.get("evidence")
    if not isinstance(ev, list) or not ev:
        errs.append(f"{sid}: at least one evidence passage with a quote is required")
    else:
        for e in ev:
            if not isinstance(e, dict) or not e.get("passage") or not str(e.get("quote", "")).strip():
                errs.append(f"{sid}: evidence entries need passage and quote")
            elif e.get("grade") not in ("exact", "normalised", "fuzzy"):
                errs.append(f"{sid}: evidence grade must be exact, normalised or fuzzy (unmatched quotes are dropped)")
    return errs


def validate_relation(rel: dict, ids: set[str]) -> list[str]:
    errs: list[str] = []
    rid = rel.get("id", "?")
    if not RELATION_ID_RE.match(str(rel.get("id", ""))):
        errs.append(f"{rid}: id must look like rel-<12 hex>")
    if rel.get("type") not in RELATION_TYPES:
        errs.append(f"{rid}: type must be one of {list(RELATION_TYPES)}")
    if rel.get("basis") not in BASES:
        errs.append(f"{rid}: basis must be derived or adjudicated")
    for end in ("source", "target"):
        if rel.get(end) not in ids:
            errs.append(f"{rid}: {end} {rel.get(end)} is not a statement of this set")
    if rel.get("source") == rel.get("target"):
        errs.append(f"{rid}: a statement cannot relate to itself")
    if not str(rel.get("reason", "")).strip():
        errs.append(f"{rid}: reason is required")
    return errs
