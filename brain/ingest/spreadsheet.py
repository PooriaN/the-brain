"""Spreadsheet adapters (.xlsx, .csv) with citable cells.

Values and formulas come from the independent stdlib reader (brain/xlsx_read.py), which
this module does not modify. A second light pass over the package reads what that reader
leaves out: sheet visibility, merged ranges, shared formulas, date formats and parts that
are present but not extracted. Every passage keeps cell addresses, values and formulas in
structured fields; its text is plain and quotable ("Amount (B5): 12").

Passages per sheet:
- one "sheet" passage: range, row count, detected header row, merged ranges, flags;
- "sheet_rows" passages, each a block of rows (rows_per_passage, default 25).
"""

from __future__ import annotations

import csv
import io
import posixpath
import re
import zipfile
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import PurePath
from xml.etree import ElementTree as ET

from .. import xlsx_read
from .registry import Adapter, register

VERSION = "1"
M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
PKG_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"
BUILTIN_DATE_FMTS = set(range(14, 23)) | set(range(27, 37)) | {45, 46, 47} | set(range(50, 59))
NOTE_FORMATS = "Number formats other than dates are not applied; numbers are the stored values."
NOTE_SKIPPED = "Empty rows and cells are skipped; styles, colours, column widths and data validation are not kept."


def col_letter(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def ref(row: int, col: int) -> str:
    return f"{col_letter(col)}{row}"


# ----- xlsx package details the value reader does not cover -----------------
def _is_date_format(code: str) -> bool:
    code = re.sub(r'"[^"]*"', "", code)
    code = re.sub(r"\\.", "", code)
    code = re.sub(r"\[(?![hms]+\])[^\]]*\]", "", code, flags=re.I)
    return bool(re.search(r"[dmyhs]", code, re.I)) and code.strip().lower() != "general"


def _package_info(data: bytes) -> dict:
    info = {"sheets": [], "date1904": False, "date_styles": set(), "parts": {}}
    with zipfile.ZipFile(BytesIO(data)) as z:
        names = set(z.namelist())
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        pr = wb.find(f"{M}workbookPr")
        info["date1904"] = pr is not None and pr.attrib.get("date1904") in ("1", "true")
        rels = {r.attrib["Id"]: r.attrib["Target"] for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")).iter(PKG_REL)}
        for sh in wb.find(f"{M}sheets"):
            target = rels[sh.attrib[REL_ID]]
            path = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("xl", target))
            merged, shared_children, shared_anchor, styles = [], {}, {}, {}
            if path in names:
                root = ET.fromstring(z.read(path))
                for mc in root.iter(f"{M}mergeCell"):
                    merged.append(mc.attrib["ref"])
                for c in root.iter(f"{M}c"):
                    if "s" in c.attrib:
                        styles[c.attrib["r"]] = int(c.attrib["s"])
                    f = c.find(f"{M}f")
                    if f is not None and f.attrib.get("t") == "shared":
                        si = f.attrib.get("si")
                        if f.text:
                            shared_anchor[si] = c.attrib["r"]
                        else:
                            shared_children[c.attrib["r"]] = si
            info["sheets"].append({
                "name": sh.attrib["name"],
                "state": sh.attrib.get("state", "visible"),
                "chartsheet": "chartsheets/" in path,
                "merged": merged,
                "shared": {r: shared_anchor.get(si) for r, si in shared_children.items()},
                "styles": styles,
            })
        if "xl/styles.xml" in names:
            st = ET.fromstring(z.read("xl/styles.xml"))
            custom = {int(n.attrib["numFmtId"]): n.attrib.get("formatCode", "") for n in st.iter(f"{M}numFmt")}
            xfs = st.find(f"{M}cellXfs")
            for i, xf in enumerate(xfs if xfs is not None else []):
                fid = int(xf.attrib.get("numFmtId", 0))
                if fid in BUILTIN_DATE_FMTS or (fid in custom and _is_date_format(custom[fid])):
                    info["date_styles"].add(i)
        for prefix, label in [
            ("xl/charts/", "charts"), ("xl/drawings/", "drawings (shapes, images or charts)"), ("xl/media/", "embedded images"),
            ("xl/pivotTables/", "pivot tables"), ("xl/comments", "cell comments"), ("xl/threadedComments/", "threaded comments"),
            ("xl/externalLinks/", "external workbook links"), ("xl/tables/", "table definitions"), ("xl/vbaProject.bin", "macros"),
        ]:
            n = sum(1 for x in names if x.startswith(prefix))
            if n:
                info["parts"][label] = n
    return info


def _serial_to_iso(v: float, date1904: bool) -> str:
    base = datetime(1904, 1, 1) if date1904 else datetime(1899, 12, 30)
    dt = base + timedelta(days=float(v))
    if float(v) < 1 and not date1904:
        return dt.strftime("%H:%M:%S")
    if float(v) == int(v):
        return dt.strftime("%Y-%m-%d")
    return dt.replace(microsecond=0).isoformat()


# ----- shared passage building ----------------------------------------------
def _shown(cell: dict) -> str:
    if "display" in cell:
        return cell["display"]
    v = cell.get("value")
    if v is None:
        return "(no cached value)" if cell.get("formula") else ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    return str(v)


def _detect_header(grid: dict[int, dict[int, dict]]) -> int | None:
    rows = sorted(grid)
    max_cols = max((len(grid[r]) for r in rows), default=0)
    for r in rows[:10]:
        cells = list(grid[r].values())
        later = [x for x in rows if x > r]
        if not later:
            return None
        if len(cells) < 2 and max_cols > 1:
            continue
        if all(isinstance(c.get("value"), str) and c["value"].strip() and not c.get("formula") for c in cells):
            vals = [c["value"].strip() for c in cells]
            if len(set(vals)) == len(vals):
                return r
    return None


def _build(sheets: list[dict], params: dict, method: str, base_limits: list[str], base_partial: bool) -> dict:
    """sheets: [{name, grid{row:{col:cell}}, merged, flags[]}] -> extraction result."""
    per = max(1, int(params.get("rows_per_passage", 25)))
    max_cells = int(params.get("max_cells", 200000))
    passages: list[dict] = []
    limits = list(base_limits)
    partial = base_partial
    used = 0
    truncated_at = None
    heuristic_headers = []

    def add(kind, text, heading_path, **extra):
        passages.append({"ordinal": len(passages) + 1, "kind": kind, "text": text, "heading_path": heading_path, **extra})

    for sh in sheets:
        name, grid = sh["name"], sh["grid"]
        if truncated_at:
            break
        rows = sorted(grid)
        if not rows:
            add("sheet", f"Sheet {name}: empty." + ("".join(f" {f}" for f in sh.get("flags", []))), [name], sheet=name, empty=True)
            continue
        cols = sorted({c for r in rows for c in grid[r]})
        rng = f"{ref(rows[0], cols[0])}:{ref(rows[-1], cols[-1])}"
        hdr = _detect_header(grid) if params.get("header", "auto") == "auto" else (int(params["header"]) or None)
        headers = {c: str(cell["value"]).strip() for c, cell in grid.get(hdr, {}).items()} if hdr else {}
        if hdr:
            heuristic_headers.append(f"{name} row {hdr}")
        summary = [f"Sheet {name}: used range {rng}, {len(rows)} non-empty rows, {len(cols)} columns."]
        if hdr:
            summary.append(f"Header row {hdr}: " + ", ".join(f"{headers[c]} ({col_letter(c)})" for c in sorted(headers)) + ".")
        else:
            summary.append("No header row detected; cells are labelled by address.")
        if sh.get("merged"):
            shown = sh["merged"][:50]
            summary.append("Merged ranges: " + ", ".join(shown) + (f" and {len(sh['merged']) - 50} more." if len(sh["merged"]) > 50 else "."))
        summary += sh.get("flags", [])
        add("sheet", " ".join(summary), [name], sheet=name, range=rng, header_row=hdr, headers={col_letter(c): h for c, h in headers.items()},
            merged=sh.get("merged", []))
        block: list[int] = []

        def flush():
            if not block:
                return
            lines, cells = [], []
            for r in block:
                parts = []
                for c in sorted(grid[r]):
                    cell = grid[r][c]
                    a = ref(r, c)
                    labelled = c in headers and r > hdr
                    label = f"{headers[c]} ({a})" if labelled else a
                    txt = f"{label}: {_shown(cell)}"
                    if cell.get("formula"):
                        txt += f" [formula ={cell['formula']}]"
                    elif cell.get("shared_formula_from"):
                        txt += f" [shared formula from {cell['shared_formula_from']}]"
                    parts.append(txt)
                    entry = {"ref": a, "value": cell.get("value"), "formula": cell.get("formula")}
                    for k in ("display", "merged", "shared_formula_from"):
                        if k in cell:
                            entry[k] = cell[k]
                    if labelled:
                        entry["header"] = headers[c]
                    cells.append(entry)
                lines.append(f"Row {r}: " + "; ".join(parts))
            first, last = block[0], block[-1]
            bcols = sorted({c for r in block for c in grid[r]})
            add("sheet_rows", "\n".join(lines), [name], sheet=name, range=f"{ref(first, bcols[0])}:{ref(last, bcols[-1])}",
                rows=[first, last], cells=cells, **({"header_row": hdr} if hdr else {}))
            block.clear()

        for r in rows:
            if r == hdr:
                flush()
                continue
            n = len(grid[r])
            if used + n > max_cells:
                truncated_at = (name, r)
                break
            used += n
            block.append(r)
            if len(block) >= per:
                flush()
        flush()
    if truncated_at:
        partial = True
        limits.append(f"Stopped at sheet {truncated_at[0]} row {truncated_at[1]}: the max_cells limit ({max_cells}) was reached. Later rows and sheets are not extracted.")
    if heuristic_headers:
        limits.append("Header rows detected heuristically (" + "; ".join(heuristic_headers) + "). Pass header=<row> or header=0 to override.")
    return {"method": method, "coverage": "partial" if partial else "complete", "limits": limits, "passages": passages}


# ----- adapters ---------------------------------------------------------------
class XlsxStdlib(Adapter):
    name = "xlsx-stdlib"
    version = VERSION
    media_types = ("xlsx",)
    default_params = {"rows_per_passage": 25, "max_cells": 200000, "header": "auto"}

    def extract(self, data: bytes, filename: str, params: dict) -> dict:
        values = xlsx_read.read(data)
        info = _package_info(data)
        limits, partial = [], False
        shared_total, no_cache, hidden, charts = 0, 0, [], []
        sheets = []
        for meta in info["sheets"]:
            cells = values.get(meta["name"], {})
            grid: dict[int, dict[int, dict]] = {}
            for a, cell in cells.items():
                r, c = xlsx_read.split_ref(a)
                cell = dict(cell)
                st = meta["styles"].get(a)
                if st in info["date_styles"] and isinstance(cell.get("value"), (int, float)) and not isinstance(cell.get("value"), bool):
                    cell["display"] = _serial_to_iso(cell["value"], info["date1904"])
                if a in meta["shared"] and not cell.get("formula"):
                    cell["shared_formula_from"] = meta["shared"][a]
                    shared_total += 1
                if cell.get("formula") and cell.get("value") is None:
                    no_cache += 1
                grid.setdefault(r, {})[c] = cell
            for m in meta["merged"]:
                top = m.split(":")[0]
                r, c = xlsx_read.split_ref(top)
                if r in grid and c in grid[r]:
                    grid[r][c]["merged"] = m
            flags = []
            if meta["state"] != "visible":
                flags.append(f"This sheet is {meta['state']} in the workbook.")
                hidden.append(meta["name"])
            if meta["chartsheet"]:
                flags.append("This is a chart sheet; the chart is not extracted.")
                charts.append(meta["name"])
            sheets.append({"name": meta["name"], "grid": grid, "merged": meta["merged"], "flags": flags})
        if hidden:
            limits.append(f"Hidden sheets extracted and flagged: {', '.join(hidden)}.")
        if charts:
            partial = True
            limits.append(f"Chart sheets not extracted: {', '.join(charts)}.")
        if shared_total:
            partial = True
            limits.append(f"{shared_total} cell(s) use a shared formula stored once at its anchor cell; their formula text is not reconstructed (see shared_formula_from), values are kept.")
        if no_cache:
            partial = True
            limits.append(f"{no_cache} formula cell(s) have no cached value (the workbook was not recalculated when saved); only the formula is kept.")
        if info["parts"]:
            partial = True
            limits.append("Present but not extracted: " + ", ".join(f"{label} ({n})" for label, n in info["parts"].items()) + ".")
        if info["date_styles"]:
            limits.append("Date-formatted cells are shown as ISO dates (display) with the stored serial number kept as value.")
        limits += [NOTE_FORMATS, NOTE_SKIPPED]
        return _build(sheets, params, f"xlsx-stdlib-v{VERSION}", limits, partial)


class CsvStdlib(Adapter):
    name = "csv-stdlib"
    version = VERSION
    media_types = ("csv",)
    default_params = {"rows_per_passage": 25, "max_cells": 200000, "header": "auto"}

    def extract(self, data: bytes, filename: str, params: dict) -> dict:
        limits = []
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", errors="replace")
            limits.append("Not valid UTF-8; decoded as Windows-1252. Check accented characters against the original.")
        sample = text[:65536]
        delim = params.get("delimiter")
        if not delim:
            if filename.lower().endswith(".tsv"):
                delim = "\t"
            else:
                try:
                    delim = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
                except csv.Error:
                    delim = ","
        grid: dict[int, dict[int, dict]] = {}
        for r, row in enumerate(csv.reader(io.StringIO(text), delimiter=delim), 1):
            for c, v in enumerate(row, 1):
                if v != "":
                    grid.setdefault(r, {})[c] = {"value": v, "formula": None}
        limits += [f"Delimiter {delim!r}. CSV has no types or formulas: values are kept as text exactly as written.", NOTE_SKIPPED.split(";")[0] + "."]
        name = PurePath(filename).stem or "csv"
        return _build([{"name": name, "grid": grid, "merged": []}], params, f"csv-stdlib-v{VERSION}", limits, False)


register(XlsxStdlib())
register(CsvStdlib())
