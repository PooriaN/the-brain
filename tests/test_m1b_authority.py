"""M1b: authority generation, user-only handoff and offline drafts (D-022)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_m1a import AGENT, Base, rec  # noqa: E402

from brain.service import Brain, NotAuthority  # noqa: E402


class AuthorityTests(Base):
    def other(self, writer):
        t = Path(self.tmp.name)
        return Brain(self.brain.store.root, t / "cache", writer_id=writer, drafts_path=t / f"drafts-{writer}")

    def change(self, brain, op_id, rid, statement):
        return {"op_id": op_id, "base_revision": brain.store.head(), "summary": op_id,
                "operations": [{"op": "put_record", "record": rec(rid, statement=statement, evidence=[{"passage": f"{self.sid}:p2"}])}]}

    def test_non_authority_writer_is_refused(self):
        cloud = self.other("cloud")
        with self.assertRaises(NotAuthority):
            cloud.submit_change(self.change(cloud, "op-c1", "clm-c1", "x"), AGENT)

    def test_handoff_bumps_generation_and_moves_authority(self):
        r = self.brain.handoff("cloud", "tester", "laptop going offline")
        self.assertEqual(r["new_authority"]["generation"], 2)
        with self.assertRaises(NotAuthority):
            self.brain.submit_change(self.change(self.brain, "op-l1", "clm-l1", "x"), AGENT)
        cloud = self.other("cloud")
        rc = cloud.submit_change(self.change(cloud, "op-c1", "clm-c1", "x"), AGENT)
        self.assertEqual(rc["authority"], {k: r["new_authority"][k] for k in rc["authority"]})
        self.assertEqual(rc["authority"]["generation"], 2)
        msg = cloud.store.git("log", "-1", "--format=%B").decode()
        self.assertIn("Brain-Authority: cloud/2", msg)

    def test_handoff_requires_current_authority(self):
        cloud = self.other("cloud")
        with self.assertRaises(NotAuthority):
            cloud.handoff("cloud-2", "tester")

    def test_offline_drafts_replay_with_conflict_detection(self):
        self.seed()
        self.brain.handoff("cloud", "tester")
        laptop = self.brain
        # laptop works offline: one draft on a fresh record, one on a record the cloud will also change
        laptop.save_draft(self.change(laptop, "op-new", "clm-offline-idea", "Captured offline."), AGENT)
        laptop.save_draft({"op_id": "op-edit", "base_revision": laptop.store.head(), "summary": "edit",
                           "operations": [{"op": "put_record", "record": rec("clm-portal-six-days", statement="Laptop says nine.", evidence=[{"passage": f"{self.sid}:p2"}])}]}, AGENT)
        cloud = self.other("cloud")
        cloud.submit_change({"op_id": "op-cloud-edit", "base_revision": cloud.store.head(), "summary": "cloud edit",
                             "operations": [{"op": "put_record", "record": rec("clm-portal-six-days", statement="Cloud says eight.", evidence=[{"passage": f"{self.sid}:p2"}])}]}, AGENT)
        # laptop cannot replay while not the authority
        with self.assertRaises(NotAuthority):
            laptop.replay_drafts()
        cloud.handoff("laptop-local", "tester")
        res = {r["draft_id"]: r for r in laptop.replay_drafts()["results"]}
        self.assertEqual(res["draft-op-new"]["state"], "replayed")
        self.assertEqual(res["draft-op-edit"]["state"], "conflict")
        self.assertEqual(res["draft-op-edit"]["records_changed_since_draft"], ["clm-portal-six-days"])
        self.assertEqual(self.brain.get("clm-portal-six-days")["statement"], "Cloud says eight.")
        self.assertEqual(self.brain.get("clm-offline-idea")["statement"], "Captured offline.")
        # replay is idempotent
        self.assertEqual(laptop.replay_drafts()["results"], [])


if __name__ == "__main__":
    unittest.main()
