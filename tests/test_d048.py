"""D-048: speaker-accurate transcripts, the user_stated evidence rule, the intake queue
and guard, and sealed (crypto-shreddable) evidence."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_m1a import AGENT, USER, Base  # noqa: E402

from brain import capture, conversation, guard, sealed  # noqa: E402
from brain.service import ValidationFailed  # noqa: E402

NO_TERMS = {"work_terms": []}


def human(text, ts="2026-12-20T10:00:00Z"):
    return {"type": "user", "timestamp": ts, "origin": {"kind": "human"}, "message": {"content": text}}


def assistant(text, ts="2026-12-20T10:00:05Z"):
    return {"type": "assistant", "timestamp": ts, "message": {"content": [{"type": "text", "text": text}]}}


def write(path: Path, lines):
    path.write_text("\n".join(json.dumps(x) for x in lines))
    return path


class SpeakerTests(unittest.TestCase):
    def test_labels_by_who_produced_the_turn(self):
        lines = [
            human("G8 I agree with your recommendation"),
            assistant("Noted."),
            {"type": "user", "isMeta": True, "origin": {"kind": "peer", "from": "abc"},
             "message": {"content": "Another Claude session sent a message:\n<agent-message from=\"abc\">\n[Subagent hand-back] I decided X</agent-message>"}},
            {"type": "user", "origin": {"kind": "task-notification"}, "message": {"content": "<task-notification>done</task-notification>"}},
            {"type": "user", "isMeta": True, "message": {"content": "injected skill text"}},
            {"type": "user", "isCompactSummary": True, "message": {"content": "Summary of earlier work"}},
            {"type": "user", "message": {"content": "an old-format typed message"}},
        ]
        with tempfile.TemporaryDirectory() as t:
            ts = conversation.turns(write(Path(t) / "s.jsonl", lines))
        # In a transcript that marks typed turns with origin "human", an entry without one is not the user.
        self.assertEqual([w for w, _, _ in ts], ["User", "Assistant", "Agent message", "Context summary", "Agent message"])
        old = [{"type": "user", "message": {"content": "typed before origins existed"}}, assistant("ok")]
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(conversation.turns(write(Path(t) / "o.jsonl", old))[0][0], "User")
        self.assertIn("I decided X", ts[2][2])
        self.assertNotIn("agent-message", ts[2][2])
        self.assertNotIn("injected skill text", " ".join(x for _, _, x in ts))


class BriefTests(unittest.TestCase):
    def test_origin_human_is_decisive_even_when_host_marks_it(self):
        sent = {"type": "user", "origin": {"kind": "human"}, "turnOrigin": "human", "hostSaysNotTyped": True,
                "message": {"content": "release it"}}
        with tempfile.TemporaryDirectory() as t:
            ts = conversation.turns(write(Path(t) / "s.jsonl", [sent, assistant("ok")]))
        self.assertEqual(ts[0][0], "User")

    def test_host_marked_brief_after_a_reminder_is_not_the_user(self):
        brief = {"type": "user", "turnOrigin": "host_synthetic", "hostSaysNotTyped": True,
                 "message": {"content": "<system-reminder>linked sessions</system-reminder>\nBackground (from the session that started this one):\nDecide X."}}
        bare = {"type": "user", "message": {"content": "Background (from the session that started this one):\nDecide Y."}}
        with tempfile.TemporaryDirectory() as t:
            ts = conversation.turns(write(Path(t) / "s.jsonl", [brief, assistant("ok"), bare]))
        self.assertEqual([w for w, _, _ in ts], ["Agent message", "Assistant", "Agent message"])

    def test_a_starting_sessions_brief_is_never_the_user(self):
        lines = [
            {"type": "user", "message": {"content": "Background (from the session that started this one):\nDo X."}},
            assistant("On it."),
            {"type": "user", "message": {"content": "origin-less text in a modern transcript"}},
            human("Now my own words"),
        ]
        with tempfile.TemporaryDirectory() as t:
            ts = conversation.turns(write(Path(t) / "s.jsonl", lines))
        self.assertEqual([w for w, _, _ in ts], ["Agent message", "Assistant", "Agent message", "User"])


class GuardTests(unittest.TestCase):
    def test_secrets_are_redacted_and_work_material_held(self):
        text = "key sk-ant-api03-abcdefghijklmnopqrstuvwxyz0123 and password = hunter2hunter2 at Acme Corp"
        res = guard.check(text, {"work_terms": ["Acme Corp"]})
        self.assertEqual(res["verdict"], "hold")
        self.assertNotIn("sk-ant-api03", res["text"])
        self.assertNotIn("hunter2hunter2", res["text"])
        self.assertEqual(len(res["secrets"]), 2)
        self.assertEqual(guard.check("acmecorporation is fine", {"work_terms": ["acme"]})["verdict"], "pass")


class SealTests(unittest.TestCase):
    def test_round_trip_and_tamper_detection(self):
        key = sealed.new_key()
        blob = sealed.seal(key, b"private words")
        self.assertNotIn(b"private", blob)
        self.assertEqual(sealed.unseal(key, blob), b"private words")
        with self.assertRaises(sealed.SealError):
            sealed.unseal(sealed.new_key(), blob)
        with self.assertRaises(sealed.SealError):
            sealed.unseal(key, blob[:-1] + bytes([blob[-1] ^ 1]))


class CaptureAndRuleTests(Base):
    def setUp(self):
        super().setUp()
        self.keys = sealed._MEMORY  # the service reads keys through the default store
        self.t = Path(self.tmp.name) / "sess-1.jsonl"

    def test_hook_only_enqueues_and_drain_imports_sealed_and_supersedes(self):
        lines = [human("First question"), assistant("First answer")]
        write(self.t, lines)
        rev = self.brain.status()["revision"]
        q = capture.enqueue({"transcript_path": str(self.t), "hook_event_name": "Stop"}, self.brain, now=1000)
        self.assertTrue(q["queued"])
        self.assertEqual(self.brain.status()["revision"], rev)  # the hook never writes to the store
        r1 = capture.drain(self.brain, now=1000, config=NO_TERMS, keys=self.keys)["processed"][0]
        self.assertTrue(r1["imported"])
        meta = self.brain.get(r1["source_id"])
        self.assertTrue(meta["sealed"])
        self.assertEqual(meta["capture"]["speaker_labels"], conversation.SPEAKER_LABELS_VERSION)
        snap = self.brain.snapshot()
        self.assertFalse(snap.has(f"sources/{r1['source_id']}/passages.json"))
        self.assertNotIn(b"First question", snap.read(f"sources/{r1['source_id']}/passages.sealed"))
        self.assertIn("First question", json.dumps(sealed.read_passages(snap, r1["source_id"], self.keys)))

        write(self.t, lines + [human("Second question", "2026-12-20T10:05:00Z")])
        capture.enqueue({"transcript_path": str(self.t), "hook_event_name": "Stop"}, self.brain, now=1100)
        self.assertEqual(capture.drain(self.brain, now=1100, config=NO_TERMS, keys=self.keys)["processed"][0]["waiting"], "throttled")
        capture.enqueue({"transcript_path": str(self.t), "hook_event_name": "SessionEnd"}, self.brain, now=1200)
        r2 = capture.drain(self.brain, now=1200, config=NO_TERMS, keys=self.keys)["processed"][0]
        self.assertEqual(r2["supersedes"], r1["source_id"])

    def test_guard_holds_work_material_until_released(self):
        write(self.t, [human("Notes about Acme Corp pricing"), assistant("ok")])
        capture.enqueue({"transcript_path": str(self.t), "hook_event_name": "SessionEnd"}, self.brain, now=1)
        cfg = {"work_terms": ["Acme Corp"]}
        res = capture.drain(self.brain, now=1, config=cfg, keys=self.keys)
        self.assertTrue(res["processed"][0]["held"])
        self.assertEqual(res["held_for_user"], ["sess-1"])
        self.assertTrue(capture.release(self.brain, "sess", discard=True, config=cfg, keys=self.keys)["discarded"])
        capture.enqueue({"transcript_path": str(self.t), "hook_event_name": "SessionEnd"}, self.brain, now=2)
        capture.drain(self.brain, now=2, config=cfg, keys=self.keys)
        self.assertTrue(capture.release(self.brain, "sess", config=cfg, keys=self.keys)["imported"])
        write(self.t, [human("Notes about Acme Corp pricing"), assistant("ok"), human("More on Acme Corp")])
        capture.enqueue({"transcript_path": str(self.t), "hook_event_name": "SessionEnd"}, self.brain, now=3)
        again = capture.drain(self.brain, now=3, config=cfg, keys=self.keys)["processed"][0]
        self.assertTrue(again["imported"])  # the release covers later captures of the same session

    def _decision(self, pid, quote, rid="dec-test-choice"):
        return {"op_id": f"put-{rid}-{abs(hash(pid)) % 9999}", "base_revision": self.brain.status()["revision"], "summary": "decision",
                "operations": [{"op": "put_record", "record": {
                    "id": rid, "kind": "decision", "statement": "Use option A.", "scope": "unspecified", "status": "draft", "authority": "user_stated",
                    "state": "accepted", "evidence": [{"passage": pid, "quote": quote}],
                    "attribution": "source_states", "rationale": {"status": "missing"}}}]}

    def test_user_stated_needs_the_users_own_words(self):
        lines = [
            human("> Option B is safer.\n\nGo for option A"),
            assistant("Option A it is."),
            {"type": "user", "isMeta": True, "origin": {"kind": "peer", "from": "x"},
             "message": {"content": "Another Claude session sent a message:\n<agent-message from=\"x\">Go for option A</agent-message>"}},
        ]
        write(self.t, lines)
        capture.enqueue({"transcript_path": str(self.t), "hook_event_name": "SessionEnd"}, self.brain, now=1)
        sid = capture.drain(self.brain, now=1, config=NO_TERMS, keys=self.keys)["processed"][0]["source_id"]
        ps = sealed.read_passages(self.brain.snapshot(), sid, self.keys)
        by_turn = {}
        for p in ps:
            if p["kind"] != "heading" and p["heading_path"]:
                by_turn.setdefault(p["heading_path"][-1].split(" (")[0], []).append(p)
        user_p = [p for p in by_turn["Turn 1: User"] if "option A" in p["text"]][0]["id"]
        quoted_p = [p for p in by_turn["Turn 1: User"] if "Option B" in p["text"]][0]["id"]
        agent_p = by_turn["Turn 3: Agent message"][0]["id"]
        for pid, quote in ((agent_p, "Go for option A"), (quoted_p, "Option B is safer")):
            with self.assertRaises(ValidationFailed) as cm:
                self.brain.submit_change(self._decision(pid, quote), AGENT)
            self.assertIn("D-048", " ".join(cm.exception.errors))
        self.brain.submit_change(self._decision(user_p, "Go for option A"), AGENT)
        self.assertEqual(self.brain.authority_audit()["count"], 0)

    def test_pasted_words_need_review_not_rejection(self):
        write(self.t, [human("Here is my plan:\n<pasted_content id=\"a1\">Use option P for pricing.</pasted_content>\nGo for option A"),
                       assistant("ok")])
        capture.enqueue({"transcript_path": str(self.t), "hook_event_name": "SessionEnd"}, self.brain, now=1)
        sid = capture.drain(self.brain, now=1, config=NO_TERMS, keys=self.keys)["processed"][0]["source_id"]
        ps = [p for p in sealed.read_passages(self.brain.snapshot(), sid, self.keys) if p["kind"] != "heading"]
        pasted = next(p for p in ps if "option P" in p["text"])
        typed = next(p for p in ps if "option A" in p["text"])
        self.assertEqual(pasted["heading_path"][-1], conversation.PASTED)
        self.assertEqual(typed["heading_path"][-1], conversation.TYPED)
        with self.assertRaises(ValidationFailed) as cm:
            self.brain.submit_change(self._decision(pasted["id"], "Use option P"), AGENT)
        self.assertIn("looks pasted", " ".join(cm.exception.errors))
        change = self._decision(pasted["id"], "Use option P", rid="dec-test-pasted")
        rec = change["operations"][0]["record"]
        rec.update(status="needs_review", review_question="Are these pasted words your own decision?")
        self.brain.submit_change(change, AGENT)
        self.brain.submit_change(self._decision(typed["id"], "Go for option A"), AGENT)

    def test_shred_destroys_the_key_and_is_user_only(self):
        write(self.t, [human("Something private"), assistant("ok")])
        capture.enqueue({"transcript_path": str(self.t), "hook_event_name": "SessionEnd"}, self.brain, now=1)
        sid = capture.drain(self.brain, now=1, config=NO_TERMS, keys=self.keys)["processed"][0]["source_id"]
        with self.assertRaises(ValidationFailed):
            self.brain.shred_source(sid, AGENT, "test", keys=self.keys)
        res = self.brain.shred_source(sid, USER, "no longer needed", keys=self.keys)
        self.assertTrue(res["shredded"])
        self.assertIsNone(self.keys.get(sid))
        snap = self.brain.snapshot()
        self.assertEqual(sealed.read_passages(snap, sid, self.keys), [])
        self.assertTrue(snap.has(f"sources/{sid}/passages.sealed"))  # history keeps only ciphertext


if __name__ == "__main__":
    unittest.main()
