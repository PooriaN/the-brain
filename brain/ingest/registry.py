"""Adapter registry and ingestion pipeline: detect type, choose an adapter, extract.

An adapter turns original bytes into passages plus extraction metadata (method,
coverage, limits). It is identified by name and version; together with its parameters
that identity names one extraction (see versions.py). Adapters that need an optional
package report themselves unavailable instead of failing.
"""

from __future__ import annotations

import zipfile
from io import BytesIO
from pathlib import PurePath


class Adapter:
    name = "base"
    version = "0"
    media_types: tuple[str, ...] = ()
    default_params: dict = {}

    def available(self) -> tuple[bool, str]:
        return True, "built in"

    def extract(self, data: bytes, filename: str, params: dict) -> dict:  # pragma: no cover
        raise NotImplementedError

    def describe(self) -> dict:
        ok, why = self.available()
        return {"name": self.name, "version": self.version, "media_types": list(self.media_types), "available": ok, "detail": why}


_ADAPTERS: dict[str, Adapter] = {}
# Preference order per media type. The first available adapter is the default.
_PREFERENCE: dict[str, list[str]] = {}


def register(adapter: Adapter, prefer: bool = False) -> Adapter:
    _ADAPTERS[adapter.name] = adapter
    for mt in adapter.media_types:
        order = _PREFERENCE.setdefault(mt, [])
        if adapter.name in order:
            order.remove(adapter.name)
        order.insert(0, adapter.name) if prefer else order.append(adapter.name)
    return adapter


def get(name: str) -> Adapter:
    _load_builtin()
    if name not in _ADAPTERS:
        raise KeyError(f"unknown adapter {name}; known: {sorted(_ADAPTERS)}")
    return _ADAPTERS[name]


def adapters() -> list[dict]:
    _load_builtin()
    return [a.describe() for a in _ADAPTERS.values()]


def candidates(media_type: str) -> list[Adapter]:
    _load_builtin()
    return [_ADAPTERS[n] for n in _PREFERENCE.get(media_type, [])]


# ----- type detection -------------------------------------------------------
EXT = {
    ".docx": "docx", ".xlsx": "xlsx", ".xlsm": "xlsx", ".pptx": "pptx", ".pdf": "pdf",
    ".html": "html", ".htm": "html", ".md": "markdown", ".markdown": "markdown",
    ".txt": "text", ".csv": "csv", ".tsv": "csv",
}


def detect(data: bytes, filename: str) -> dict:
    """Media type from content where it is decisive, otherwise from the extension."""
    ext = PurePath(filename.lower()).suffix
    by_ext = EXT.get(ext)
    sniffed = None
    head = data[:2048]
    if head.startswith(b"%PDF"):
        sniffed = "pdf"
    elif head.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(BytesIO(data)) as z:
                names = set(z.namelist())
            if "word/document.xml" in names:
                sniffed = "docx"
            elif "xl/workbook.xml" in names:
                sniffed = "xlsx"
            elif "ppt/presentation.xml" in names:
                sniffed = "pptx"
        except zipfile.BadZipFile:
            pass
    elif head.lstrip()[:15].lower().startswith((b"<!doctype html", b"<html")):
        sniffed = "html"
    media = sniffed or by_ext or "unknown"
    out = {"media_type": media, "by_extension": by_ext, "by_content": sniffed}
    if sniffed and by_ext and sniffed != by_ext:
        out["warning"] = f"Extension says {by_ext} but content is {sniffed}; using the content."
    return out


# ----- pipeline -------------------------------------------------------------
def none_result(limit: str, media_type: str | None = None) -> dict:
    return {"method": "none", "coverage": "none", "limits": [limit], "passages": [], "adapter": None, "media_type": media_type}


def choose(media_type: str, adapter: str | None = None) -> tuple[Adapter | None, list[str]]:
    """Return the adapter to use and the reasons others were passed over."""
    if adapter:
        a = get(adapter)
        ok, why = a.available()
        return (a, []) if ok else (None, [f"{a.name}: {why}"])
    skipped = []
    for a in candidates(media_type):
        ok, why = a.available()
        if ok:
            return a, skipped
        skipped.append(f"{a.name}: {why}")
    return None, skipped


def run(data: bytes, filename: str, adapter: str | None = None, params: dict | None = None) -> dict:
    """Detect, choose and extract. Never raises for unsupported or missing adapters."""
    det = detect(data, filename)
    mt = det["media_type"]
    a, skipped = choose(mt, adapter)
    if a is None:
        if skipped:
            return {**none_result("No available adapter for this file. " + " ".join(skipped), mt), "detection": det}
        return {**none_result(f"No extractor for this file type ({filename}). The original is preserved but not searchable.", mt), "detection": det}
    merged = {**a.default_params, **(params or {})}
    try:
        res = a.extract(data, filename, merged)
    except Exception as e:  # noqa: BLE001  an adapter failure must not lose the original
        return {**none_result(f"Adapter {a.name} v{a.version} failed: {type(e).__name__}: {e}. The original is preserved.", mt), "detection": det}
    return {**res, "adapter": a.name, "adapter_version": a.version, "params": merged, "media_type": mt, "detection": det,
            **({"passed_over": skipped} if skipped else {})}


def fallback(data: bytes, filename: str) -> dict | None:
    """Plug point for extract.extract: handle types the M1 extractor does not know.

    Returns the legacy result shape (method, coverage, limits, passages) or None when the
    registry has nothing either, so extract.extract keeps its own message.
    """
    det = detect(data, filename)
    if not candidates(det["media_type"]):
        return None
    res = run(data, filename)
    return {k: res[k] for k in ("method", "coverage", "limits", "passages")}


_loaded = False


def _load_builtin() -> None:
    global _loaded
    if _loaded:
        return
    _loaded = True
    # Import order sets default preference: the stdlib adapters come first, so DOCX stays
    # on docx-stdlib (identical to M1) even once Docling is installed. Use --adapter docling
    # (or reextract with adapter="docling") to choose Docling for a DOCX.
    from . import stdlib_adapters  # noqa: F401  registers on import
    from . import spreadsheet  # noqa: F401
    from . import docling_adapter  # noqa: F401
