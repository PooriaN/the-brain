"""Generated human artefacts (D-018, WD-008): requirement/effort workbooks.

Canonical records are the authority. A workbook is rendered from one revision, read back
by an independent reader, recalculated by LibreOffice, exported to PDF for a visual check,
and only then swapped in. A failed render keeps the last valid workbook and records the
revision still waiting. A scoped change check compares what actually changed in the
workbook with what the canonical change should have changed. An edited workbook never
overwrites the records: its differences become review proposals.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import tempfile
from pathlib import Path

from . import office, schema, xlsx_read, xlsx_write
from .service import PROJECT_ROOT, Brain, StoreError, ValidationFailed, now_iso

RENDERER = "requirements-effort-v1"
ARTEFACT_ID_RE = re.compile(r"^xls-[a-z0-9][a-z0-9-]{0,60}$")

REQ_HEADERS = ["ID", "Requirement", "Scope status", "Rationale", "Base estimate (person-days)", "Evidence"]
EST_HEADERS = ["ID", "Requirement", "Phase", "Scenario", "Value", "Unit", "Type", "Basis"]
SUMMARY_MEASURES = [
    ("In-scope requirements", 'COUNTIF(Requirements!C:C,"in_scope")'),
    ("Out-of-scope requirements", 'COUNTIF(Requirements!C:C,"out_of_scope")'),
    ("To-be-decided requirements", 'COUNTIF(Requirements!C:C,"to_be_decided")'),
    ("Base effort in scope (person-days)", 'SUMIFS(Requirements!E:E,Requirements!C:C,"in_scope")'),
]
# Which record field each editable column comes from. Everything else is derived or metadata.
DIRECT_FIELDS = {
    "Requirements": {"Requirement": "statement", "Scope status": "scope_status", "Rationale": "rationale", "Evidence": "evidence"},
    "Estimates": {"Requirement": "requirement", "Phase": "phase", "Scenario": "scenario", "Value": "value", "Unit": "unit", "Type": "estimate_type", "Basis": "rationale"},
}
DERIVED = {("Requirements", "Base estimate (person-days)"), ("Summary", "Value")}
RECONCILABLE = {
    "Requirements": {"Requirement": "statement", "Scope status": "scope_status"},
    "Estimates": {"Phase": "phase", "Scenario": "scenario", "Value": "value"},
}
VOLATILE_ABOUT = {"Canonical revision", "Generated from revision at"}


class RenderFailed(StoreError):
    code = "render_failed"


def default_exports() -> Path:
    return Path(os.environ.get("BRAIN_EXPORTS", PROJECT_ROOT / "exports"))


def _rationale_text(rec: dict) -> str:
    rat = rec.get("rationale") or {}
    if rat.get("status") == "missing":
        return "Not recorded"
    label = "Reconstructed: " if rat.get("status") == "reconstructed" else ""
    return label + str(rat.get("text", ""))


# ----- canonical side -------------------------------------------------------
def load_definition(brain: Brain, snap, artefact_id: str) -> dict:
    path = f"artefacts/{artefact_id}.json"
    if not snap.has(path):
        raise StoreError(f"unknown artefact {artefact_id}")
    return snap.read_json(path)


def collect(brain: Brain, snap, definition: dict) -> tuple[list[dict], list[dict]]:
    recs = [r for r in brain.records(snap).values() if r.get("collection") == definition["collection"] and r["status"] not in ("rejected", "superseded")]
    reqs = sorted((r for r in recs if r["kind"] == "requirement"), key=lambda r: r["id"])
    ests = sorted((r for r in recs if r["kind"] == "estimate"), key=lambda r: r["id"])
    return reqs, ests


def expected_model(reqs: list[dict], ests: list[dict], definition: dict, rev: str) -> dict:
    """What the workbook must contain, computed straight from the records (arithmetic in code)."""
    base = {}
    excluded_units = 0
    for e in ests:
        if e["scenario"] == "base":
            if e["unit"] == "person_day":
                base[e["requirement"]] = base.get(e["requirement"], 0) + e["value"]
            else:
                excluded_units += 1
    req_rows = {
        r["id"]: {
            "Requirement": r["statement"],
            "Scope status": r["scope_status"],
            "Rationale": _rationale_text(r),
            "Base estimate (person-days)": _clean(base.get(r["id"], 0)),
            "Evidence": ", ".join(e["passage"] for e in r.get("evidence", [])),
        }
        for r in reqs
    }
    est_rows = {
        e["id"]: {
            "Requirement": e["requirement"],
            "Phase": e["phase"],
            "Scenario": e["scenario"],
            "Value": _clean(e["value"]),
            "Unit": e["unit"],
            "Type": e["estimate_type"],
            "Basis": _rationale_text(e),
        }
        for e in ests
    }
    counts = {s: sum(1 for r in reqs if r["scope_status"] == s) for s in ("in_scope", "out_of_scope", "to_be_decided")}
    in_scope_effort = sum(base.get(r["id"], 0) for r in reqs if r["scope_status"] == "in_scope")
    summary = {
        "In-scope requirements": {"Value": counts["in_scope"]},
        "Out-of-scope requirements": {"Value": counts["out_of_scope"]},
        "To-be-decided requirements": {"Value": counts["to_be_decided"]},
        "Base effort in scope (person-days)": {"Value": _clean(in_scope_effort)},
    }
    about = {
        "Artefact": {"Value": definition["id"]},
        "Title": {"Value": definition["title"]},
        "Canonical revision": {"Value": rev},
        "Renderer": {"Value": RENDERER},
        "Authority": {"Value": "Generated from canonical Brain records. Edits here are not saved back; they become review proposals via `brain reconcile`."},
        "Estimates in hours not summed": {"Value": excluded_units},
    }
    return {"Requirements": req_rows, "Estimates": est_rows, "Summary": summary, "About": about}


def _clean(v):
    if isinstance(v, float):
        v = round(v, 6)
        if v.is_integer():
            return int(v)
    return v


def build_workbook(model: dict, title: str, created_iso: str) -> bytes:
    req_rows = [[("b", h) for h in REQ_HEADERS]]
    for i, (rid, row) in enumerate(model["Requirements"].items(), 2):
        formula = f'SUMIFS(Estimates!E:E,Estimates!B:B,A{i},Estimates!D:D,"base",Estimates!F:F,"person_day")'
        req_rows.append([rid, row["Requirement"], row["Scope status"], row["Rationale"], ("=", formula, row["Base estimate (person-days)"]), row["Evidence"]])
    est_rows = [[("b", h) for h in EST_HEADERS]]
    for eid, row in model["Estimates"].items():
        est_rows.append([eid] + [row[h] for h in EST_HEADERS[1:]])
    sum_rows = [[("b", "Measure"), ("b", "Value")]]
    for label, formula in SUMMARY_MEASURES:
        sum_rows.append([label, ("=", formula, model["Summary"][label]["Value"])])
    about_rows = [[("b", "Field"), ("b", "Value")]] + [[k, v["Value"]] for k, v in model["About"].items()]
    return xlsx_write.build(
        [
            ("Requirements", req_rows, [18, 64, 15, 42, 27, 40]),
            ("Estimates", est_rows, [16, 16, 16, 10, 8, 12, 14, 50]),
            ("Summary", sum_rows, [38, 12]),
            ("About", about_rows, [30, 90]),
        ],
        title,
        created_iso,
    )


# ----- independent readback ---------------------------------------------------
KEYS = {"Requirements": "ID", "Estimates": "ID", "Summary": "Measure", "About": "Field"}


def readback(data: bytes) -> tuple[dict, dict]:
    """Model and formulas as read by the independent reader."""
    sheets = xlsx_read.read(data)
    model, formulas = {}, {}
    for name, key in KEYS.items():
        _, rows = xlsx_read.table(sheets.get(name, {}), key)
        model[name] = {k: {h: c["value"] for h, c in row.items() if h != key} for k, row in rows.items()}
        formulas[name] = {k: {h: c["formula"] for h, c in row.items() if c.get("formula")} for k, row in rows.items()}
    return model, formulas


def libreoffice_model(xlsx_path: Path, cache: Path) -> dict:
    """Values after LibreOffice recalculates every formula on load (second, independent reader)."""
    with tempfile.TemporaryDirectory() as tmpd:
        outs = office.convert(xlsx_path, "csv:Text - txt - csv (StarCalc):44,34,76,1,,0,false,true,false,false,false,-1", cache, Path(tmpd))
        texts = {p.stem: p.read_text(encoding="utf-8") for p in outs}
    model = {}
    for name, key in KEYS.items():
        match = [stem for stem in texts if stem.endswith("-" + name)]
        if not match:
            raise RenderFailed(f"LibreOffice did not export sheet {name}")
        rows = list(csv.reader(io.StringIO(texts[match[0]])))
        headers = rows[0]
        ki = headers.index(key)
        model[name] = {r[ki]: {h: _coerce(v) for h, v in zip(headers, r) if h != key} for r in rows[1:] if len(r) > ki and r[ki]}
    return model


def _coerce(v: str):
    try:
        f = float(v)
        return int(f) if f.is_integer() else f
    except ValueError:
        return v


def compare(expected: dict, actual: dict, label: str) -> list[str]:
    problems = []
    for sheet, rows in expected.items():
        got = actual.get(sheet, {})
        for key in set(rows) | set(got):
            if key not in got:
                problems.append(f"{label}: {sheet} row {key} missing")
                continue
            if key not in rows:
                problems.append(f"{label}: {sheet} row {key} unexpected")
                continue
            for h, v in rows[key].items():
                g = got[key].get(h, "")
                if _norm(g) != _norm(v):
                    problems.append(f"{label}: {sheet}[{key}][{h}] is {g!r}, expected {v!r}")
    return problems


def _norm(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return round(v, 6)
    return v


# ----- render pipeline --------------------------------------------------------
def render(brain: Brain, artefact_id: str, exports: Path | None = None, rev: str | None = None, _fail: str | None = None) -> dict:
    exports = Path(exports or default_exports())
    out_dir = exports / artefact_id
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {"artefact": artefact_id, "last_valid": None, "pending": None, "history": []}
    snap = brain.snapshot(rev)
    try:
        definition = load_definition(brain, snap, artefact_id)
        reqs, ests = collect(brain, snap, definition)
        model = expected_model(reqs, ests, definition, snap.rev)
        created = brain.store.git("show", "-s", "--format=%cI", snap.rev).decode().strip()
        if _fail == "build":
            raise RenderFailed("injected renderer failure")
        if _fail == "corrupt":
            # simulate a renderer defect: one cell written wrong, caught by readback
            first = next(iter(model["Requirements"]))
            bad = {**model, "Requirements": {**model["Requirements"], first: {**model["Requirements"][first], "Scope status": "corrupted"}}}
            data = build_workbook(bad, definition["title"], created)
        else:
            data = build_workbook(model, definition["title"], created)
        tmp = out_dir / f".{artefact_id}.{os.getpid()}.xlsx"
        tmp.write_bytes(data)
        checks: dict = {}
        got, formulas = readback(data)
        problems = compare(model, got, "readback")
        missing_formulas = [k for k in model["Requirements"] if "Base estimate (person-days)" not in formulas["Requirements"].get(k, {})]
        problems += [f"readback: Requirements[{k}] base estimate is not a live formula" for k in missing_formulas]
        checks["readback"] = "passed" if not problems else "failed"
        lo_version = office.version()
        if lo_version:
            lo = libreoffice_model(tmp, brain.cache_path)
            lo_problems = compare(model, lo, "libreoffice-recalculated")
            problems += lo_problems
            checks["libreoffice_recalculated_values"] = "passed" if not lo_problems else "failed"
            pdf = office.convert(tmp, "pdf", brain.cache_path, out_dir)[0]
            checks["pdf_export"] = "produced"
        else:
            checks["libreoffice_recalculated_values"] = "unavailable"
            checks["pdf_export"] = "unavailable"
            pdf = None
        if problems:
            tmp.unlink(missing_ok=True)
            raise RenderFailed("; ".join(problems[:8]))
        final = out_dir / f"{artefact_id}.xlsx"
        os.replace(tmp, final)
        if pdf:
            os.replace(pdf, out_dir / f"{artefact_id}.pdf")
        sha = hashlib.sha256(data).hexdigest()
        manifest["last_valid"] = {
            "revision": snap.rev,
            "sha256": sha,
            "renderer": RENDERER,
            "libreoffice": lo_version,
            "checks": checks,
            "rendered_at": now_iso(),
            "rows": {"requirements": len(reqs), "estimates": len(ests)},
        }
        manifest["pending"] = None
        manifest["history"] = (manifest.get("history", []) + [{"revision": snap.rev, "sha256": sha, "at": now_iso()}])[-20:]
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        return {"ok": True, "path": str(final), **manifest["last_valid"]}
    except (RenderFailed, office.ConversionFailed, StoreError, KeyError, ValueError) as e:
        manifest["pending"] = {"revision": snap.rev, "error": str(e), "at": now_iso()}
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        last = manifest.get("last_valid")
        return {
            "ok": False,
            "error": str(e),
            "kept_last_valid": last,
            "pending_revision": snap.rev,
            "message": "Rendering failed; the last valid workbook was kept unchanged." if last else "Rendering failed and no valid workbook exists yet.",
        }


# ----- scoped change verification -------------------------------------------------
def _cells(model: dict) -> dict[tuple, object]:
    out = {}
    for sheet, rows in model.items():
        for key, row in rows.items():
            if sheet == "About" and key in VOLATILE_ABOUT:
                continue
            for h, v in row.items():
                out[(sheet, key, h)] = _norm(v)
    return out


def _diff(a: dict, b: dict) -> dict[tuple, tuple]:
    ca, cb = _cells(a), _cells(b)
    return {k: (ca.get(k), cb.get(k)) for k in set(ca) | set(cb) if ca.get(k) != cb.get(k)}


def verify_change(brain: Brain, artefact_id: str, old_rev: str, new_rev: str) -> dict:
    """Check that the workbook changed exactly as the canonical change requires.

    Cells are identified by sheet, record id and column, never by address, so inserting a
    row does not make every later cell look changed. The check is equality: an unexpected
    change and a missing intended change both fail.
    """
    results = {}
    for label, rev in (("old", old_rev), ("new", new_rev)):
        snap = brain.snapshot(rev)
        definition = load_definition(brain, snap, artefact_id)
        reqs, ests = collect(brain, snap, definition)
        model = expected_model(reqs, ests, definition, snap.rev)
        created = brain.store.git("show", "-s", "--format=%cI", snap.rev).decode().strip()
        data = build_workbook(model, definition["title"], created)
        results[label] = {"expected": model, "actual": readback(data)[0], "records": {r["id"]: r for r in reqs + ests}}
    expected = _diff(results["old"]["expected"], results["new"]["expected"])
    actual = _diff(results["old"]["actual"], results["new"]["actual"])
    old_recs, new_recs = results["old"]["records"], results["new"]["records"]
    changed_records = sorted(
        rid for rid in set(old_recs) | set(new_recs)
        if json.dumps({k: v for k, v in (old_recs.get(rid) or {}).items() if k not in ("revision", "updated", "last_op")}, sort_keys=True)
        != json.dumps({k: v for k, v in (new_recs.get(rid) or {}).items() if k not in ("revision", "updated", "last_op")}, sort_keys=True)
    )
    unexplained = []
    for (sheet, key, header), _ in expected.items():
        direct = sheet in DIRECT_FIELDS and header in DIRECT_FIELDS[sheet] and key in changed_records
        derived = (sheet, header) in DERIVED
        row_added_or_removed = key in changed_records
        if not (direct or derived or row_added_or_removed):
            unexplained.append(f"{sheet}[{key}][{header}]")
    unexpected = sorted(f"{s}[{k}][{h}]: {actual[(s, k, h)][0]!r} -> {actual[(s, k, h)][1]!r}" for (s, k, h) in set(actual) - set(expected))
    missing = sorted(f"{s}[{k}][{h}]: expected {expected[(s, k, h)][0]!r} -> {expected[(s, k, h)][1]!r}" for (s, k, h) in set(expected) - set(actual))
    wrong = sorted(f"{s}[{k}][{h}]" for (s, k, h) in set(expected) & set(actual) if expected[(s, k, h)] != actual[(s, k, h)])
    ok = not (unexpected or missing or wrong or unexplained)
    return {
        "ok": ok,
        "old_revision": old_rev,
        "new_revision": new_rev,
        "changed_records": changed_records,
        "changed_cells": sorted(f"{s}[{k}][{h}]: {v[0]!r} -> {v[1]!r}" for (s, k, h), v in actual.items()),
        "unexpected_changes": unexpected,
        "missing_changes": missing,
        "wrong_values": wrong,
        "unexplained_by_canonical_change": unexplained,
    }


# ----- reconciliation of an edited workbook ------------------------------------------
def reconcile(brain: Brain, artefact_id: str, edited: Path, dry_run: bool = False) -> dict:
    """Turn edits made directly in a generated workbook into review proposals.

    The workbook never becomes an authority: each editable difference becomes a
    needs_review change to the corresponding record, made against the current revision
    and refused when the record changed after the workbook was generated.
    """
    data = Path(edited).read_bytes()
    edited_sha = hashlib.sha256(data).hexdigest()
    op_id = f"reconcile-{artefact_id}-{edited_sha[:12]}"
    if brain.snapshot().has(f"changes/{op_id}.json"):
        return {"artefact": artefact_id, "edited_sha256": edited_sha, "submitted": True,
                "receipt": {"op_id": op_id, "revision": brain.store.find_op_revision(op_id), "duplicate": True},
                "message": "This exact edited workbook was already reconciled."}
    got, _ = readback(data)
    base_rev = str(got.get("About", {}).get("Canonical revision", {}).get("Value", ""))
    if not re.match(r"^[0-9a-f]{40}$", base_rev):
        raise ValidationFailed(["the workbook has no canonical revision in its About sheet; it was not generated by the Brain"])
    snap_then = brain.snapshot(base_rev)
    definition = load_definition(brain, snap_then, artefact_id)
    reqs, ests = collect(brain, snap_then, definition)
    then_model = expected_model(reqs, ests, definition, base_rev)
    then_recs = {r["id"]: r for r in reqs + ests}
    diffs = _diff(then_model, got)
    now = brain.snapshot()
    proposals: dict[str, dict] = {}
    not_reconciled = []
    for (sheet, key, header), (old, new) in sorted(diffs.items()):
        field = RECONCILABLE.get(sheet, {}).get(header)
        if not field or key not in then_recs:
            reason = "derived or metadata cell; change the underlying records instead" if (sheet, header) in DERIVED or sheet in ("Summary", "About") else "not an editable field, or a row the Brain did not generate"
            not_reconciled.append({"cell": f"{sheet}[{key}][{header}]", "from": old, "to": new, "reason": reason})
            continue
        path = f"records/{key}.json"
        current = now.read_json(path) if now.has(path) else None
        if current is None or current.get(field) != then_recs[key].get(field):
            not_reconciled.append({"cell": f"{sheet}[{key}][{header}]", "from": old, "to": new, "reason": "the record changed after this workbook was generated; re-export and edit again"})
            continue
        value = new
        if field == "value":
            if not isinstance(new, (int, float)) or isinstance(new, bool):
                not_reconciled.append({"cell": f"{sheet}[{key}][{header}]", "from": old, "to": new, "reason": "value must be a number"})
                continue
        prop = proposals.setdefault(key, {k: v for k, v in current.items() if k not in ("revision", "updated", "last_op", "created", "reviews", "approval")})
        prop[field] = value
        prop.setdefault("_edits", []).append(f"{header}: {old!r} -> {new!r}")
    ops = []
    for rid, rec in proposals.items():
        edits = rec.pop("_edits")
        rec.pop("pending_change", None)
        if rec.get("status") in ("accepted", "rejected"):
            rec["status"] = "draft"
        question = f"Edited directly in the exported workbook {artefact_id} (file sha256 {edited_sha[:12]}): " + "; ".join(edits) + ". Accept this change to the canonical record?"
        # Held beside the record as a proposal; the canonical value stays until the user accepts.
        ops.append({"op": "put_record", "record": rec, "as_proposal": True, "review_question": question})
    report = {"artefact": artefact_id, "workbook_revision": base_rev, "edited_sha256": edited_sha, "proposed": sorted(proposals), "not_reconciled": not_reconciled}
    if dry_run or not ops:
        return {**report, "submitted": False}
    receipt = brain.submit_change(
        {
            "op_id": op_id,
            "base_revision": now.rev,
            "summary": f"Reconcile edits from exported workbook {artefact_id}",
            "rationale": {"status": "documented", "text": f"Differences found in an edited copy of the generated workbook (sha256 {edited_sha})."},
            "operations": ops,
        },
        {"kind": "agent", "name": "reconcile"},
    )
    return {**report, "submitted": True, "receipt": receipt}


def validate_definition(d: dict) -> list[str]:
    errs = []
    if not ARTEFACT_ID_RE.match(str(d.get("id", ""))):
        errs.append("artefact id must look like 'xls-short-slug'")
    if d.get("renderer") != RENDERER:
        errs.append(f"renderer must be {RENDERER}")
    if not str(d.get("title", "")).strip() or not str(d.get("collection", "")).strip():
        errs.append("artefact needs title and collection")
    return errs


__all__ = ["render", "verify_change", "reconcile", "validate_definition", "schema"]
