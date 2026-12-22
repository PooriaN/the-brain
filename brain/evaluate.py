"""Fixed evaluation questions for M1a.

These are deterministic retrieval and structure checks. They do not grade the quality
of a written answer; that is judged in session and reported separately.
"""

from __future__ import annotations

import json
from pathlib import Path

from .index import Index, context
from .service import Brain


def run(brain: Brain, path: Path) -> dict:
    cases = json.loads(Path(path).read_text())["cases"]
    idx = Index(brain)
    results = []
    for c in cases:
        ok, detail = False, ""
        if c["type"] == "retrieval":
            res = idx.search(c["query"], c.get("types"), c.get("source_ids"), c.get("k", 5))
            got = [r["id"] for r in res["results"]]
            hit = [e for e in c["expect_any"] if e in got]
            ok = bool(hit)
            if c.get("expect_none"):
                bad = [e for e in c["expect_none"] if e in got]
                ok = ok and not bad
            detail = f"top {c.get('k', 5)}: {got}"
        elif c["type"] == "context":
            ctx = context(brain, c["root"], c.get("depth", 2))
            have = {r["id"] for r in ctx["records"]}
            missing = [e for e in c["expect_included"] if e not in have]
            gaps_ok = all(any(g.startswith(x) for g in ctx["gaps"]) for x in c.get("expect_gaps", []))
            ok = not missing and gaps_ok
            detail = f"missing {missing}" if missing else f"gaps {ctx['gaps']}"
        elif c["type"] == "basis_change":
            before = context(brain, c["root"], c.get("depth", 2))
            after = context(brain, c["root"], c.get("depth", 2), status_overrides=c["override"])
            ok = before["basis_ok"] and not after["basis_ok"]
            detail = f"before basis_ok={before['basis_ok']}, after={after['basis_ok']}: {after['warnings']}"
        results.append({"id": c["id"], "question": c["question"], "type": c["type"], "passed": ok, "detail": detail})
    return {"passed": sum(r["passed"] for r in results), "total": len(results), "results": results}
