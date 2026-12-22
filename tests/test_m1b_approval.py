"""M1b: approval invalidation, central policy and the migration backfill."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_m1a import AGENT, NOTE, USER, Base, rec  # noqa: E402

from brain import site as site_mod  # noqa: E402
from brain.approval import DEFAULT_POLICY  # noqa: E402
from brain.index import context  # noqa: E402
from brain.service import ValidationFailed  # noqa: E402


class ApprovalTests(Base):
    def accept(self, rid="clm-portal-six-days"):
        self.brain.review(rid, "accept", "ok", "tester")

    def test_fresh_approval_is_valid(self):
        self.seed()
        self.accept()
        got = self.brain.get("clm-portal-six-days")
        self.assertEqual(got["approval_check"]["state"], "valid")
        self.assertIn("content_hash", got["approval"])

    def test_agent_resubmitting_same_content_does_not_reopen(self):
        self.seed()
        self.accept()
        same = rec("clm-portal-six-days", statement="Integration took six person-days in phase two.",
                   evidence=[{"passage": f"{self.sid}:p2", "quote": "six person-days"}],
                   relations=[{"type": "assumes", "target": "asm-stable-api"}, {"type": "uses_definition", "target": "def-person-day"}])
        r = self.submit([{"op": "put_record", "record": same}], "op-same")
        self.assertTrue(r.get("no_change"))
        self.assertEqual(self.brain.get("clm-portal-six-days")["status"], "accepted")

    def test_newer_source_version_with_same_text_keeps_approval_valid(self):
        self.seed()
        self.accept()
        self.brain.add_source(data=NOTE + b"\nAn appended paragraph.\n", filename="notes-v2.md", supersedes=self.sid, actor=AGENT)
        chk = self.brain.get("clm-portal-six-days")["approval_check"]
        self.assertEqual(chk["state"], "valid")
        self.assertTrue(any("unchanged" in n for n in chk["notes"]))

    def test_superseding_source_makes_approval_stale(self):
        self.seed()
        self.accept()
        newer = NOTE.replace(b"six person-days", b"seven person-days")
        self.brain.add_source(data=newer, filename="notes-v2.md", supersedes=self.sid, actor=AGENT)
        chk = self.brain.get("clm-portal-six-days")["approval_check"]
        self.assertEqual(chk["state"], "stale")
        self.assertTrue(any("superseded" in r for r in chk["reasons"]))
        self.assertIn("clm-portal-six-days", self.brain.status()["stale_approvals"])
        ctx = context(self.brain, "clm-portal-six-days")
        self.assertTrue(any(w.startswith("APPROVAL STALE: clm-portal-six-days") for w in ctx["warnings"]))

    def test_unknown_supersedes_rejected(self):
        with self.assertRaises(ValidationFailed):
            self.brain.add_source(data=b"x\n", filename="x.txt", supersedes="src-000000000000", actor=AGENT)

    def test_content_tamper_makes_approval_stale(self):
        """Even a change that bypassed review (e.g. a quarantined-then-replayed edit) is caught at read time."""
        self.seed()
        self.accept()
        snap = self.brain.snapshot()
        r = snap.read_json("records/clm-portal-six-days.json")
        r["statement"] = "Integration took sixty person-days."
        import json

        self.brain.store.publish({"records/clm-portal-six-days.json": (json.dumps(r) + "\n").encode()}, "test tamper\n\nBrain-Op: t", self.head())
        chk = self.brain.get("clm-portal-six-days")["approval_check"]
        self.assertEqual(chk["state"], "stale")
        self.assertIn("record content changed since it was reviewed", chk["reasons"])

    def test_policy_change_only_invalidates_when_declared(self):
        self.seed()
        self.accept()
        pol = {k: v for k, v in DEFAULT_POLICY.items() if k not in ("version", "approval_version")}
        with self.assertRaises(ValidationFailed):
            self.submit([{"op": "put_policy", "policy": pol}], "op-pol-agent")
        self.submit([{"op": "put_policy", "policy": pol}], "op-pol-1", actor=USER)
        self.assertEqual(self.brain.get("clm-portal-six-days")["approval_check"]["state"], "valid")
        r = self.submit([{"op": "put_policy", "policy": pol, "invalidate_approvals": True}], "op-pol-2", actor=USER)
        self.assertTrue(any("bumped" in w for w in r["warnings"]))
        chk = self.brain.get("clm-portal-six-days")["approval_check"]
        self.assertEqual(chk["state"], "stale")
        self.accept()
        self.assertEqual(self.brain.get("clm-portal-six-days")["approval_check"]["state"], "valid")
        self.assertEqual(self.brain.status()["policy_version"], 3)

    def test_migration_backfills_from_approval_commit(self):
        self.seed()
        self.accept()
        # simulate a pre-M1b approval: strip the fingerprint
        import json

        snap = self.brain.snapshot()
        r = snap.read_json("records/clm-portal-six-days.json")
        r.pop("approval")
        self.brain.store.publish({"records/clm-portal-six-days.json": (json.dumps(r, indent=2) + "\n").encode()}, "strip\n\nBrain-Op: strip", self.head())
        self.assertEqual(self.brain.get("clm-portal-six-days")["approval_check"]["state"], "stale")
        m = self.brain.migrate()
        self.assertEqual(m["backfilled"], ["clm-portal-six-days"])
        self.assertTrue(m["policy_added"])
        got = self.brain.get("clm-portal-six-days")
        self.assertEqual(got["approval_check"]["state"], "valid")
        self.assertIn("backfilled_from", got["approval"])
        self.assertFalse(self.brain.migrate().get("migrated", True))

    def test_site_shows_stale_approval(self):
        self.seed()
        self.accept()
        self.brain.add_source(data=NOTE.replace(b"six person-days", b"seven person-days"), filename="v2.md", supersedes=self.sid, actor=AGENT)
        out = Path(self.tmp.name) / "site"
        res = site_mod.build(self.brain, out)
        self.assertEqual(res["link_problems"], [])
        page = (out / "records" / "clm-portal-six-days.html").read_text()
        self.assertEqual(page.count("Approval is stale"), 1)
        self.assertIn("Stale approvals (1)", (out / "index.html").read_text())


if __name__ == "__main__":
    unittest.main()
