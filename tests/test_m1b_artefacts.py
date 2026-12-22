"""M1b: generated workbook, scoped change verification, failed render, reconciliation, rules."""

import hashlib
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_m1a import USER  # noqa: E402

from brain import artefacts, office, xlsx_read  # noqa: E402
from brain.service import Brain, ValidationFailed  # noqa: E402
from fixtures import synthetic  # noqa: E402

HAS_LO = office.version() is not None


class ArtefactBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # One LibreOffice profile for the class keeps conversions fast.
        cls.shared_cache = Path(tempfile.mkdtemp(prefix="brain-lo-"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.shared_cache, ignore_errors=True)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.brain = Brain(t / "store", self.shared_cache)
        self.brain.init()
        self.fx = synthetic.load(self.brain)
        self.exports = t / "exports"

    def tearDown(self):
        self.tmp.cleanup()

    def change(self, rid, actor=None, **fields):
        r = {k: v for k, v in self.brain.get(rid).items() if k not in ("type", "approval_check")}
        r.update(fields)
        return self.brain.submit_change(
            {"op_id": f"chg-{rid}-{hashlib.sha1(repr(fields).encode()).hexdigest()[:8]}", "base_revision": self.brain.store.head(), "summary": f"change {rid}",
             "operations": [{"op": "put_record", "record": r}]},
            actor or {"kind": "agent", "name": "t"},
        )


class RenderTests(ArtefactBase):
    @unittest.skipUnless(HAS_LO, "LibreOffice not installed")
    def test_render_passes_independent_checks_and_is_deterministic(self):
        res = artefacts.render(self.brain, synthetic.ARTEFACT, self.exports)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["checks"], {"readback": "passed", "libreoffice_recalculated_values": "passed", "pdf_export": "produced"})
        out = self.exports / synthetic.ARTEFACT
        self.assertTrue((out / f"{synthetic.ARTEFACT}.pdf").exists())
        first = (out / f"{synthetic.ARTEFACT}.xlsx").read_bytes()
        res2 = artefacts.render(self.brain, synthetic.ARTEFACT, self.exports)
        self.assertEqual(res2["sha256"], res["sha256"])
        self.assertEqual((out / f"{synthetic.ARTEFACT}.xlsx").read_bytes(), first)
        sheets = xlsx_read.read(first)
        _, summary = xlsx_read.table(sheets["Summary"], "Measure")
        # SSO 6+2, invoices 4+1, accessibility base 5 (high case 8 excluded); live chat out of scope
        self.assertEqual(summary["Base effort in scope (person-days)"]["Value"]["value"], 18)
        self.assertEqual(summary["In-scope requirements"]["Value"]["value"], 3)

    def test_failed_render_keeps_last_valid_and_names_pending_revision(self):
        ok = artefacts.render(self.brain, synthetic.ARTEFACT, self.exports)
        self.assertTrue(ok["ok"], ok)
        path = self.exports / synthetic.ARTEFACT / f"{synthetic.ARTEFACT}.xlsx"
        before = path.read_bytes()
        self.change("req-languages", scope_status="in_scope")
        for mode in ("build", "corrupt"):
            with self.subTest(mode=mode):
                bad = artefacts.render(self.brain, synthetic.ARTEFACT, self.exports, _fail=mode)
                self.assertFalse(bad["ok"])
                self.assertEqual(bad["pending_revision"], self.brain.store.head())
                self.assertEqual(bad["kept_last_valid"]["revision"], ok["revision"])
                self.assertEqual(path.read_bytes(), before)
        good = artefacts.render(self.brain, synthetic.ARTEFACT, self.exports)
        self.assertTrue(good["ok"])
        self.assertNotEqual(path.read_bytes(), before)


class ScopedChangeTests(ArtefactBase):
    def test_scope_change_changes_only_that_row_and_declared_totals(self):
        old = self.brain.store.head()
        self.change("req-invoices", scope_status="out_of_scope")
        res = artefacts.verify_change(self.brain, synthetic.ARTEFACT, old, self.brain.store.head())
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["changed_records"], ["req-invoices"])
        cells = {c.split(":")[0] for c in res["changed_cells"]}
        self.assertEqual(cells, {
            "Requirements[req-invoices][Scope status]",
            "Summary[In-scope requirements][Value]",
            "Summary[Out-of-scope requirements][Value]",
            "Summary[Base effort in scope (person-days)][Value]",
        })

    def test_estimate_change_propagates_to_requirement_and_total(self):
        old = self.brain.store.head()
        self.change("est-sso-test", value=3)
        res = artefacts.verify_change(self.brain, synthetic.ARTEFACT, old, self.brain.store.head())
        self.assertTrue(res["ok"], res)
        cells = {c.split(":")[0] for c in res["changed_cells"]}
        self.assertEqual(cells, {"Estimates[est-sso-test][Value]", "Requirements[req-sso][Base estimate (person-days)]", "Summary[Base effort in scope (person-days)][Value]"})

    def test_renderer_bug_is_caught(self):
        """If the renderer touched an unrelated cell, the check fails."""
        old = self.brain.store.head()
        self.change("req-invoices", scope_status="out_of_scope")
        real = artefacts.build_workbook

        def buggy(model, title, created):
            if model["Requirements"]["req-invoices"]["Scope status"] == "out_of_scope":
                model = {**model, "Requirements": {**model["Requirements"], "req-sso": {**model["Requirements"]["req-sso"], "Requirement": "Rewritten"}}}
            return real(model, title, created)

        artefacts.build_workbook = buggy
        try:
            res = artefacts.verify_change(self.brain, synthetic.ARTEFACT, old, self.brain.store.head())
        finally:
            artefacts.build_workbook = real
        self.assertFalse(res["ok"])
        self.assertTrue(any("req-sso" in u for u in res["unexpected_changes"]))

    def test_adding_a_row_does_not_shift_other_cells(self):
        old = self.brain.store.head()
        r = {k: v for k, v in self.brain.get("req-sso").items() if k not in ("type", "approval_check", "revision", "updated", "last_op", "created")}
        r.update(id="req-aaa-first", statement="An earlier-sorting requirement.", scope_status="to_be_decided")
        self.brain.submit_change({"op_id": "add-row", "base_revision": self.brain.store.head(), "summary": "add", "operations": [{"op": "put_record", "record": r}]}, {"kind": "agent", "name": "t"})
        res = artefacts.verify_change(self.brain, synthetic.ARTEFACT, old, self.brain.store.head())
        self.assertTrue(res["ok"], res)
        self.assertTrue(all(c.startswith(("Requirements[req-aaa-first]", "Summary[To-be-decided")) for c in res["changed_cells"]), res["changed_cells"])


class ReconcileTests(ArtefactBase):
    def write_edited(self, mutate):
        artefacts.render(self.brain, synthetic.ARTEFACT, self.exports)
        snap = self.brain.snapshot()
        d = artefacts.load_definition(self.brain, snap, synthetic.ARTEFACT)
        reqs, ests = artefacts.collect(self.brain, snap, d)
        model = artefacts.expected_model(reqs, ests, d, snap.rev)
        mutate(model)
        p = Path(self.tmp.name) / "edited.xlsx"
        p.write_bytes(artefacts.build_workbook(model, d["title"], "2026-10-10T00:00:00Z"))
        return p

    def test_edited_workbook_becomes_proposals_not_authority(self):
        def mutate(m):
            m["Requirements"]["req-languages"]["Scope status"] = "in_scope"
            m["Estimates"]["est-invoices-build"]["Value"] = 7
            m["Summary"]["Base effort in scope (person-days)"]["Value"] = 999
        p = self.write_edited(mutate)
        before = self.brain.get("req-languages")
        res = artefacts.reconcile(self.brain, synthetic.ARTEFACT, p)
        self.assertTrue(res["submitted"])
        self.assertEqual(res["proposed"], ["est-invoices-build", "req-languages"])
        self.assertTrue(any("Summary" in n["cell"] for n in res["not_reconciled"]))
        after = self.brain.get("req-languages")
        # the workbook edit is held as a proposal; the canonical value is untouched
        self.assertEqual(after["scope_status"], "to_be_decided")
        self.assertEqual(after["pending_change"]["proposed"]["scope_status"], "in_scope")
        self.assertIn("exported workbook", after["pending_change"]["review_question"])
        self.assertEqual(before["scope_status"], "to_be_decided")
        self.assertIn("req-languages", self.brain.status()["needs_review"])
        # replaying the same file is idempotent
        again = artefacts.reconcile(self.brain, synthetic.ARTEFACT, p)
        self.assertTrue(again["receipt"]["duplicate"])

    def test_reject_restores_and_accept_applies_after_render(self):
        p = self.write_edited(lambda m: m["Requirements"]["req-languages"].__setitem__("Scope status", "in_scope"))
        artefacts.reconcile(self.brain, synthetic.ARTEFACT, p)

        def scope_in_workbook():
            snap = self.brain.snapshot()
            d = artefacts.load_definition(self.brain, snap, synthetic.ARTEFACT)
            reqs, ests = artefacts.collect(self.brain, snap, d)
            return artefacts.expected_model(reqs, ests, d, snap.rev)["Requirements"].get("req-languages", {}).get("Scope status")

        self.assertEqual(scope_in_workbook(), "to_be_decided")  # not applied before review
        self.brain.review("req-languages", "reject", "keep it open", "tester")
        self.assertEqual(scope_in_workbook(), "to_be_decided")  # row kept, old value restored
        self.assertEqual(self.brain.get("req-languages")["status"], "draft")
        p2 = self.write_edited(lambda m: m["Requirements"]["req-languages"].__setitem__("Scope status", "out_of_scope"))
        artefacts.reconcile(self.brain, synthetic.ARTEFACT, p2)
        self.brain.review("req-languages", "accept", "agreed", "tester")
        self.assertEqual(scope_in_workbook(), "out_of_scope")
        self.assertEqual(self.brain.get("req-languages")["status"], "accepted")

    def test_synthetic_records_are_flagged(self):
        from brain.index import Index, context

        res = Index(self.brain).search("single sign-on identity provider", types=["record"])["results"]
        sso = next(r for r in res if r["id"] == "req-sso")
        self.assertEqual(sso["origin"], "synthetic_fixture")
        self.assertIn("synthetic", sso["warning"])
        ctx = context(self.brain, "est-sso-build")
        self.assertTrue(any("synthetic test material" in g for g in ctx["gaps"]))

    def test_edit_on_stale_workbook_is_not_applied(self):
        p = self.write_edited(lambda m: m["Requirements"]["req-languages"].__setitem__("Scope status", "in_scope"))
        self.change("req-languages", scope_status="out_of_scope")
        res = artefacts.reconcile(self.brain, synthetic.ARTEFACT, p, dry_run=True)
        self.assertEqual(res["proposed"], [])
        self.assertIn("changed after this workbook", res["not_reconciled"][0]["reason"])

    def test_foreign_workbook_rejected(self):
        p = Path(self.tmp.name) / "foreign.xlsx"
        from brain import xlsx_write

        p.write_bytes(xlsx_write.build([("About", [["Field", "Value"], ["Canonical revision", "nope"]], None)], "x", "2026-01-01T00:00:00Z"))
        with self.assertRaises(ValidationFailed):
            artefacts.reconcile(self.brain, synthetic.ARTEFACT, p)


class RuleTests(ArtefactBase):
    def test_agreed_rule_cites_agreement_and_candidate_stays_candidate(self):
        agreed = self.brain.get("rul-sso-testing-minimum")
        self.assertEqual(agreed["agreement"]["status"], "agreed")
        self.assertEqual(len(agreed["agreement"]["evidence"]), 4)
        cand = self.brain.get("rul-integration-buffer")
        self.assertEqual(cand["agreement"]["status"], "candidate")

    def test_agreed_rule_without_authority_or_evidence_is_rejected(self):
        r = {k: v for k, v in self.brain.get("rul-integration-buffer").items() if k not in ("type", "approval_check", "revision", "updated", "last_op", "created")}
        r["agreement"] = {"status": "agreed", "participants": ["Chloe"]}
        with self.assertRaises(ValidationFailed) as cm:
            self.brain.submit_change({"op_id": "promote-bad", "base_revision": self.brain.store.head(), "summary": "p", "operations": [{"op": "put_record", "record": r}]}, {"kind": "agent", "name": "t"})
        self.assertTrue(any("agreed rule needs" in e for e in cm.exception.errors))

    def test_agreement_evidence_quotes_are_checked(self):
        r = {k: v for k, v in self.brain.get("rul-sso-testing-minimum").items() if k not in ("type", "approval_check", "revision", "updated", "last_op", "created")}
        r["agreement"] = {**r["agreement"], "evidence": [{"passage": r["agreement"]["evidence"][0]["passage"], "quote": "we never test"}]}
        with self.assertRaises(ValidationFailed):
            self.brain.submit_change({"op_id": "bad-quote", "base_revision": self.brain.store.head(), "summary": "p", "operations": [{"op": "put_record", "record": r}]}, {"kind": "agent", "name": "t"})


if __name__ == "__main__":
    unittest.main()


DOCX = Path(__file__).resolve().parent.parent / "docs/sources/Alan_Watts_Brain_Research.docx"


@unittest.skipUnless(DOCX.exists(), "needs the private sample document docs/sources/Alan_Watts_Brain_Research.docx")
class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.brain = Brain(t / "store", t / "cache")
        self.brain.init()
        self.sid = self.brain.add_source(path=str(DOCX), actor={"kind": "agent", "name": "t"})["source_id"]

    def tearDown(self):
        self.tmp.cleanup()

    @unittest.skipUnless(HAS_LO, "LibreOffice not installed")
    def test_docx_preview_is_labelled_and_traceable(self):
        from brain import preview, site as site_mod

        m = preview.ensure(self.brain, self.sid)
        self.assertEqual(m["state"], "ok", m)
        pdf = preview.previews_dir(self.brain) / self.sid / "preview.pdf"
        self.assertTrue(pdf.read_bytes().startswith(b"%PDF"))
        self.assertEqual(m["source_sha256"], "806efd445f91f72b9f049a35a592427b544372100bcd97d9001d038b8d570d49")
        self.assertEqual(m["output_sha256"], office.sha256(pdf))
        self.assertIn("Not the original", m["label"])
        self.assertEqual(preview.ensure(self.brain, self.sid)["created"], m["created"])  # reused, not regenerated
        out = Path(self.tmp.name) / "site"
        res = site_mod.build(self.brain, out)
        self.assertEqual(res["link_problems"], [])
        page = (out / "sources" / f"{self.sid}.html").read_text()
        self.assertIn("Not the original", page)
        self.assertIn("Download the original", page)

    def test_missing_converter_is_reported_honestly(self):
        from unittest import mock

        from brain import preview, site as site_mod

        with mock.patch("brain.office.version", return_value=None):
            m = preview.ensure(self.brain, self.sid)
            self.assertEqual(m["state"], "unavailable")
            out = Path(self.tmp.name) / "site"
            site_mod.build(self.brain, out)
        self.assertIn("Preview unavailable", (out / "sources" / f"{self.sid}.html").read_text())
