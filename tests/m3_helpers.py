"""Shared fixtures for the M3 tests: hand-built workbooks and temporary stores."""

import os
import sys
import tempfile
import zipfile
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain.service import Brain  # noqa: E402

os.environ.setdefault("BRAIN_ENGINE", "sqlite")  # the Postgres engine has its own tests on a throwaway database

MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
RELS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
AGENT = {"kind": "agent", "name": "test"}

NOTE = b"""# Estimation notes

Integration work for the client portal took six person-days in phase two.

This figure assumes the client supplies a stable API before the phase starts.
"""


def make_xlsx(sheets, styles=None, extra_parts=None, date1904=False) -> bytes:
    """sheets: [(name, sheetData_and_more_xml, state or None)]."""
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        entries, rels = [], []
        for i, (name, body, state) in enumerate(sheets, 1):
            st = f' state="{state}"' if state else ""
            entries.append(f'<sheet name="{name}" sheetId="{i}"{st} r:id="rId{i}"/>')
            rels.append(f'<Relationship Id="rId{i}" Type="{RELS}/worksheet" Target="worksheets/sheet{i}.xml"/>')
            z.writestr(f"xl/worksheets/sheet{i}.xml", f'<?xml version="1.0"?><worksheet xmlns="{MAIN}">{body}</worksheet>')
        pr = '<workbookPr date1904="1"/>' if date1904 else ""
        z.writestr("xl/workbook.xml", f'<?xml version="1.0"?><workbook xmlns="{MAIN}" xmlns:r="{RELS}">{pr}<sheets>{"".join(entries)}</sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", f'<?xml version="1.0"?><Relationships xmlns="{PKG}">{"".join(rels)}</Relationships>')
        if styles:
            z.writestr("xl/styles.xml", styles)
        for path, data in (extra_parts or {}).items():
            z.writestr(path, data)
    return buf.getvalue()


def c(ref, v=None, t=None, f=None, s=None, shared=None):
    """One <c> element. shared=(si, anchor_text_or_None)."""
    attrs = f' r="{ref}"' + (f' t="{t}"' if t else "") + (f' s="{s}"' if s is not None else "")
    inner = ""
    if shared:
        si, text = shared
        inner += f'<f t="shared" si="{si}"' + (f">{text}</f>" if text else "/>")
    elif f:
        inner += f"<f>{f}</f>"
    if t == "inlineStr":
        inner += f"<is><t>{v}</t></is>"
    elif v is not None:
        inner += f"<v>{v}</v>"
    return f"<c{attrs}>{inner}</c>"


def row(n, *cells):
    return f'<row r="{n}">{"".join(cells)}</row>'


DATE_STYLES = (
    f'<?xml version="1.0"?><styleSheet xmlns="{MAIN}"><numFmts count="1"><numFmt numFmtId="164" formatCode="dd/mm/yyyy"/></numFmts>'
    '<cellXfs count="3"><xf numFmtId="0"/><xf numFmtId="14"/><xf numFmtId="164"/></cellXfs></styleSheet>'
)


def budget_workbook() -> bytes:
    """A title row, a header row, data with a date, formulas, a shared formula, a merge and a hidden sheet."""
    s1 = "<sheetData>" + "".join([
        row(1, c("A1", "Budget 2026", t="inlineStr")),
        row(3, c("A3", "Item", t="inlineStr"), c("B3", "Amount", t="inlineStr"), c("C3", "Due", t="inlineStr"), c("D3", "Double", t="inlineStr")),
        row(4, c("A4", "Licences", t="inlineStr"), c("B4", 1200), c("C4", 46023, s=1), c("D4", 2400, shared=("0", "B4*2"))),
        row(5, c("A5", "Hosting", t="inlineStr"), c("B5", 300.5), c("C5", 46054, s=2), c("D5", 601, shared=("0", None))),
        row(6, c("A6", "Total", t="inlineStr"), c("B6", 1500.5, f="SUM(B4:B5)"), c("D6", None, f="SUM(D4:D5)")),
    ]) + '</sheetData><mergeCells count="1"><mergeCell ref="A1:D1"/></mergeCells>'
    s2 = "<sheetData>" + row(1, c("A1", "secret", t="inlineStr")) + "</sheetData>"
    return make_xlsx([("Budget", s1, None), ("Notes", s2, "hidden")], styles=DATE_STYLES,
                     extra_parts={"xl/drawings/drawing1.xml": "<x/>"})


def simple_workbook(n_rows=6) -> bytes:
    rows = [row(1, c("A1", "Name", t="inlineStr"), c("B1", "Days", t="inlineStr"))]
    rows += [row(r, c(f"A{r}", f"Task {r}", t="inlineStr"), c(f"B{r}", r)) for r in range(2, n_rows + 2)]
    return make_xlsx([("Plan", "<sheetData>" + "".join(rows) + "</sheetData>", None)])


class TempBrain:
    def make_brain(self):
        self._tmp = tempfile.TemporaryDirectory()
        t = Path(self._tmp.name)
        self.tmp_path = t
        self.brain = Brain(t / "store", t / "cache", drafts_path=t / "drafts")
        self.brain.init()
        self._env = {k: os.environ.pop(k) for k in ("BRAIN_EXTRAS_PYTHON", "BRAIN_EMBEDDINGS", "BRAIN_SUPPORT_JUDGE") if k in os.environ}
        os.environ["BRAIN_EXTRAS_PYTHON"] = ""  # empty: never use the project's real extras environment in tests
        return self.brain

    def drop_brain(self):
        os.environ.pop("BRAIN_EXTRAS_PYTHON", None)
        os.environ.update(self._env)
        self._tmp.cleanup()
