"""Standalone worker for optional packages. Imports nothing from the Brain.

Run under the extras interpreter (BRAIN_EXTRAS_PYTHON) with one JSON request on stdin;
prints one JSON response. The same functions are imported in process when the current
interpreter has the package. Untested against the real packages until they are installed.
"""

from __future__ import annotations

import importlib.util
import json
import sys


def probe(module: str) -> dict:
    return {"available": importlib.util.find_spec(module) is not None}


_models: dict = {}


def embed(library: str, model: str, texts: list[str]) -> dict:
    if library == "fastembed":
        from fastembed import TextEmbedding

        m = _models.get((library, model)) or TextEmbedding(model_name=model)
        _models[(library, model)] = m
        vecs = [list(map(float, v)) for v in m.embed(texts)]
    elif library == "sentence_transformers":
        from sentence_transformers import SentenceTransformer

        m = _models.get((library, model)) or SentenceTransformer(model)
        _models[(library, model)] = m
        vecs = m.encode(texts, normalize_embeddings=True).tolist()
    else:
        return {"error": f"unknown embedding library {library}"}
    return {"vectors": vecs}


def docling_convert(path: str) -> dict:
    """Convert one file with Docling into ordered items with heading paths and pages."""
    import docling
    from docling.document_converter import DocumentConverter

    result = DocumentConverter().convert(path)
    doc = result.document
    items, headings, skipped = [], [], {}
    for item, _level in doc.iterate_items():
        label = str(getattr(item, "label", "")).split(".")[-1].lower()
        page = item.prov[0].page_no if getattr(item, "prov", None) else None
        if label in ("title", "section_header"):
            text = (getattr(item, "text", "") or "").strip()
            lvl = int(getattr(item, "level", 1) or 1) if label == "section_header" else 0
            headings = headings[:lvl] + [text]
            items.append({"kind": "heading", "text": text, "heading_path": headings[:-1], "page": page, "label": label})
        elif label == "table":
            items.append({"kind": "table", "text": item.export_to_markdown(doc=doc), "heading_path": list(headings), "page": page, "label": label})
        elif label in ("picture", "chart"):
            skipped[label] = skipped.get(label, 0) + 1
        elif label in ("page_header", "page_footer"):
            skipped[label] = skipped.get(label, 0) + 1
        else:
            text = getattr(item, "text", "") or ""
            kind = "list_item" if label == "list_item" else ("code" if label == "code" else "paragraph")
            items.append({"kind": kind, "text": text, "heading_path": list(headings), "page": page, "label": label})
    return {
        "items": items,
        "skipped": skipped,
        "status": str(getattr(result, "status", "")),
        "docling_version": getattr(docling, "__version__", None) or _dist_version("docling"),
        "pages": len(getattr(doc, "pages", {}) or {}),
    }


def _dist_version(name: str) -> str | None:
    try:
        from importlib.metadata import version

        return version(name)
    except Exception:  # noqa: BLE001
        return None


def handle(req: dict) -> dict:
    cmd = req.get("cmd")
    if cmd == "probe":
        return probe(req["module"])
    if cmd == "embed":
        return embed(req["library"], req["model"], req["texts"])
    if cmd == "docling":
        return docling_convert(req["path"])
    return {"error": f"unknown command {cmd}"}


def main() -> None:
    req = json.loads(sys.stdin.read())
    try:
        res = handle(req)
    except Exception as e:  # noqa: BLE001
        res = {"error": f"{type(e).__name__}: {e}"}
    sys.stdout.write(json.dumps(res))


if __name__ == "__main__":
    main()
