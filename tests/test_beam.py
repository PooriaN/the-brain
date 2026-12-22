"""BEAM loader and scorer with fake backends. Standard library only; no downloads, no model calls.

The fixtures below are invented miniature conversations, not BEAM data.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from brain.bench import beam, beam_prompts, crypto


class Ask:
    """A fake judge: returns canned replies in order and records prompts."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []

    def __call__(self, prompt, system=None):
        self.prompts.append((system, prompt))
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]


class FakeText:
    def __init__(self, reply, error=None, commands=0):
        self.reply, self.error, self.commands = reply, error, commands
        self.prompts = []

    def complete(self, prompt):
        self.prompts.append(prompt)
        return {"text": self.reply, "error": self.error, "cost_usd": 0.001, "seconds": 0.1, "input_tokens": 3,
                "output_tokens": 1, "commands": self.commands}


class TestPrompts(unittest.TestCase):
    def test_vendored_prompts_match_their_pins(self):
        for name, digest in beam_prompts.SHA256.items():
            self.assertEqual(hashlib.sha256(getattr(beam_prompts, name).encode()).hexdigest(), digest, name)

    def test_judge_prompt_substitution(self):
        p = beam.judge_prompt("nugget text", "response text")
        self.assertIn("nugget text", p)
        self.assertIn("response text", p)
        self.assertNotIn("<rubric_item>", p)
        self.assertTrue(beam.judge_prompt("n", "r", question="the q").startswith("Question: the q"))


class TestScoring(unittest.TestCase):
    def test_parse_verdict(self):
        self.assertEqual(beam.parse_verdict('{"score": 0.5, "reason": "x"}'), (0.5, "x"))
        self.assertEqual(beam.parse_verdict('```json\n{"score": 1}\n```')[0], 1.0)
        self.assertEqual(beam.parse_verdict('blah "score": 0 blah')[0], 0.0)
        for bad in ("nothing", '{"score": 2}'):
            with self.assertRaises(beam.JudgeError):
                beam.parse_verdict(bad)

    def test_kendall_tau_and_ordering(self):
        self.assertAlmostEqual(beam.kendall_tau_b([1, 2, 3], [1, 2, 3]), 1.0)
        self.assertAlmostEqual(beam.kendall_tau_b([1, 2, 3], [3, 2, 1]), -1.0)
        self.assertEqual(beam.kendall_tau_b([1, 1], [1, 2]), 0.0)
        perfect = beam.ordering_scores(["a", "b", "c"], ["a", "b", "c"])
        self.assertEqual((perfect["tau_norm"], perfect["f1"]), (1.0, 1.0))
        partial = beam.ordering_scores(["a", "b", "c"], ["a", "x"])
        self.assertLess(partial["tau_norm"], 1.0)
        self.assertAlmostEqual(partial["precision"], 0.5)

    def test_judge_nugget_raises_instead_of_scoring_zero(self):
        self.assertEqual(beam.judge_nugget("n", "r", Ask(["junk", '{"score": 1}'])), 1.0)
        with self.assertRaises(beam.JudgeError):
            beam.judge_nugget("n", "r", Ask(["junk"]))
        asker = beam.Asker(FakeText("", error="usage_limit"))
        with self.assertRaises(beam.JudgeError):
            beam.judge_nugget("n", "r", asker)
        self.assertEqual(asker.calls, 1, "a failed call is not retried as if it were a parse error")
        with self.assertRaises(beam.JudgeError):
            beam.Asker(FakeText('{"score": 1}', commands=2))("p")

    def test_score_question_two_passes_and_event_ordering(self):
        q = {"question": "In what order?", "ability": "event_ordering", "rubric": ["first", "second"]}
        ask = Ask(['{"score": 1}', '{"score": 0}', '{"score": 1}', '{"score": 1}', "Yes", "Yes"])
        out = beam.score_question(q, "first\nsecond", ask)
        self.assertEqual(out["score"], 0.5)
        self.assertEqual(out["score_with_question"], 1.0)
        self.assertEqual(out["ordering"]["tau_norm"], 1.0)
        self.assertEqual(ask.prompts[4][0], beam_prompts.EQUIVALENCE_SYSTEM)
        with self.assertRaises(ValueError):
            beam.score_question({**q, "rubric": []}, "x", ask)

    def test_two_level_means_and_paper_metric(self):
        rows = [("1", "knowledge_update", 1.0), ("1", "knowledge_update", 0.0), ("2", "knowledge_update", 1.0),
                ("1", "abstention", 1.0)]
        self.assertEqual(beam.ability_means(rows), {"knowledge_update": 0.75, "abstention": 1.0})
        self.assertEqual(beam.overall(rows), 0.875)
        scored = [{"arm": "A", "judge": "claude", "conversation_id": "1", "ability": "event_ordering", "score": 1.0,
                   "ordering": {"tau_norm": 0.2}, "score_with_question": 1.0},
                  {"arm": "A", "judge": "claude", "conversation_id": "1", "ability": "abstention", "score": 0.0}]
        s = beam.summarise(scored, "A", "claude")
        self.assertEqual(s["overall"], 0.5)
        self.assertEqual(s["overall_paper_metric"], 0.1)

    def test_agreement(self):
        base = {"arm": "A", "conversation_id": "1", "ability": "abstention", "question_index": 0}
        rows = [{**base, "judge": "claude", "verdicts": [1.0, 0.5], "score": 0.75},
                {**base, "judge": "codex", "verdicts": [1.0, 1.0], "score": 1.0}]
        ag = beam.agreement(rows)
        self.assertEqual((ag["questions_judged_by_both"], ag["nuggets"], ag["nugget_verdict_agreement"]), (1, 2, 0.5))
        self.assertEqual(ag["mean_abs_question_score_diff"], 0.25)


def tiny_beam(root: Path) -> beam.BeamPaths:
    paths = beam.BeamPaths(root)
    paths.conversations.mkdir(parents=True)
    chat = [[{"role": "user", "content": "I moved to Ghent.", "time_anchor": "March-01-2024"},
             {"role": "assistant", "content": "Noted."}],
            [{"role": "user", "content": "Actually I live in Leuven now.", "time_anchor": "May-02-2024"},
             {"role": "assistant", "content": "Updated."}]]
    (paths.conversations / "7.json").write_text(json.dumps({"conversation_id": "7", "chat": chat}))
    qs = [{"conversation_id": "7", "ability": "knowledge_update", "question_index": 0, "question": "SECRETQ where do I live",
           "ideal_response": "", "difficulty": "easy", "rubric": ["Leuven"]},
          {"conversation_id": "7", "ability": "abstention", "question_index": 0, "question": "SECRETQ my pet",
           "ideal_response": "unknown", "difficulty": "easy", "rubric": ["says unknown"]}]
    paths.questions.write_text(json.dumps(qs))
    return paths


class FakeCLI:
    def __init__(self, tools=("mcp__brainbench__brain_search",)):
        self.calls = []
        self.tools = list(tools)

    def run(self, prompt, cwd, model, tools, allowed, mcp_config, budget, disallowed=None):
        self.calls.append((cwd.name, allowed, disallowed, mcp_config))
        return {"text": "You live in Leuven.", "error": None, "cost_usd": 0.02, "seconds": 1.0, "turns": 3,
                "tools": self.tools, "mcp_servers": ["brainbench"], "mcp_status": {"brainbench": "connected"}}


class TestLoaderAndRun(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.paths = tiny_beam(self.tmp)

    def test_status_counts_only(self):
        st = beam.status(self.paths)
        self.assertEqual((st["conversations"], st["questions"], st["nuggets"]), (1, 2, 2))
        self.assertNotIn("SECRETQ", json.dumps(st))

    def test_session_markdown_keeps_roles_and_dates(self):
        conv = json.loads((self.paths.conversations / "7.json").read_text())
        sessions = beam.sessions_of(conv)
        md, date = beam.session_markdown("7", 1, sessions[1])
        self.assertEqual(date, "May-02-2024")
        self.assertIn("**User:** Actually I live in Leuven now.", md)
        self.assertIn("SYNTHETIC BENCHMARK DATA", md)

    def test_brain_store_one_source_per_session(self):
        info = beam.build_brain_store(self.paths, "7")
        self.assertEqual(info["sessions"], 2)
        self.assertTrue(beam.build_brain_store(self.paths, "7")["reused"])
        cfg = beam.brain_mcp_config(self.paths, "7")["mcpServers"]["brainbench"]["env"]
        self.assertEqual(cfg["BRAIN_WRITER_ID"], "benchmark-readonly")
        self.assertIn(str(self.paths.stores), cfg["BRAIN_STORE"])

    def test_run_with_fakes_keeps_questions_out_of_results(self):
        fake = FakeCLI()
        judges = {"claude": FakeText('{"score": 1, "reason": "ok"}'), "codex": FakeText('{"score": 0.5}')}

        def fake_c(paths, qs, cids, model, run_dir, build):
            return {"7": {"graph": {"ok": True}}}, {beam.key_of(q): {"text": "Leuven", "error": None} for q in qs}, {"cost_usd": 0.3}

        ks = crypto.MemoryKeyStore()
        with mock.patch.object(beam, "build_brain_store", return_value={"sessions": 2}):
            res = beam.run(self.paths, ks, backend=fake, judge_backends=judges, arm_c_answer=fake_c)
        self.assertEqual(res["summary"]["A"]["claude"]["overall"], 1.0)
        self.assertEqual(res["summary"]["C"]["codex"]["overall"], 0.5)
        self.assertEqual(res["judge_agreement"]["A"]["nugget_verdict_agreement"], 0.0)
        self.assertFalse(res["comparable_with_published"])
        self.assertEqual(len(fake.calls), 2)
        self.assertIn("mcp__brainbench__brain_submit_change", fake.calls[0][2])
        saved = (self.paths.results / f"{res['stamp']}.json").read_text()
        self.assertNotIn("SECRETQ", saved)
        details = crypto.unseal((self.paths.runs / res["stamp"] / "details.enc").read_bytes(), ks.get())
        self.assertIn(b"Leuven", details)
        self.assertEqual(len(judges["claude"].prompts), 2 * 2 * 2)  # 2 arms x 2 questions x (with and without question)

    def test_arm_a_guard_aborts_on_wrong_tools(self):
        fake = FakeCLI(tools=("mcp__brainbench__brain_search", "Bash"))
        with mock.patch.object(beam, "build_brain_store", return_value={"sessions": 2}), self.assertRaises(SystemExit):
            beam.run(self.paths, crypto.MemoryKeyStore(), arms=("A",), backend=fake, judge_backends={})

    def test_dry_run(self):
        plan = beam.run(self.paths, crypto.MemoryKeyStore(), dry_run=True)
        self.assertEqual((plan["questions"], plan["nuggets"]), (2, 2))

    def test_select_orders_and_limits(self):
        qs = beam.load_questions(self.paths)
        self.assertEqual([q["ability"] for q in beam.select(qs, None, None, None)], ["abstention", "knowledge_update"])
        self.assertEqual(len(beam.select(qs, ["7"], ["abstention"], None)), 1)
        self.assertEqual(beam.select(qs, ["99"], None, None), [])


if __name__ == "__main__":
    unittest.main()
