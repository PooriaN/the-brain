"""Load the synthetic portal fixture into a Brain store.

Everything here is invented test material (origin_kind synthetic_fixture). It exercises
requirements, typed estimates, a generated workbook and reusable-rule agreement without
inventing a real client commitment. Records are submitted through the governed service.
"""

from __future__ import annotations

from pathlib import Path

from brain.service import Brain

HERE = Path(__file__).resolve().parent
COLLECTION = "synthetic-portal"
ARTEFACT = "xls-synthetic-portal"
SCOPE = "Synthetic client portal proposal, phase one (fixture)"


def load(brain: Brain, actor: dict | None = None) -> dict:
    actor = actor or {"kind": "agent", "name": "fixture-loader"}
    rfp = brain.add_source(path=str(HERE / "synthetic-portal-rfp.md"), title="Synthetic RFP: client self-service portal", origin_kind="synthetic_fixture", actor=actor)["source_id"]
    ws = brain.add_source(path=str(HERE / "synthetic-estimation-workshop.md"), title="Synthetic estimation workshop transcript", origin_kind="synthetic_fixture", actor=actor)["source_id"]
    R = lambda n: {"passage": f"{rfp}:p{n}"}  # noqa: E731
    T = lambda n, q=None: {"passage": f"{ws}:p{n}", **({"quote": q} if q else {})}  # noqa: E731

    def req(rid, n, statement, status, t, quote, rationale):
        return {
            "id": rid, "kind": "requirement", "status": "draft", "attribution": "source_states", "scope": SCOPE,
            "collection": COLLECTION, "statement": statement, "scope_status": status,
            "rationale": rationale, "qualifications": [], "evidence": [R(n), T(t, quote)], "relations": [],
        }

    def est(eid, rid, phase, value, scenario, t, quote, rationale, qualifications=()):
        return {
            "id": eid, "kind": "estimate", "status": "draft", "attribution": "source_states", "scope": SCOPE,
            "collection": COLLECTION, "requirement": rid, "phase": phase, "value": value, "unit": "person_day",
            "scenario": scenario, "estimate_type": "estimate", "rationale": rationale,
            "qualifications": list(qualifications), "evidence": [T(t, quote)], "relations": [],
        }

    missing = {"status": "missing"}
    records = [
        req("req-sso", 4, "Customers log in with single sign-on through the client's identity provider.", "in_scope", 4, "Single sign-on is in scope.", missing),
        req("req-invoices", 5, "Customers view and download invoices from the last 24 months.", "in_scope", 5, "Invoices are in scope.", missing),
        req("req-live-chat", 6, "The portal offers live chat with support agents.", "out_of_scope", 6, "Live chat is out of scope for phase one",
            {"status": "documented", "text": "The client keeps their existing support tool."}),
        req("req-accessibility", 7, "All pages meet WCAG 2.1 AA.", "in_scope", 7, "Accessibility is five person-days", missing),
        req("req-languages", 8, "The portal is available in Dutch, French and English.", "to_be_decided", 8, "mark languages as to be decided",
            {"status": "documented", "text": "Unknown whether French is needed at launch."}),
        est("est-sso-build", "req-sso", "build", 6, "base", 4, "six person-days of build", missing),
        est("est-sso-test", "req-sso", "test", 2, "base", 4, "two person-days of testing", missing),
        est("est-invoices-build", "req-invoices", "build", 4, "base", 5, "four person-days of build",
            {"status": "documented", "text": "Invoices are read from the client's billing API."},
            ["Assumes the billing API already exposes the PDFs."]),
        est("est-invoices-test", "req-invoices", "test", 1, "base", 5, "one person-day of testing", missing),
        est("est-a11y-build", "req-accessibility", "build", 5, "base", 7, "five person-days of build as the base case", missing),
        est("est-a11y-build-high", "req-accessibility", "build", 8, "high", 7, "The high case is eight",
            {"status": "documented", "text": "Applies if the client's design system is not accessible."}),
        {
            "id": "rul-sso-testing-minimum", "kind": "rule", "status": "draft", "attribution": "source_states",
            "scope": "Team estimation practice (fixture)", "statement": "Budget at least two person-days of testing for any single sign-on integration with an existing identity provider.",
            "applicability": "Single sign-on integrations with an identity provider the client already runs. Not for building a new identity provider.",
            "agreement": {
                "status": "agreed", "participants": ["Ana", "Ben", "Chloe"], "authority": "Ana, delivery lead and decision owner for estimates",
                "evidence": [T(9, "we budget at least two person-days of testing"), T(10, "Agreed."), T(11, "Agreed."), T(12, "I confirm that as our standard")],
            },
            "rationale": missing, "qualifications": [], "evidence": [T(9)], "relations": [{"type": "related", "target": "est-sso-test"}],
        },
        {
            "id": "rul-integration-buffer", "kind": "rule", "status": "draft", "attribution": "proposed",
            "scope": "Team estimation practice (fixture)", "statement": "Add a twenty percent buffer to integration estimates.",
            "applicability": "Unclear: suggested in passing without scope or agreement.",
            "agreement": {"status": "candidate", "participants": ["Chloe"], "evidence": [T(13), T(14, "Not sure")]},
            "rationale": missing, "qualifications": ["Suggested once, not agreed; Ben was unsure."], "evidence": [T(13)], "relations": [],
        },
    ]
    snap = brain.snapshot()
    receipt = brain.submit_change(
        {
            "op_id": "fixture-synthetic-portal-1",
            "base_revision": snap.rev,
            "summary": "Synthetic portal fixture: requirements, estimates, rules and workbook definition",
            "rationale": {"status": "documented", "text": "Synthetic evaluation material for M1b (BUILD_PLAN item 6 and D-019)."},
            "operations": [{"op": "put_record", "record": r} for r in records]
            + [{"op": "put_artefact", "artefact": {"id": ARTEFACT, "renderer": "requirements-effort-v1", "title": "Synthetic portal: requirements and effort", "collection": COLLECTION}}],
        },
        actor,
    )
    return {"rfp": rfp, "workshop": ws, "receipt": receipt}
