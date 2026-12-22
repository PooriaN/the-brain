"""M1b: full crash matrix, trusted history, direct-commit detection and quarantine."""

import json
import os
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_m1a import AGENT, ROOT, Base, rec  # noqa: E402

from brain.store import TRUSTED_REF, OutOfBandEdit  # noqa: E402

STAGES = {
    "after_objects": False,
    "before_ref": False,
    "after_marker": False,
    "after_ref": True,
    "after_reset": True,
}


class CrashMatrix(Base):
    """Kill the writer at every publish stage, for each kind of write."""

    def child(self, stage: str, body: str):
        code = textwrap.dedent(
            f"""
            import sys, json; sys.path.insert(0, {str(ROOT)!r})
            from brain.service import Brain
            b = Brain({str(self.brain.store.root)!r}, {str(self.brain.cache_path)!r})
            """
        ) + textwrap.dedent(body) + "\nprint('completed')\n"
        env = {**os.environ, "BRAIN_CRASH_AT": stage}
        return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)

    def run_matrix(self, body: str, published_path: str, prepare=None):
        for stage, expect in STAGES.items():
            with self.subTest(stage=stage):
                self.setUp()
                if prepare:
                    prepare()
                before = self.head()
                proc = self.child(stage, body.replace("SID", self.sid))
                self.assertEqual(proc.returncode, 91, proc.stderr)
                v = self.brain.store.verify()
                self.assertTrue(v["clean"], v)
                self.assertEqual(v["trusted"], v["head"])
                snap = self.brain.snapshot()
                self.assertEqual(snap.rev != before, expect)
                self.assertEqual(snap.has(published_path), expect)
                self.assertEqual((self.brain.store.root / published_path).exists(), expect)
                self.assertEqual(list(self.brain.store.git_dir.glob("brain-index-*")), [])
                # still usable afterwards
                self.brain.add_feedback("post-crash write", [], AGENT)
                self.tearDown()

    def test_submit_change(self):
        body = f"""
        b.submit_change({{"op_id": "op-crash", "base_revision": b.store.head(), "summary": "c",
          "operations": [{{"op": "put_record", "record": {json.dumps(rec("clm-crash", statement="c", evidence=[{"passage": "SID:p2"}]))} }}]}},
          {{"kind": "agent", "name": "crash"}})
        """
        self.run_matrix(body, "records/clm-crash.json")

    def test_add_source(self):
        body = """
        r = b.add_source(data=b"# New\\n\\nFresh text.\\n", filename="new.md", actor={"kind": "agent", "name": "crash"})
        """
        import hashlib

        sid = "src-" + hashlib.sha256(b"# New\n\nFresh text.\n").hexdigest()[:12]
        self.run_matrix(body, f"sources/{sid}/source.json")

    def test_review(self):
        def prepare():
            self.seed()

        body = """
        b.review("clm-portal-six-days", "accept", "ok", "tester")
        """
        # the review changes an existing file, so check its status instead of existence
        for stage, expect in STAGES.items():
            with self.subTest(stage=stage):
                self.setUp()
                prepare()
                proc = self.child(stage, body)
                self.assertEqual(proc.returncode, 91, proc.stderr)
                self.assertTrue(self.brain.store.verify()["clean"])
                status = self.brain.get("clm-portal-six-days")["status"]
                self.assertEqual(status == "accepted", expect)
                self.tearDown()

    # Base.setUp/tearDown are re-run per stage; keep unittest's own pair balanced.
    def setUp(self):
        super().setUp()

    def tearDown(self):
        try:
            super().tearDown()
        except FileNotFoundError:
            pass


class TrustedHistory(Base):
    def test_trusted_ref_moves_with_branch(self):
        self.seed()
        self.assertEqual(self.brain.store.trusted(), self.head())

    def test_ref_transaction_is_all_or_nothing(self):
        """The publish relies on git applying both ref updates or neither."""
        store = self.brain.store
        head = self.head()
        self.seed()
        new = self.head()
        bogus = "0" * 40
        txn = f"start\nupdate {store.branch_ref()} {head} {new}\nupdate {TRUSTED_REF} {head} {bogus}\nprepare\ncommit\n"
        proc = subprocess.run(["git", "-C", str(store.root), "update-ref", "--stdin"], input=txn.encode(), capture_output=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(self.head(), new)
        self.assertEqual(store.trusted(), new)

    def test_direct_git_commit_is_detected_blocked_and_quarantined(self):
        self.seed()
        store = self.brain.store
        trusted = self.head()
        target = store.root / "records" / "clm-portal-six-days.json"
        target.write_text(target.read_text().replace("six", "sixty"))
        subprocess.run(["git", "-C", str(store.root), "commit", "-qam", "manual edit"], check=True,
                       env={**os.environ, "GIT_AUTHOR_NAME": "me", "GIT_AUTHOR_EMAIL": "me@x", "GIT_COMMITTER_NAME": "me", "GIT_COMMITTER_EMAIL": "me@x"})
        v = store.verify()
        self.assertFalse(v["clean"])
        self.assertEqual(len(v["out_of_band_commits"]), 1)
        with self.assertRaises(OutOfBandEdit):
            self.submit([{"op": "put_record", "record": rec("clm-q", statement="q", evidence=[{"passage": f"{self.sid}:p2"}])}], "op-q")
        dest = Path(self.tmp.name) / "quarantine"
        rep = store.quarantine(dest)
        self.assertTrue(rep["quarantined"])
        self.assertEqual(self.head(), trusted)
        self.assertTrue(store.verify()["clean"])
        # nothing destroyed: the foreign commit is kept under a quarantine ref and as a patch
        saved = store.git("show", f"{rep['refs'][0]}:records/clm-portal-six-days.json").decode()
        self.assertIn("sixty", saved)
        self.assertIn("sixty", (Path(rep["saved_to"]) / "commits.patch").read_text())
        # writes work again
        self.submit([{"op": "put_record", "record": rec("clm-q", statement="q", evidence=[{"passage": f"{self.sid}:p2"}])}], "op-q")

    def test_working_tree_edit_quarantined_and_preserved(self):
        self.seed()
        store = self.brain.store
        (store.root / "records" / "clm-portal-six-days.json").write_text("{}")
        (store.root / "records" / "clm-new.json").write_text('{"x": 1}')
        rep = store.quarantine(Path(self.tmp.name) / "q")
        self.assertEqual(sorted(rep["paths"]), ["records/clm-new.json", "records/clm-portal-six-days.json"])
        self.assertTrue(store.verify()["clean"])
        self.assertIn("six person-days", self.brain.get("clm-portal-six-days")["statement"])
        self.assertEqual(store.git("show", f"{rep['refs'][0]}:records/clm-new.json").decode(), '{"x": 1}')
        self.assertFalse((store.root / "records" / "clm-new.json").exists())

    def test_existing_store_without_trusted_ref_is_adopted_only_if_all_service_commits(self):
        self.seed()
        store = self.brain.store
        store.git("update-ref", "-d", TRUSTED_REF)
        self.assertTrue(store.verify()["clean"])  # adopted
        self.assertEqual(store.trusted(), self.head())
        store.git("update-ref", "-d", TRUSTED_REF)
        (store.root / "x.txt").write_text("x")
        subprocess.run(["git", "-C", str(store.root), "add", "x.txt"], check=True)
        subprocess.run(["git", "-C", str(store.root), "commit", "-qm", "manual"], check=True,
                       env={**os.environ, "GIT_AUTHOR_NAME": "me", "GIT_AUTHOR_EMAIL": "me@x", "GIT_COMMITTER_NAME": "me", "GIT_COMMITTER_EMAIL": "me@x"})
        v = store.verify()
        self.assertFalse(v["clean"])
        self.assertIsNone(store.trusted())


if __name__ == "__main__":
    unittest.main()
