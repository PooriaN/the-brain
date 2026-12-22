import contextlib
import io
import json
import os
import unittest
from unittest import mock

import m3_helpers as h

from brain import cli
from brain.ingest import registry, versions
from brain.ingest.registry import Adapter
from brain.service import Brain, NotAuthority, ValidationFailed


class MarkdownLines(Adapter):
    """A second markdown adapter for tests: one passage per non-empty line."""

    name = "markdown-lines-test"
    version = "1"
    media_types = ("markdown",)
    default_params = {"min_len": 1}

    def extract(self, data, filename, params):
        lines = [x.strip("# ").strip() for x in data.decode().splitlines()]
        lines = [x for x in lines if len(x) >= params["min_len"]]
        return {"method": f"markdown-lines-test-v{self.version}", "coverage": "complete", "limits": [],
                "passages": [{"ordinal": i, "kind": "line", "text": t, "heading_path": []} for i, t in enumerate(lines, 1)]}


registry._load_builtin()
registry.register(MarkdownLines())


class VersionTests(unittest.TestCase, h.TempBrain):
    def setUp(self):
        self.make_brain()
        self.sid = self.brain.add_source(data=h.NOTE, filename="notes.md", title="Estimation notes", actor=h.AGENT)["source_id"]

    def tearDown(self):
        self.drop_brain()

    def head(self):
        return self.brain.store.head()

    def test_legacy_source_needs_no_migration(self):
        ex = versions.list_extractions(self.brain.snapshot(), self.sid)
        self.assertEqual(len(ex), 1)
        self.assertEqual((ex[0]["key"], ex[0]["adapter"], ex[0]["current"]), ("legacy", "markdown-stdlib", True))
        ps = versions.current_passages(self.brain.snapshot(), self.sid)
        self.assertEqual(ps[1]["id"], f"{self.sid}:p2")

    def test_same_adapter_as_legacy_writes_nothing(self):
        before = self.head()
        res = versions.reextract(self.brain, self.sid, actor=h.AGENT)
        self.assertTrue(res["unchanged"])
        self.assertEqual(self.head(), before)

    def test_new_adapter_adds_version_and_old_ids_resolve(self):
        old_text = self.brain.get(f"{self.sid}:p2")["text"]
        res = versions.reextract(self.brain, self.sid, "markdown-lines-test", actor=h.AGENT)
        key = res["key"]
        self.assertRegex(key, versions.KEY_RE)
        self.assertEqual(res["current"], key)
        self.assertEqual(res["comparison"]["previous_extraction"], "legacy")
        self.assertEqual(res["comparison"]["previous_passages_carried_over"], 3)
        snap = self.brain.snapshot()
        # Same source, no new source, legacy file untouched.
        self.assertEqual(len(snap.glob("sources/", "/source.json")), 1)
        self.assertEqual(self.brain.get(f"{self.sid}:p2")["text"], old_text)
        r = versions.PassageResolver(snap)
        self.assertEqual(r.get(f"{self.sid}:p2")["extraction"], "legacy")
        newp = r.get(f"{self.sid}:{key}:p2")
        self.assertEqual(newp["extraction"], key)
        self.assertIsNone(r.get(f"{self.sid}:{key}:p999"))
        self.assertIsNone(r.get("src-000000000000:x00000000:p1"))
        meta = snap.read_json(f"sources/{self.sid}/extractions/{key}/extraction.json")
        self.assertEqual((meta["adapter"], meta["adapter_version"], meta["params"]), ("markdown-lines-test", "1", {"min_len": 1}))
        self.assertEqual(meta["carried_from"]["map"][f"{self.sid}:p2"], f"{self.sid}:{key}:p2")
        self.assertEqual(versions.current_key(snap, self.sid), key)
        self.assertTrue(all(p["id"].startswith(f"{self.sid}:{key}:") for p in versions.current_passages(snap, self.sid)))
        change = snap.read_json(f"changes/{res['op_id']}.json")
        self.assertEqual(change["type"], "reextract_source")

    def test_existing_citation_survives_reextraction(self):
        rec = {"id": "clm-six", "kind": "claim", "status": "draft", "attribution": "source_states", "scope": "portal",
               "statement": "Integration took six person-days.", "rationale": {"status": "missing"}, "qualifications": [], "relations": [],
               "evidence": [{"passage": f"{self.sid}:p2", "quote": "six person-days"}]}
        self.brain.submit_change({"op_id": "cite-six", "base_revision": self.head(), "summary": "c", "operations": [{"op": "put_record", "record": rec}]}, h.AGENT)
        versions.reextract(self.brain, self.sid, "markdown-lines-test", actor=h.AGENT)
        got = self.brain.get("clm-six")
        self.assertEqual(got["evidence"][0]["passage"], f"{self.sid}:p2")
        self.assertIn("six person-days", self.brain.get(f"{self.sid}:p2")["text"])

    def test_idempotent_and_param_sensitive(self):
        a = versions.reextract(self.brain, self.sid, "markdown-lines-test", actor=h.AGENT)
        head = self.head()
        b = versions.reextract(self.brain, self.sid, "markdown-lines-test", actor=h.AGENT)
        self.assertTrue(b["duplicate"])
        self.assertEqual(self.head(), head)
        c = versions.reextract(self.brain, self.sid, "markdown-lines-test", {"min_len": 40}, actor=h.AGENT)
        self.assertNotEqual(a["key"], c["key"])
        self.assertEqual(c["comparison"]["previous_extraction"], a["key"])
        self.assertEqual(len(versions.list_extractions(self.brain.snapshot(), self.sid)), 3)

    def test_keep_current_and_set_current(self):
        res = versions.reextract(self.brain, self.sid, "markdown-lines-test", actor=h.AGENT, make_current=False)
        snap = self.brain.snapshot()
        self.assertEqual(versions.current_key(snap, self.sid), "legacy")
        self.assertEqual(res["current"], "legacy")
        out = versions.set_current(self.brain, self.sid, res["key"], h.AGENT)
        self.assertTrue(out["changed"])
        self.assertEqual(versions.current_key(self.brain.snapshot(), self.sid), res["key"])
        self.assertFalse(versions.set_current(self.brain, self.sid, res["key"], h.AGENT)["changed"])
        versions.set_current(self.brain, self.sid, "legacy", h.AGENT)
        self.assertEqual(versions.current_key(self.brain.snapshot(), self.sid), "legacy")
        # Re-running the extraction switches back to it without writing a new copy.
        again = versions.reextract(self.brain, self.sid, "markdown-lines-test", actor=h.AGENT)
        self.assertTrue(again["duplicate"])
        self.assertEqual(versions.current_key(self.brain.snapshot(), self.sid), res["key"])
        with self.assertRaises(ValidationFailed):
            versions.set_current(self.brain, self.sid, "x12345678", h.AGENT)

    def test_unavailable_adapter_and_unknown_source(self):
        with self.assertRaises(ValidationFailed) as cm:
            versions.reextract(self.brain, self.sid, "docling", actor=h.AGENT)
        self.assertIn("not installed", " ".join(cm.exception.errors))
        with self.assertRaises(ValidationFailed):
            versions.reextract(self.brain, "src-000000000000", actor=h.AGENT)

    def test_only_the_authority_may_reextract(self):
        other = Brain(self.brain.store.root, self.tmp_path / "cache", writer_id="cloud-copy")
        with self.assertRaises(NotAuthority):
            versions.reextract(other, self.sid, "markdown-lines-test", actor=h.AGENT)

    def test_spreadsheet_reextraction_with_new_params(self):
        sid = self.brain.add_source(data=h.simple_workbook(6), filename="plan.xlsx", actor=h.AGENT)["source_id"]
        before = self.brain.get(f"{sid}:p2")["text"]
        res = versions.reextract(self.brain, sid, params={"rows_per_passage": 2}, actor=h.AGENT)
        self.assertEqual(res["passages"], 4)
        self.assertEqual(self.brain.get(f"{sid}:p2")["text"], before)
        new = versions.PassageResolver(self.brain.snapshot()).get(f"{sid}:{res['key']}:p2")
        self.assertEqual(new["rows"], [2, 3])


class CliTests(unittest.TestCase, h.TempBrain):
    def setUp(self):
        self.make_brain()
        self._p = mock.patch.dict(os.environ, {"BRAIN_CACHE": str(self.tmp_path / "cache"), "BRAIN_DRAFTS": str(self.tmp_path / "drafts")})
        self._p.start()

    def tearDown(self):
        self._p.stop()
        self.drop_brain()

    def run_cli(self, *argv):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.main(["--store", str(self.brain.store.root), *argv])
        return json.loads(buf.getvalue())

    def test_ingest_reextract_list(self):
        f = self.tmp_path / "plan.xlsx"
        f.write_bytes(h.simple_workbook(3))
        det = self.run_cli("ingest", str(f), "--detect-only")
        self.assertEqual(det["detection"]["media_type"], "xlsx")
        self.assertEqual(det["adapters"][0]["name"], "xlsx-stdlib")
        res = self.run_cli("ingest", str(f), "--title", "Plan")
        self.assertGreater(res["passages"], 0)
        sid = res["source_id"]
        out = self.run_cli("reextract", sid, "--param", "rows_per_passage=1")
        self.assertEqual(out["passages"], 4)
        listed = self.run_cli("reextract", sid, "--list")
        self.assertEqual([e["current"] for e in listed], [False, True])
        adapters = {a["name"] for a in self.run_cli("ingest", "--list-adapters")}
        self.assertTrue({"docx-stdlib", "xlsx-stdlib", "csv-stdlib", "docling"} <= adapters)

    @mock.patch("brain.semantic.OllamaBackend.available", lambda self: (False, "not contacted in tests"))
    def test_semantic_and_support_commands_degrade_honestly(self):
        f = self.tmp_path / "n.md"
        f.write_bytes(h.NOTE)
        sid = self.run_cli("ingest", str(f))["source_id"]
        status = {s["backend"]: s["available"] for s in self.run_cli("semantic-index", "--status") if s["backend"] != "ollama"}
        self.assertEqual(status, {"none": False, "fastembed": False, "sentence-transformers": False})
        with self.assertRaises(SystemExit):
            self.run_cli("semantic-index", "--backend", "none")
        res = self.run_cli("semantic-search", "stable API", "--backend", "none")
        self.assertEqual(res["results"][0]["id"], f"{sid}:p3")
        chk = self.run_cli("support-check", "--claim", "The API is stable.", "--passage", f"{sid}:p3")
        self.assertEqual((chk["verdict"], chk["judge"]), ("unknown", "none"))

    def test_ingest_with_adapter_adds_extraction(self):
        f = self.tmp_path / "n.md"
        f.write_bytes(h.NOTE)
        res = self.run_cli("ingest", str(f), "--adapter", "markdown-lines-test")
        self.assertEqual(res["reextraction"]["adapter"], "markdown-lines-test")


if __name__ == "__main__":
    unittest.main()
