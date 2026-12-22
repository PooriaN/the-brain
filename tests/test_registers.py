"""Curation registers: kinds, lifecycle states, typed links, dry runs, conversation sources, vault."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_m1a import AGENT, Base  # noqa: E402

from brain import conversation, vault  # noqa: E402
from brain.service import ValidationFailed  # noqa: E402


def reg(rid, kind, **kw):
    base = {"id": rid, "kind": kind, "status": "draft", "attribution": "proposed", "scope": "test project",
            "rationale": {"status": "missing"}, "qualifications": [], "evidence": [], "relations": [], "space": "spc-test"}
    base.update(kw)
    return base


class RegisterTests(Base):
    def setUp(self):
        super().setUp()
        space = reg("spc-test", "space", title="Test", space_type="software_product", state="active")
        space.pop("space")
        self.submit([{"op": "put_record", "record": space}], "space")

    def test_register_kinds_and_typed_links(self):
        ops = [
            reg("req-graph", "requirement", statement="Knowledge is linked as a graph.", scope_status="in_scope", state="accepted"),
            reg("cmp-store", "component", statement="Canonical store", capabilities=["atomic commits"], state="built",
                relations=[{"type": "implements", "target": "req-graph"}]),
            reg("rsk-drift", "risk", statement="Registers go stale.", likelihood="high", impact="medium", state="open",
                relations=[{"type": "threatens", "target": "cmp-store"}]),
            reg("qst-ids", "question", statement="Opaque or readable IDs?", state="open"),
            reg("dec-ids", "decision", statement="Keep readable IDs.", state="accepted", authority="working_default",
                relations=[{"type": "resolves", "target": "qst-ids"}]),
            reg("rmp-export", "roadmap_item", statement="Obsidian export", state="planned", milestone="M2",
                relations=[{"type": "delivers", "target": "req-graph"}, {"type": "mitigates", "target": "rsk-drift"}]),
            reg("cfl-ids", "conflict", statement="Two views on IDs", between=["dec-ids", "qst-ids"], state="open"),
        ]
        for r in ops:
            r.setdefault("space", "spc-test")
        self.submit([{"op": "put_record", "record": r} for r in ops], "regs")
        self.assertEqual(self.brain.get("rsk-drift")["state"], "open")

    def test_register_validation(self):
        bad = [
            reg("rsk-x", "risk", statement="x", state="open"),  # no likelihood or impact
            reg("dec-x", "decision", statement="x", state="accepted"),  # no authority
            reg("qst-x", "question", statement="x", state="pending"),  # bad state
            reg("cfl-x", "conflict", statement="x", between=["qst-x"], state="open"),  # one side only
            reg("les-x", "lesson", statement="x", state="captured", space="nope"),  # bad space
            reg("cmp-x", "component", statement="x", state="built", relations=[{"type": "implements", "target": "req-missing"}]),
        ]
        for r in bad:
            with self.subTest(r["id"]), self.assertRaises(ValidationFailed):
                self.submit([{"op": "put_record", "record": r}], "bad-" + r["id"])

    def test_dry_run_publishes_nothing_and_accepts_assumed_ids(self):
        before = self.head()
        change = {"op_id": "dry-run-test", "base_revision": "stale", "summary": "dry",
                  "operations": [{"op": "put_record", "record": reg("cmp-a", "component", statement="a", state="planned",
                                                                    relations=[{"type": "implements", "target": "req-later"}])}]}
        with self.assertRaises(ValidationFailed):
            self.brain.submit_change(change, AGENT, dry_run=True)
        res = self.brain.submit_change(change, AGENT, dry_run=True, assume_ids={"req-later"})
        self.assertTrue(res["valid"])
        self.assertEqual(self.head(), before)


class ConversationTests(unittest.TestCase):
    def test_transcript_keeps_only_what_was_said(self):
        lines = [
            {"type": "user", "timestamp": "2026-12-19T10:00:00Z", "message": {"content": "Let's register risks <system-reminder>hidden</system-reminder>"}},
            {"type": "assistant", "timestamp": "2026-12-19T10:00:05Z", "message": {"content": [{"type": "thinking", "thinking": "secret"}, {"type": "tool_use", "name": "Bash"}]}},
            {"type": "user", "timestamp": "2026-12-19T10:00:06Z", "message": {"content": [{"type": "tool_result", "content": "tool output"}]}},
            {"type": "assistant", "timestamp": "2026-12-19T10:00:09Z", "message": {"content": [{"type": "text", "text": "## Done\nRegistered."}]}},
            {"type": "user", "isSidechain": True, "message": {"content": "subagent chatter"}},
        ]
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "s.jsonl"
            p.write_text("\n".join(json.dumps(x) for x in lines))
            md, n = conversation.to_markdown(p, "Test")
        self.assertEqual(n, 2)
        self.assertIn("Let's register risks", md)
        for hidden in ("hidden", "secret", "tool output", "subagent chatter", "## Done"):
            self.assertNotIn(hidden, md)
        self.assertIn("## Turn 2: Assistant", md)


class VaultTests(Base):
    def test_vault_has_wikilinks_and_refuses_foreign_folder(self):
        self.seed()
        out = Path(self.tmp.name) / "vault"
        res = vault.export(self.brain, out)
        note = (out / "Claims" / "clm-portal-six-days.md").read_text()
        self.assertIn("[[asm-stable-api]]", note)
        self.assertIn("assumes:", note)
        self.assertIn("Linked from", (out / "Assumptions" / "asm-stable-api.md").read_text())
        self.assertGreater(res["links"], 0)
        vault.export(self.brain, out)  # regenerating its own vault is fine
        foreign = Path(self.tmp.name) / "notes"
        foreign.mkdir()
        with self.assertRaises(ValueError):
            vault.export(self.brain, foreign)


if __name__ == "__main__":
    unittest.main()
