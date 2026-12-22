"""Independent XLSX reader used for verification.

Deliberately shares no code with the writer. Reads any conforming workbook (including
one saved by Excel or LibreOffice): shared strings, inline strings, numbers, booleans and
formulas with their cached values.
"""

from __future__ import annotations

import posixpath
import re
import zipfile
from io import BytesIO
from xml.etree import ElementTree as ET

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
PKG_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"


def _text(node) -> str:
    return "".join(t.text or "" for t in node.iter(f"{{{NS['m']}}}t"))


def read(data: bytes) -> dict[str, dict[str, dict]]:
    """Return {sheet_name: {cell_ref: {"value": ..., "formula": str|None}}}."""
    with zipfile.ZipFile(BytesIO(data)) as z:
        names = set(z.namelist())
        shared: list[str] = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            shared = [_text(si) for si in root.findall("m:si", NS)]
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = {r.attrib["Id"]: r.attrib["Target"] for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")).iter(PKG_REL)}
        out: dict[str, dict[str, dict]] = {}
        for sh in wb.find("m:sheets", NS):
            target = rels[sh.attrib[REL_NS]]
            path = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl", target))
            root = ET.fromstring(z.read(path))
            cells: dict[str, dict] = {}
            for c in root.iter(f"{{{NS['m']}}}c"):
                ref = c.attrib["r"]
                t = c.attrib.get("t")
                f = c.find("m:f", NS)
                v = c.find("m:v", NS)
                if t == "inlineStr":
                    val = _text(c.find("m:is", NS))
                elif t == "s":
                    val = shared[int(v.text)]
                elif t == "b":
                    val = v.text == "1"
                elif t in ("str", "e"):
                    val = v.text if v is not None else None
                elif v is not None and v.text is not None:
                    num = float(v.text)
                    val = int(num) if num.is_integer() else num
                else:
                    val = None
                if val is None and f is None:
                    continue
                cells[ref] = {"value": val, "formula": f.text if f is not None else None}
            out[sh.attrib["name"]] = cells
    return out


def split_ref(ref: str) -> tuple[int, int]:
    m = re.match(r"([A-Z]+)(\d+)$", ref)
    col = 0
    for ch in m.group(1):
        col = col * 26 + ord(ch) - 64
    return int(m.group(2)), col


def table(cells: dict[str, dict], key_header: str) -> tuple[list[str], dict[str, dict]]:
    """Interpret a sheet whose first row is headers; key rows by the given header column."""
    grid: dict[int, dict[int, dict]] = {}
    for ref, cell in cells.items():
        r, c = split_ref(ref)
        grid.setdefault(r, {})[c] = cell
    if 1 not in grid:
        return [], {}
    headers = {c: str(cell["value"]) for c, cell in grid[1].items()}
    key_col = next(c for c, h in headers.items() if h == key_header)
    rows = {}
    for r in sorted(k for k in grid if k > 1):
        row = grid[r]
        key = row.get(key_col, {}).get("value")
        if key is None:
            continue
        rows[str(key)] = {headers[c]: row[c] for c in row if c in headers}
    return [headers[c] for c in sorted(headers)], rows
