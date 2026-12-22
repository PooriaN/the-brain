import os
import unittest
from unittest import mock

import m3_helpers as h

from brain import extract, extras
from brain.ingest import registry

DOCX = h.ROOT / "docs" / "sources" / "Alan_Watts_Brain_Research.docx"


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self._env = mock.patch.dict(os.environ, {}, clear=False)
        self._env.start()
        os.environ["BRAIN_EXTRAS_PYTHON"] = ""  # empty: no extras environment

    def tearDown(self):
        self._env.stop()

    @unittest.skipUnless(DOCX.exists(), "needs the private sample document docs/sources/Alan_Watts_Brain_Research.docx")
    def test_default_adapters_match_m1_extractor_exactly(self):
        for data, name in [(h.NOTE, "notes.md"), (b"one\n\ntwo\n", "a.txt"), (DOCX.read_bytes(), DOCX.name)]:
            via_registry = registry.run(data, name)
            legacy = extract.extract(data, name)
            for k in ("method", "coverage", "limits", "passages"):
                self.assertEqual(via_registry[k], legacy[k], (name, k))

    @unittest.skipUnless(DOCX.exists(), "needs the private sample document docs/sources/Alan_Watts_Brain_Research.docx")
    def test_detection_by_content_and_extension(self):
        self.assertEqual(registry.detect(h.simple_workbook(), "plan.xlsx")["media_type"], "xlsx")
        d = registry.detect(h.simple_workbook(), "plan.bin")
        self.assertEqual((d["media_type"], d["by_content"]), ("xlsx", "xlsx"))
        d = registry.detect(DOCX.read_bytes(), "misnamed.xlsx")
        self.assertEqual(d["media_type"], "docx")
        self.assertIn("warning", d)
        self.assertEqual(registry.detect(b"%PDF-1.7", "x")["media_type"], "pdf")
        self.assertEqual(registry.detect(b"<!DOCTYPE html><p>x", "page")["media_type"], "html")
        self.assertEqual(registry.detect(b"a,b\n1,2\n", "t.csv")["media_type"], "csv")
        self.assertEqual(registry.detect(b"\x00\x01", "blob.bin")["media_type"], "unknown")

    def test_docling_registered_but_not_installed(self):
        names = {a["name"]: a for a in registry.adapters()}
        self.assertIn("docling", names)
        self.assertFalse(names["docling"]["available"])
        self.assertIn("not installed", names["docling"]["detail"])
        for fn in ("a.pdf", "a.pptx", "a.html"):
            r = registry.run(b"%PDF-1.4" if fn.endswith("pdf") else b"<html></html>", fn)
            self.assertEqual(r["coverage"], "none")
            self.assertIsNone(r["adapter"])
            self.assertIn("Docling is not installed", r["limits"][0])

    @unittest.skipUnless(DOCX.exists(), "needs the private sample document docs/sources/Alan_Watts_Brain_Research.docx")
    def test_docx_falls_back_to_stdlib_when_docling_missing(self):
        r = registry.run(DOCX.read_bytes(), DOCX.name)
        self.assertEqual(r["adapter"], "docx-stdlib")
        with self.assertRaises(Exception):
            registry.get("docling").extract(b"", "x.pdf", {})

    @unittest.skipUnless(DOCX.exists(), "needs the private sample document docs/sources/Alan_Watts_Brain_Research.docx")
    def test_explicit_unavailable_adapter_reports_reason(self):
        r = registry.run(DOCX.read_bytes(), DOCX.name, adapter="docling")
        self.assertIsNone(r["adapter"])
        self.assertIn("docling", r["limits"][0])

    def test_extras_detection_without_env(self):
        self.assertIsNone(extras.extras_python())
        self.assertFalse(extras.in_extras("docling"))
        self.assertEqual(extras.where("json"), "process")

    def test_adapter_failure_keeps_original(self):
        r = registry.run(b"PK\x03\x04 not a zip", "broken.xlsx")
        self.assertEqual(r["coverage"], "none")
        self.assertIn("failed", r["limits"][0])


class SpreadsheetTests(unittest.TestCase):
    def setUp(self):
        self.r = registry.run(h.budget_workbook(), "budget.xlsx")
        self.ps = self.r["passages"]

    def test_metadata_and_honest_limits(self):
        self.assertEqual(self.r["adapter"], "xlsx-stdlib")
        self.assertEqual(self.r["coverage"], "partial")
        limits = " ".join(self.r["limits"])
        for needle in ("Hidden sheets extracted and flagged: Notes", "shared formula", "no cached value", "drawings", "Header rows detected heuristically"):
            self.assertIn(needle, limits)

    def test_sheet_summary_has_header_and_merges(self):
        s = self.ps[0]
        self.assertEqual((s["kind"], s["sheet"], s["header_row"], s["range"]), ("sheet", "Budget", 3, "A1:D6"))
        self.assertEqual(s["headers"], {"A": "Item", "B": "Amount", "C": "Due", "D": "Double"})
        self.assertEqual(s["merged"], ["A1:D1"])
        self.assertIn("Merged ranges: A1:D1", s["text"])

    def test_rows_keep_addresses_values_formulas(self):
        rows = [p for p in self.ps if p["kind"] == "sheet_rows" and p["sheet"] == "Budget"]
        title, data = rows
        self.assertEqual(title["cells"][0], {"ref": "A1", "value": "Budget 2026", "formula": None, "merged": "A1:D1"})
        self.assertEqual(data["rows"], [4, 6])
        cells = {c["ref"]: c for c in data["cells"]}
        self.assertEqual(cells["B6"]["formula"], "SUM(B4:B5)")
        self.assertEqual(cells["B6"]["value"], 1500.5)
        self.assertEqual(cells["B4"]["header"], "Amount")
        self.assertEqual(cells["C4"]["value"], 46023)
        self.assertEqual(cells["C4"]["display"], "2026-01-01")
        self.assertEqual(cells["C5"]["display"], "2026-02-01")
        self.assertEqual(cells["D5"]["shared_formula_from"], "D4")
        self.assertIsNone(cells["D6"]["value"])
        self.assertIn("Amount (B4): 1200", data["text"])
        self.assertIn("Amount (B6): 1500.5 [formula =SUM(B4:B5)]", data["text"])
        self.assertIn("Double (D6): (no cached value)", data["text"])

    def test_hidden_sheet_flagged(self):
        notes = [p for p in self.ps if p.get("sheet") == "Notes"]
        self.assertIn("hidden", notes[0]["text"])
        self.assertIn("A1: secret", notes[1]["text"])

    def test_ordinals_are_sequential(self):
        self.assertEqual([p["ordinal"] for p in self.ps], list(range(1, len(self.ps) + 1)))

    def test_row_blocks_and_truncation(self):
        r = registry.run(h.simple_workbook(10), "plan.xlsx", params={"rows_per_passage": 4})
        blocks = [p["rows"] for p in r["passages"] if p["kind"] == "sheet_rows"]
        self.assertEqual(blocks, [[2, 5], [6, 9], [10, 11]])
        self.assertEqual(r["coverage"], "complete")
        r = registry.run(h.simple_workbook(10), "plan.xlsx", params={"max_cells": 7})
        self.assertEqual(r["coverage"], "partial")
        self.assertTrue(any("max_cells" in x for x in r["limits"]))

    def test_header_override(self):
        r = registry.run(h.simple_workbook(2), "plan.xlsx", params={"header": 0})
        self.assertIsNone(r["passages"][0]["header_row"])
        self.assertIn("A1: Name", r["passages"][1]["text"])

    def test_date1904(self):
        body = "<sheetData>" + h.row(1, h.c("A1", 0, s=1)) + "</sheetData>"
        r = registry.run(h.make_xlsx([("S", body, None)], styles=h.DATE_STYLES, date1904=True), "d.xlsx")
        self.assertEqual(r["passages"][1]["cells"][0]["display"], "1904-01-01")

    def test_csv(self):
        data = 'Name;Days\n"Design; review";3\nBuild;5\n'.encode()
        r = registry.run(data, "plan.csv")
        self.assertEqual(r["adapter"], "csv-stdlib")
        self.assertEqual(r["coverage"], "complete")
        rows = r["passages"][1]
        self.assertIn("Name (A2): Design; review; Days (B2): 3", rows["text"])
        self.assertEqual(rows["cells"][1], {"ref": "B2", "value": "3", "formula": None, "header": "Days"})

    def test_csv_non_utf8(self):
        r = registry.run("Name,City\nA,K\xf6ln\n".encode("cp1252"), "c.csv")
        self.assertIn("K\xf6ln", r["passages"][1]["text"])
        self.assertTrue(any("Windows-1252" in x for x in r["limits"]))


class AddSourceRoutingTests(unittest.TestCase, h.TempBrain):
    def setUp(self):
        self.make_brain()

    def tearDown(self):
        self.drop_brain()

    def test_add_source_gets_citable_cells(self):
        res = self.brain.add_source(data=h.budget_workbook(), filename="budget.xlsx", actor=h.AGENT)
        self.assertGreater(res["passages"], 0)
        sid = res["source_id"]
        p = self.brain.get(f"{sid}:p3")
        self.assertIn("Licences", p["text"])
        self.assertEqual(p["source"]["coverage"], "partial")
        rec = {"id": "clm-licences", "kind": "claim", "status": "draft", "attribution": "source_states", "scope": "budget 2026",
               "statement": "Licences cost 1200.", "rationale": {"status": "missing"}, "qualifications": [], "relations": [],
               "evidence": [{"passage": f"{sid}:p3", "quote": "Amount (B4): 1200"}]}
        out = self.brain.submit_change({"op_id": "cite-cell", "base_revision": self.brain.store.head(), "summary": "cite", "operations": [{"op": "put_record", "record": rec}]}, h.AGENT)
        self.assertFalse(out["duplicate"])

    def test_pdf_preserved_with_not_installed_limit(self):
        res = self.brain.add_source(data=b"%PDF-1.4 fake", filename="paper.pdf", actor=h.AGENT)
        self.assertEqual((res["passages"], res["coverage"]), (0, "none"))
        self.assertIn("Docling is not installed", res["limits"][0])


if __name__ == "__main__":
    unittest.main()
