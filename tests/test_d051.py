"""D-051: signed approvals for a team."""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_m1a import AGENT, Base  # noqa: E402

from brain import signing  # noqa: E402
from brain.service import ValidationFailed, payload_hash  # noqa: E402
from brain.store import now_iso  # noqa: E402


class SignedApprovalTests(Base):
    def setUp(self):
        super().setUp()
        self.keys = {}
        for who in ("ann", "bob", "bot"):
            k = Path(self.tmp.name) / f"{who}_key"
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(k)], check=True)
            self.keys[who] = k

    def member(self, who, kind="human", roles=("owner",)):
        return {"id": f"mbr-{who}", "name": who, "kind": kind, "roles": list(roles),
                "keys": [{"pubkey": signing.public_key(self.keys[who]), "added": "2026-01-01T00:00:00Z", "revoked": None}]}

    def sign(self, who, record, status, content_hash, nonce=None):
        st = signing.statement(record, status, content_hash, f"mbr-{who}", now_iso(), nonce=nonce)
        return {"statement": st, "signature": signing.sign(self.keys[who], signing.canonical(st))}

    def put_members(self, doc, who):
        return self.brain.put_members(doc, self.sign(who, signing.MEMBERS, "change", payload_hash(doc)))

    def bootstrap(self):
        doc = {"members": [self.member("ann"), self.member("bob", roles=["approver"]), self.member("bot", "agent", ["contributor"])],
               "policy": {"default_min_approvals": 1, "spaces": {}}}
        self.put_members(doc, "ann")
        return doc

    def draft(self, rid="clm-signed-thing"):
        self.submit([{"op": "put_record", "record": self.claim(rid)}], f"put-{rid}", AGENT)
        return rid

    def claim(self, rid):
        return {"id": rid, "kind": "claim", "statement": "Signed approvals work.", "scope": "unspecified", "status": "draft",
                "attribution": "inferred", "rationale": {"status": "missing"}, "evidence": []}

    def accept(self, rid, who, nonce=None):
        t = self.brain.review_target(rid)
        return self.brain.review(rid, "accept", "", "ignored", self.sign(who, rid, "accepted", t["content_hash"], nonce))

    def test_unsigned_reviews_work_until_members_exist(self):
        rid = self.draft()
        self.brain.review(rid, "accept", "", "tester")
        self.assertFalse(self.brain.get(rid)["reviews"][-1]["signed"])

    def test_signed_accept_and_what_is_refused(self):
        self.bootstrap()
        rid = self.draft()
        with self.assertRaises(ValidationFailed):
            self.brain.review(rid, "accept", "", "tester")  # unsigned
        with self.assertRaises(ValidationFailed) as cm:
            self.accept(rid, "bot")  # agent identity
        self.assertIn("agents can propose but never approve", " ".join(cm.exception.errors))
        t = self.brain.review_target(rid)
        forged = self.sign("bob", rid, "accepted", t["content_hash"])
        forged["statement"]["member"] = "mbr-ann"  # claim to be someone else
        with self.assertRaises(ValidationFailed):
            self.brain.review(rid, "accept", "", "x", forged)
        stale = self.sign("ann", rid, "accepted", "0" * 64)
        with self.assertRaises(ValidationFailed):
            self.brain.review(rid, "accept", "", "x", stale)
        self.accept(rid, "ann", nonce="n1")
        rec = self.brain.get(rid)
        self.assertEqual(rec["status"], "accepted")
        self.assertEqual(rec["reviews"][-1]["signed_by"], ["mbr-ann"])
        self.brain.review(rid, "reject", "", "x", self.sign("bob", rid, "rejected", self.brain.review_target(rid)["content_hash"]))
        with self.assertRaises(ValidationFailed) as cm:
            self.accept(rid, "ann", nonce="n1")  # replay
        self.assertIn("already used", " ".join(cm.exception.errors))

    def test_quorum_and_membership_changes_need_an_owner(self):
        doc = self.bootstrap()
        doc["policy"]["default_min_approvals"] = 2
        with self.assertRaises(ValidationFailed):
            self.put_members(doc, "bob")  # not an owner
        self.put_members(doc, "ann")
        rid = self.draft()
        self.accept(rid, "ann")
        self.assertEqual(self.brain.get(rid)["status"], "draft")
        self.assertEqual(len(self.brain.get(rid)["signatures_pending"]), 1)
        with self.assertRaises(ValidationFailed):
            self.accept(rid, "ann")  # same person twice
        self.accept(rid, "bob")
        rec = self.brain.get(rid)
        self.assertEqual(rec["status"], "accepted")
        self.assertEqual(sorted(rec["reviews"][-1]["signed_by"]), ["mbr-ann", "mbr-bob"])
        self.assertNotIn("signatures_pending", rec)

    def test_revoked_key_cannot_sign_new_approvals(self):
        doc = self.bootstrap()
        doc["members"][1]["keys"][0]["revoked"] = "2026-06-01T00:00:00Z"
        self.put_members(doc, "ann")
        rid = self.draft()
        with self.assertRaises(ValidationFailed):
            self.accept(rid, "bob")

    def test_agent_cannot_hold_approver_role(self):
        doc = {"members": [self.member("ann"), self.member("bot", "agent", ["approver"])], "policy": {}}
        with self.assertRaises(ValidationFailed):
            self.put_members(doc, "ann")
