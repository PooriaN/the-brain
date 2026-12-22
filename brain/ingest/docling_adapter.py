"""Docling adapter for PDF, DOCX, PPTX and HTML, behind an optional dependency.

Docling is not installed by the Brain. It runs in process when importable, otherwise
through the extras interpreter (BRAIN_EXTRAS_PYTHON, see brain/extras.py). Without
either it is registered but reports itself unavailable, and ingestion falls back to the
stdlib adapters (DOCX) or to "original preserved, not searchable" (PDF, PPTX, HTML).

Recommended install, for a Python 3.13 environment created with uv (not run here; it
downloads Docling, PyTorch and, on first conversion, Docling's layout and table models):

    uv venv --python 3.13 .venv-extras
    uv pip install --python .venv-extras/bin/python docling
    export BRAIN_EXTRAS_PYTHON="$PWD/.venv-extras/bin/python"

The item mapping in extras_worker.docling_convert is untested until Docling is present.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import PurePath

from .. import extras
from .registry import Adapter, register


class Docling(Adapter):
    name = "docling"
    version = "1"
    media_types = ("pdf", "docx", "pptx", "html")
    default_params: dict = {}

    def available(self) -> tuple[bool, str]:
        loc = extras.where("docling")
        if loc:
            return True, f"docling found ({loc})"
        return False, extras.not_installed_message("Docling", "PDF, PPTX and HTML extraction (and Docling DOCX extraction)")

    def extract(self, data: bytes, filename: str, params: dict) -> dict:
        loc = extras.where("docling")
        if not loc:
            raise extras.NotInstalled(self.available()[1])
        suffix = PurePath(filename).suffix or ".bin"
        fd, tmp = tempfile.mkstemp(suffix=suffix)
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
            if loc == "process":
                from .. import extras_worker

                res = extras_worker.docling_convert(tmp)
            else:
                res = extras.run_worker({"cmd": "docling", "path": tmp})
        finally:
            os.unlink(tmp)
        passages = []
        for it in res["items"]:
            text = (it.get("text") or "").strip()
            if not text:
                continue
            extra = {k: it[k] for k in ("page", "label") if it.get(k) is not None}
            passages.append({"ordinal": len(passages) + 1, "kind": it["kind"], "text": text, "heading_path": it.get("heading_path", []), **extra})
        limits = []
        if res.get("skipped"):
            limits.append("Not extracted: " + ", ".join(f"{k} ({v})" for k, v in sorted(res["skipped"].items())) + ".")
        if "SUCCESS" not in str(res.get("status", "")).upper():
            limits.append(f"Docling reported status {res.get('status')}; some content may be missing.")
        limits.append("Converted by Docling; layout and reading order are Docling's interpretation. Check tables and multi-column pages against the original.")
        partial = bool(res.get("skipped")) or "SUCCESS" not in str(res.get("status", "")).upper()
        return {
            "method": f"docling-{res.get('docling_version') or 'unknown'}-adapter-v{self.version}",
            "coverage": "partial" if partial else "complete",
            "limits": limits,
            "passages": passages,
            "pages": res.get("pages"),
        }


register(Docling())
