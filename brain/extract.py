"""Source extraction into stable, addressable passages.

Each passage has an ordinal within one immutable source version, so the ID
`<source_id>:p<ordinal>` never changes. A changed document is a new source version
with a new source ID. Extraction reports what it covered and what it skipped.
"""

from __future__ import annotations

import re
import zipfile
from io import BytesIO
from xml.etree import ElementTree as ET

EXTRACTOR_VERSION = "2"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def extract(data: bytes, filename: str) -> dict:
    name = filename.lower()
    if name.endswith(".docx"):
        return _docx(data)
    if name.endswith((".md", ".markdown")):
        return _markdown(data.decode("utf-8"))
    if name.endswith(".txt"):
        return _text(data.decode("utf-8"))
    # M3 plug point: other types go through the ingest registry (spreadsheets now,
    # Docling formats when installed). Returns None when no adapter knows the type.
    from .ingest import registry

    routed = registry.fallback(data, filename)
    if routed is not None:
        return routed
    return {
        "method": "none",
        "coverage": "none",
        "limits": [f"No extractor for this file type ({filename}). The original is preserved but not searchable."],
        "passages": [],
    }


def _passage(passages: list, kind: str, text: str, heading_path: list[str], **extra) -> None:
    text = text.strip()
    if not text:
        return
    passages.append({"ordinal": len(passages) + 1, "kind": kind, "text": text, "heading_path": list(heading_path), **extra})


def _docx(data: bytes) -> dict:
    limits = []
    with zipfile.ZipFile(BytesIO(data)) as z:
        names = set(z.namelist())
        root = ET.fromstring(z.read("word/document.xml"))
        rels = {}
        if "word/_rels/document.xml.rels" in names:
            for rel in ET.fromstring(z.read("word/_rels/document.xml.rels")):
                if rel.attrib.get("TargetMode") == "External":
                    rels[rel.attrib["Id"]] = rel.attrib["Target"]
        media = [n for n in names if n.startswith("word/media/")]
        if media:
            limits.append(f"{len(media)} embedded image(s) not interpreted.")
        for part, label in [
            ("word/comments.xml", "comments"),
            ("word/footnotes.xml", "footnotes"),
            ("word/endnotes.xml", "endnotes"),
        ]:
            if part in names:
                limits.append(f"{label} present but not extracted.")
        if any(n.startswith("word/header") or n.startswith("word/footer") for n in names):
            limits.append("Headers and footers not extracted.")
    body = root.find(f"{W}body")
    passages: list = []
    headings: list[str] = []
    tracked = False
    table_no = 0

    def para_text(p) -> tuple[str, list[str]]:
        nonlocal tracked
        parts, links = [], []
        for node in p.iter():
            if node.tag in (f"{W}ins", f"{W}del"):
                tracked = True
            if node.tag == f"{W}t" and node.text:
                parts.append(node.text)
            elif node.tag == f"{W}tab":
                parts.append("\t")
            elif node.tag in (f"{W}br", f"{W}cr"):
                parts.append("\n")
            elif node.tag == f"{W}hyperlink":
                rid = node.attrib.get(f"{R}id")
                if rid in rels:
                    links.append(rels[rid])
        return "".join(parts), links

    def style(p) -> str:
        ps = p.find(f"{W}pPr/{W}pStyle")
        return ps.attrib.get(f"{W}val", "") if ps is not None else ""

    for child in body:
        if child.tag == f"{W}p":
            text, links = para_text(child)
            st = style(child)
            m = re.match(r"Heading(\d)", st)
            if m and text.strip():
                level = int(m.group(1))
                headings = headings[: level - 1] + [text.strip()]
                _passage(passages, "heading", text, headings[:-1], style=st)
            else:
                kind = "list_item" if st.startswith("List") else "paragraph"
                extra = {"style": st} if st else {}
                if links:
                    extra["links"] = links
                _passage(passages, kind, text, headings, **extra)
        elif child.tag == f"{W}tbl":
            table_no += 1
            for r_i, row in enumerate(child.findall(f"{W}tr"), 1):
                for c_i, cell in enumerate(row.findall(f"{W}tc"), 1):
                    cell_text = "\n".join(para_text(p)[0] for p in cell.findall(f".//{W}p")).strip()
                    _passage(passages, "table_cell", cell_text, headings, table=table_no, row=r_i, col=c_i)
    if tracked:
        limits.append("Tracked changes present; text includes both insertions and deletions as stored.")
    return {
        "method": f"docx-stdlib-v{EXTRACTOR_VERSION}",
        "coverage": "partial" if limits else "complete",
        "limits": limits or ["Body paragraphs and tables extracted; visual layout not reproduced."],
        "passages": passages,
    }


def _markdown(text: str) -> dict:
    passages: list = []
    headings: list[str] = []
    lines = text.splitlines()
    i = 0
    block: list[str] = []

    def flush():
        nonlocal block
        if block:
            joined = "\n".join(block)
            kind = "list_item" if re.match(r"\s*([-*+]|\d+\.)\s", block[0]) else "paragraph"
            if block[0].lstrip().startswith("|"):
                kind = "table"
            _passage(passages, kind, joined, headings)
            block = []

    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            flush()
            fence = [line]
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                fence.append(lines[i])
                i += 1
            if i < len(lines):
                fence.append(lines[i])
            _passage(passages, "code", "\n".join(fence), headings)
        elif m := re.match(r"(#{1,6})\s+(.*)", line):
            flush()
            level = len(m.group(1))
            title = m.group(2).strip()
            _passage(passages, "heading", title, headings[: level - 1])
            headings = headings[: level - 1] + [title]
        elif not line.strip():
            flush()
        elif re.match(r"\s*([-*+]|\d+\.)\s", line) and block and not block[0].lstrip().startswith("|"):
            # Each list item becomes its own passage so it can be cited precisely.
            flush()
            block = [line]
        else:
            block.append(line)
        i += 1
    flush()
    return {
        "method": f"markdown-blocks-v{EXTRACTOR_VERSION}",
        "coverage": "complete",
        "limits": ["Markdown split into blocks; inline formatting kept as written."],
        "passages": passages,
    }


def _text(text: str) -> dict:
    passages: list = []
    for chunk in re.split(r"\n\s*\n", text):
        _passage(passages, "paragraph", chunk, [])
    return {"method": f"text-paragraphs-v{EXTRACTOR_VERSION}", "coverage": "complete", "limits": [], "passages": passages}
