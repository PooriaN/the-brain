"""Labelled previews of Word originals (BUILD_PLAN item 5).

A preview is a derived PDF made by LibreOffice. It is never presented as the original:
the manifest records the source hash, converter version and output hash, and the site
labels it as derived with the original download beside it. Failures are shown as such.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from .sealed import read_original
from . import office
from .service import Brain, now_iso

PREVIEWABLE = {"docx", "doc", "odt", "rtf", "pptx", "xlsx"}


def previews_dir(brain: Brain) -> Path:
    return Path(os.environ.get("BRAIN_PREVIEWS", brain.cache_path / "previews"))


def ensure(brain: Brain, source_id: str) -> dict:
    """Create (or reuse) the preview for one source. Keyed by source hash and converter version."""
    snap = brain.snapshot()
    src = snap.read_json(f"sources/{source_id}/source.json")
    if src["media_type"] not in PREVIEWABLE:
        return {"source_id": source_id, "state": "not_applicable"}
    out = previews_dir(brain) / source_id
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "manifest.json"
    version = office.version()
    if manifest_path.exists():
        m = json.loads(manifest_path.read_text())
        if m.get("source_sha256") == src["sha256"] and m.get("converter") == version and (m["state"] != "ok" or (out / "preview.pdf").exists()):
            if m["state"] == "ok" or version is None:
                return m
    manifest = {
        "source_id": source_id,
        "source_sha256": src["sha256"],
        "converter": version,
        "label": "Derived PDF preview made by LibreOffice. Not the original; layout, fonts, comments and tracked changes may differ.",
        "created": now_iso(),
    }
    if not version:
        manifest.update(state="unavailable", reason="LibreOffice is not installed, so no preview could be made.")
    else:
        tmp_in = out / f"original.{src['media_type']}"
        tmp_in.write_bytes(read_original(snap, src) or b"")
        try:
            pdf = office.convert(tmp_in, "pdf", brain.cache_path, out)[0]
            os.replace(pdf, out / "preview.pdf")
            manifest.update(state="ok", output_sha256=office.sha256(out / "preview.pdf"))
        except office.ConversionFailed as e:
            (out / "preview.pdf").unlink(missing_ok=True)
            manifest.update(state="failed", reason=str(e))
        finally:
            tmp_in.unlink(missing_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest
