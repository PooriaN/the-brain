"""M1b: Project working sets."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_m1a import USER, Base, rec  # noqa: E402

from brain import project  # noqa: E402
from brain.approval import DEFAULT_POLICY  # noqa: E402


class ProjectTests(Base):
    def make(self, **kw):
        self.seed()
        self.folder = Path(self.tmp.name) / "proj"
        return project.create(self.brain, self.folder, "Portal estimate", "Prepare the portal estimate.", ["clm-portal-six-days", "asm-stable-api"], **kw)

    def test_create_writes_orientation_manifest_and_projections(self):
        st = self.make()
        self.assertTrue(st["fresh"])
        self.assertTrue((self.folder / "BRAIN.md").exists())
        self.assertTrue((self.folder / "knowledge" / "clm-portal-six-days.md").exists())
        self.assertTrue((self.folder / "notes" / "README.md").exists())
        orient = (self.folder / "BRAIN.md").read_text()
        self.assertIn("inherits the central Brain policy version", orient)
        self.assertIn("beyond this working set", orient)
        self.assertFalse((self.folder / "CLAUDE.md").exists())

    def test_source_restricted_project(self):
        self.make(source_restricted=True)
        m = project.load_manifest(self.folder)
        self.assertEqual(m["sources"], [self.sid])
        self.assertIn("SOURCE-RESTRICTED", (self.folder / "BRAIN.md").read_text())

    def test_stale_after_canonical_change_and_policy_change(self):
        self.make()
        r = rec("clm-portal-six-days", statement="Integration took seven person-days in phase two.", evidence=[{"passage": f"{self.sid}:p2"}],
                relations=[{"type": "assumes", "target": "asm-stable-api"}])
        self.submit([{"op": "put_record", "record": r}], "op-edit")
        st = project.status(self.brain, self.folder)
        self.assertFalse(st["fresh"])
        self.assertEqual(st["records_changed_since_pin"], ["clm-portal-six-days"])
        res = project.refresh(self.brain, self.folder)
        self.assertEqual(res["updated"], ["clm-portal-six-days"])
        self.assertIn("seven", (self.folder / "knowledge" / "clm-portal-six-days.md").read_text())
        self.assertTrue(project.status(self.brain, self.folder)["fresh"])
        pol = {k: v for k, v in DEFAULT_POLICY.items() if k not in ("version", "approval_version")}
        self.submit([{"op": "put_policy", "policy": pol}], "op-pol", actor=USER)
        self.assertTrue(project.status(self.brain, self.folder)["policy_changed"])

    def test_local_delete_is_not_global_and_local_edit_is_preserved(self):
        self.make()
        (self.folder / "knowledge" / "asm-stable-api.md").unlink()
        (self.folder / "knowledge" / "clm-portal-six-days.md").write_text("my edit")
        (self.folder / "notes" / "idea.md").write_text("# Idea\n\nAPI stability should be confirmed in the kickoff.\n")
        st = project.status(self.brain, self.folder)
        self.assertEqual(st["projections_deleted_locally"], ["asm-stable-api"])
        self.assertEqual(st["projections_edited_locally"], ["clm-portal-six-days"])
        self.assertIn("asm-stable-api", [r for r in self.brain.records(self.brain.snapshot())])  # still in the Brain
        res = project.refresh(self.brain, self.folder)
        self.assertEqual(res["restored_local_deletions"], ["asm-stable-api"])
        self.assertEqual(len(res["local_edits_preserved_as_notes"]), 1)
        self.assertEqual((self.folder / res["local_edits_preserved_as_notes"][0]).read_text(), "my edit")
        self.assertEqual((self.folder / "notes" / "idea.md").read_text(), "# Idea\n\nAPI stability should be confirmed in the kickoff.\n")

    def test_import_notes_as_sources_idempotently(self):
        self.make()
        (self.folder / "notes" / "idea.md").write_text("# Idea\n\nConfirm API stability at kickoff.\n")
        r1 = project.import_notes(self.brain, self.folder)
        self.assertEqual(len(r1["imported"]), 1)
        sid = r1["imported"][0]["source_id"]
        src = self.brain.get(sid)
        self.assertEqual(src["origin"]["kind"], "user_supplied")
        self.assertIn("notes/", src["origin"]["note"])
        r2 = project.import_notes(self.brain, self.folder)
        self.assertTrue(r2["imported"][0]["duplicate"])


if __name__ == "__main__":
    unittest.main()
