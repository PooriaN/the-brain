"""Record contracts for canonical knowledge.

Validation checks structure and references. It does not establish that a record is
true; evidence, review and evaluation do that.
"""

from __future__ import annotations

import re

KIND_PREFIX = {
    "claim": "clm", "argument": "arg", "definition": "def", "assumption": "asm", "requirement": "req", "estimate": "est", "rule": "rul",
    # Register kinds (D-030 to D-034): the curation registers of a knowledge space.
    "decision": "dec", "question": "qst", "risk": "rsk", "issue": "iss", "dependency": "dep", "lesson": "les",
    "roadmap_item": "rmp", "component": "cmp", "conflict": "cfl", "space": "spc",
    # Absorbed from the Compounding Engine (D-044)
    "convention": "cnv", "process": "prc",
}
PREFIX_KIND = {v: k for k, v in KIND_PREFIX.items()}

# draft: captured automatically and usable with that label.
# needs_review: consequential ambiguity; carries a review_question.
# accepted / rejected: set only by a user review.
# superseded: replaced by a newer record.
AGENT_STATUSES = {"draft", "needs_review", "superseded"}
USER_STATUSES = {"accepted", "rejected"}
STATUSES = AGENT_STATUSES | USER_STATUSES

ATTRIBUTION = {
    "source_states": "What a source explicitly states.",
    "inferred": "What we infer by combining sources.",
    "proposed": "A new application or proposal.",
}
RATIONALE_STATUS = {"documented", "reconstructed", "missing"}
RELATION_TYPES = {
    "supports",
    "contradicts",
    "depends_on",
    "assumes",
    "uses_definition",
    "qualifies",
    "refines",
    "supersedes",
    "related",
    # Register links
    "implements",  # component -> requirement
    "delivers",  # roadmap item -> requirement or component
    "verifies",  # test or evidence record -> requirement
    "mitigates",  # decision, roadmap item or component -> risk
    "threatens",  # risk -> component, requirement or roadmap item
    "resolves",  # decision -> question, issue or conflict
    "blocks",  # issue, dependency or question -> roadmap item
    "part_of",  # entry -> space, or component -> component
    "affects",  # generic impact
    "raises",  # anything -> question or risk it gave rise to
    "derived_from",  # register entry -> research or record it came from
}
SCOPE_STATUS = {"in_scope", "out_of_scope", "to_be_decided"}
ESTIMATE_UNITS = {"person_day", "hour"}
ESTIMATE_SCENARIOS = {"base", "low", "high"}
ESTIMATE_TYPES = {"estimate", "allowance", "actual", "approved_budget"}
RULE_STATUS_NEEDS_AGREEMENT = True

# Lifecycle state per register kind. This is separate from the review `status`:
# `state` says where the thing itself stands (a risk is open, a question answered);
# `status` says whether the record was captured, needs review or was reviewed by the user.
REGISTER_STATES = {
    "decision": {"proposed", "accepted", "superseded", "reversed"},
    "question": {"open", "answered", "dropped"},
    "risk": {"open", "mitigating", "mitigated", "accepted", "closed"},
    "issue": {"open", "resolved"},
    "dependency": {"candidate", "active", "retired"},
    "lesson": {"captured", "applied"},
    "roadmap_item": {"candidate", "planned", "in_progress", "done", "dropped"},
    "component": {"planned", "building", "built", "retired"},
    "conflict": {"open", "resolved", "accepted_tension"},
    "space": {"active", "archived"},
    "convention": {"active", "retired"},
    "process": {"recorded", "skill_candidate", "skill_built", "retired"},
}
OPTIONAL_STATES = {
    "assumption": {"unverified", "verified", "disproved"},
    "requirement": {"proposed", "accepted", "met", "dropped"},
}
# Who made a decision. A decision the user stated in conversation is user_stated even
# though the record itself was transcribed by an agent and is not yet user-reviewed.
DECISION_AUTHORITY = {"user_stated", "working_default", "agent_proposed"}
LEVELS = {"low", "medium", "high"}

# Relations whose targets are part of the basis needed to use a record correctly.
BASIS_RELATIONS = {"depends_on", "assumes", "uses_definition"}

ID_RE = re.compile(r"^(clm|arg|def|asm|req|est|rul|dec|qst|rsk|iss|dep|les|rmp|cmp|cfl|spc|cnv|prc)-[a-z0-9][a-z0-9-]{0,60}$")
ARTICLE_ID_RE = re.compile(r"^art-[a-z0-9][a-z0-9-]{0,60}$")
PASSAGE_RE = re.compile(r"^(src-[0-9a-f]{12}):p(\d+)$")
OP_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{3,100}$")
CITE_RE = re.compile(r"\[\[((?:src-[0-9a-f]{12}:p\d+)|(?:(?:clm|arg|def|asm|req|est|rul|dec|qst|rsk|iss|dep|les|rmp|cmp|cfl|spc|cnv|prc|art)-[a-z0-9-]+))\]\]")


def validate_record(rec: dict) -> list[str]:
    errs: list[str] = []
    rid = rec.get("id", "")
    kind = rec.get("kind")
    if kind not in KIND_PREFIX:
        return [f"kind must be one of {sorted(KIND_PREFIX)}"]
    if not ID_RE.match(rid) or not rid.startswith(KIND_PREFIX[kind] + "-"):
        errs.append(f"id '{rid}' must look like '{KIND_PREFIX[kind]}-short-slug'")
    if rec.get("status") not in STATUSES:
        errs.append(f"status must be one of {sorted(STATUSES)}")
    if rec.get("status") == "needs_review" and not rec.get("review_question"):
        errs.append("needs_review requires review_question")
    if rec.get("attribution") not in ATTRIBUTION:
        errs.append(f"attribution must be one of {sorted(ATTRIBUTION)}")
    if "scope" not in rec or not isinstance(rec.get("scope"), str) or not rec["scope"].strip():
        errs.append("scope is required; use 'unspecified' if the source gives none")
    rat = rec.get("rationale")
    if not isinstance(rat, dict) or rat.get("status") not in RATIONALE_STATUS:
        errs.append("rationale.status must be documented, reconstructed or missing (missing must be explicit)")
    elif rat["status"] != "missing" and not str(rat.get("text", "")).strip():
        errs.append("rationale.text is required unless rationale.status is missing")
    for field in ("qualifications", "evidence", "relations"):
        if not isinstance(rec.get(field, []), list):
            errs.append(f"{field} must be a list")
    for ev in rec.get("evidence", []):
        if not isinstance(ev, dict) or not PASSAGE_RE.match(str(ev.get("passage", ""))):
            errs.append(f"evidence entry {ev!r} needs passage like 'src-<12 hex>:p<n>'")
    if rec.get("attribution") == "source_states" and not rec.get("evidence"):
        errs.append("attribution source_states requires at least one evidence passage")
    for rel in rec.get("relations", []):
        if not isinstance(rel, dict) or rel.get("type") not in RELATION_TYPES or not rel.get("target"):
            errs.append(f"relation {rel!r} needs type in {sorted(RELATION_TYPES)} and a target id")
    if kind in ("claim", "assumption") and not str(rec.get("statement", "")).strip():
        errs.append(f"{kind} requires statement")
    if kind == "definition" and not (str(rec.get("term", "")).strip() and str(rec.get("meaning", "")).strip()):
        errs.append("definition requires term and meaning")
    if kind == "requirement":
        if not str(rec.get("statement", "")).strip():
            errs.append("requirement requires statement")
        if rec.get("scope_status") not in SCOPE_STATUS:
            errs.append(f"requirement scope_status must be one of {sorted(SCOPE_STATUS)}")
    if kind == "estimate":
        # F-017: a number never travels without its unit, scenario, type and subject.
        if not str(rec.get("requirement", "")).startswith("req-"):
            errs.append("estimate requires requirement (a req- id)")
        if not str(rec.get("phase", "")).strip():
            errs.append("estimate requires phase")
        v = rec.get("value")
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
            errs.append("estimate value must be a non-negative number")
        if rec.get("unit") not in ESTIMATE_UNITS:
            errs.append(f"estimate unit must be one of {sorted(ESTIMATE_UNITS)}")
        if rec.get("scenario") not in ESTIMATE_SCENARIOS:
            errs.append(f"estimate scenario must be one of {sorted(ESTIMATE_SCENARIOS)}")
        if rec.get("estimate_type") not in ESTIMATE_TYPES:
            errs.append(f"estimate_type must be one of {sorted(ESTIMATE_TYPES)}")
    if kind == "rule":
        if not str(rec.get("statement", "")).strip():
            errs.append("rule requires statement")
        if not str(rec.get("applicability", "")).strip():
            errs.append("rule requires applicability: when the rule applies and when it does not")
        agr = rec.get("agreement")
        if not isinstance(agr, dict) or agr.get("status") not in ("agreed", "candidate"):
            errs.append("rule requires agreement.status agreed or candidate")
        elif agr["status"] == "agreed":
            # D-019: an agreed rule needs attributed participants, decision authority and the passages recording the agreement.
            if not agr.get("participants") or not str(agr.get("authority", "")).strip() or not agr.get("evidence"):
                errs.append("an agreed rule needs agreement.participants, agreement.authority and agreement.evidence passages")
            for ev in agr.get("evidence", []):
                if not isinstance(ev, dict) or not PASSAGE_RE.match(str(ev.get("passage", ""))):
                    errs.append(f"agreement evidence {ev!r} needs a passage id")
    if kind in REGISTER_STATES:
        if kind == "space":
            if not str(rec.get("title", "")).strip() or not str(rec.get("space_type", "")).strip():
                errs.append("space requires title and space_type")
        elif not str(rec.get("statement", "")).strip():
            errs.append(f"{kind} requires statement")
        if rec.get("state") not in REGISTER_STATES[kind]:
            errs.append(f"{kind} state must be one of {sorted(REGISTER_STATES[kind])}")
    if kind in OPTIONAL_STATES and "state" in rec and rec["state"] not in OPTIONAL_STATES[kind]:
        errs.append(f"{kind} state must be one of {sorted(OPTIONAL_STATES[kind])}")
    if kind == "decision" and rec.get("authority") not in DECISION_AUTHORITY:
        errs.append(f"decision authority must be one of {sorted(DECISION_AUTHORITY)}")
    if kind == "risk":
        for f in ("likelihood", "impact"):
            if rec.get(f) not in LEVELS:
                errs.append(f"risk {f} must be one of {sorted(LEVELS)}")
    if kind == "conflict" and len(rec.get("between") or []) < 2:
        errs.append("conflict requires between: at least two record ids")
    if "space" in rec and not str(rec["space"]).startswith("spc-"):
        errs.append("space must be a spc- id")
    if kind == "argument":
        if not rec.get("conclusion"):
            errs.append("argument requires conclusion (a record id)")
        if not isinstance(rec.get("premises"), list) or not rec.get("premises"):
            errs.append("argument requires premises (record ids)")
        if not str(rec.get("inference", "")).strip():
            errs.append("argument requires inference: why the conclusion follows")
    return errs


def record_refs(rec: dict) -> set[str]:
    refs = {r["target"] for r in rec.get("relations", []) if isinstance(r, dict) and r.get("target")}
    if rec.get("kind") == "argument":
        refs |= set(rec.get("premises", [])) | {rec.get("conclusion")}
    if rec.get("kind") == "estimate":
        refs.add(rec.get("requirement"))
    if rec.get("kind") == "conflict":
        refs |= set(rec.get("between") or [])
    if rec.get("space"):
        refs.add(rec["space"])
    refs.discard(None)
    return refs


def record_text(rec: dict) -> str:
    """Searchable text for a record."""
    parts = [rec.get(k, "") for k in ("external_id", "title", "statement", "term", "meaning", "inference", "scope", "applicability", "phase", "scope_status", "state", "mitigation", "milestone", "space_type")]
    parts += rec.get("capabilities", [])
    if rec.get("kind") == "estimate":
        parts.append(f"{rec.get('value')} {rec.get('unit')} {rec.get('scenario')} {rec.get('estimate_type')}")
    parts += rec.get("qualifications", []) + rec.get("objections", [])
    rat = rec.get("rationale") or {}
    parts.append(rat.get("text", ""))
    return "\n".join(str(p) for p in parts if p)


def record_label(rec: dict) -> str:
    if rec.get("kind") == "definition":
        return f"{rec.get('term')}: {rec.get('meaning')}"
    if rec.get("kind") == "estimate":
        unit = str(rec.get("unit", "")).replace("_", "-") + "s"
        return f"{rec.get('requirement')} {rec.get('phase')}: {rec.get('value')} {unit} ({rec.get('scenario')} {rec.get('estimate_type')})"
    if rec.get("kind") == "requirement":
        return f"{rec.get('statement')} [{rec.get('scope_status')}]"
    label = rec.get("title") or rec.get("statement") or rec.get("inference") or rec["id"]
    if rec.get("external_id"):
        label = f"{rec['external_id']} {label}"
    return label
