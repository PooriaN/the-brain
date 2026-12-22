"""Arm C (Auto Ontology pipeline as a rival arm) and the CLI shim, with fake backends only.

Standard library only: nothing here imports auto_ontology, calls a model, touches
Postgres or reads ~/.brain-benchmark. Seeds and directories are the tests' own.
"""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from brain.bench import arm_c, clis, crypto, runner, shim

SMALL = {"supersession": 2, "assumption": 2, "conflict": 2, "dependency": 2, "why": 2, "lookup": 2}


class FakeText:
    """A clis-style backend that replays canned replies and records prompts."""

    def __init__(self, replies, commands=0):
        self.replies = list(replies)
        self.prompts = []
        self.commands = commands

    def complete(self, prompt):
        self.prompts.append(prompt)
        text = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        return {"text": text, "error": None, "cost_usd": 0.01, "seconds": 0.1, "input_tokens": 10, "output_tokens": 5,
                "commands": self.commands}


def post(url, body, token):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


TOOLS = [{"type": "function", "function": {"name": "search", "description": "Search the records.",
                                           "parameters": {"type": "object", "properties": {"q": {"type": "string"}}}}},
         {"type": "function", "function": {"name": "submit", "description": "Final answer.",
                                           "parameters": {"type": "object", "properties": {"answer": {"type": "string"}}}}}]


class TestShim(unittest.TestCase):
    def start(self, backend):
        s = shim.Shim(backend, max_inflight=2, embedder=shim.HashedEmbedder())
        s.start()
        self.addCleanup(s.stop)
        return s

    def test_binds_to_loopback_and_requires_the_token(self):
        s = self.start(FakeText(["hi"]))
        self.assertTrue(s.url.startswith("http://127.0.0.1:"))
        with self.assertRaises(urllib.error.HTTPError) as cm:
            post(s.url + "/chat/completions", {"messages": [{"role": "user", "content": "x"}]}, "wrong")
        self.assertEqual(cm.exception.code, 401)
        cm.exception.close()

    def test_tool_call_round_trip(self):
        be = FakeText(['{"tool_calls": [{"name": "search", "arguments": {"q": "budget"}}]}', '{"content": "It is 55."}'])
        s = self.start(be)
        r = post(s.url + "/chat/completions", {"model": "openai/cli", "messages": [{"role": "user", "content": "Q?"}],
                                               "tools": TOOLS}, s.token)
        ch = r["choices"][0]
        self.assertEqual(ch["finish_reason"], "tool_calls")
        call = ch["message"]["tool_calls"][0]
        self.assertEqual(call["function"]["name"], "search")
        self.assertEqual(json.loads(call["function"]["arguments"]), {"q": "budget"})
        history = [{"role": "user", "content": "Q?"}, ch["message"],
                   {"role": "tool", "tool_call_id": call["id"], "content": "budget is 55"}]
        r2 = post(s.url + "/chat/completions", {"messages": history, "tools": TOOLS}, s.token)
        self.assertEqual(r2["choices"][0]["message"]["content"], "It is 55.")
        self.assertIn("budget is 55", be.prompts[-1])
        self.assertIn("called tool search", be.prompts[-1])

    def test_single_tool_without_choice_is_forced(self):
        be = FakeText(['{"content": "prose"}', '{"tool_calls": [{"name": "submit", "arguments": {"answer": "x"}}]}'])
        s = self.start(be)
        r = post(s.url + "/chat/completions", {"messages": [{"role": "user", "content": "Q"}], "tools": TOOLS[1:]}, s.token)
        self.assertEqual(r["choices"][0]["message"]["tool_calls"][0]["function"]["name"], "submit")
        self.assertEqual(len(be.prompts), 2, "an unparseable reply is retried once")
        self.assertEqual(s.ledger.snapshot()["default"]["retries"], 1)

    def test_structured_output_and_failure(self):
        s = self.start(FakeText(['Sure: {"colour": "red", "count": 3}']))
        body = {"messages": [{"role": "user", "content": "x"}],
                "response_format": {"type": "json_schema", "json_schema": {"name": "P", "schema": {"type": "object"}}}}
        r = post(s.url + "/chat/completions", body, s.token)
        self.assertEqual(json.loads(r["choices"][0]["message"]["content"]), {"colour": "red", "count": 3})
        s2 = self.start(FakeText(["no json here"]))
        with self.assertRaises(urllib.error.HTTPError) as cm:
            post(s2.url + "/chat/completions", body, s2.token)
        self.assertEqual(cm.exception.code, 502)
        cm.exception.close()

    def test_embeddings_are_local_deterministic_unit_vectors(self):
        s = self.start(FakeText(["x"]))
        r = post(s.url + "/embeddings", {"model": "m", "input": ["budget revised", "budget revised", ""]}, s.token)
        a, b, c = (d["embedding"] for d in r["data"])
        self.assertEqual(len(a), shim.EMBED_DIMS)
        self.assertEqual(a, b)
        self.assertAlmostEqual(sum(x * x for x in a), 1.0, places=6)
        self.assertAlmostEqual(sum(x * x for x in c), 1.0, places=6)
        near = shim.hashed_embedding("the budget was revised")
        far = shim.hashed_embedding("database vendor choice")
        dot = lambda u, v: sum(x * y for x, y in zip(u, v))  # noqa: E731
        self.assertGreater(dot(a, near), dot(a, far))

    def test_stream_format(self):
        s = self.start(FakeText(["hello"]))
        req = urllib.request.Request(s.url + "/chat/completions", method="POST",
                                     data=json.dumps({"messages": [{"role": "user", "content": "x"}], "stream": True}).encode(),
                                     headers={"Authorization": f"Bearer {s.token}"})
        with urllib.request.urlopen(req, timeout=10) as r:
            body = r.read().decode()
        self.assertIn("data: [DONE]", body)
        self.assertIn('"hello"', body)


class TestCLIParsers(unittest.TestCase):
    def test_claude_result_and_limit(self):
        ok = clis.parse_claude(json.dumps({"result": "fine", "total_cost_usd": 0.02, "usage": {"input_tokens": 5,
                                           "output_tokens": 2}}), 0, 1.0)
        self.assertEqual((ok["text"], ok["error"], ok["cost_usd"]), ("fine", None, 0.02))
        lim = clis.parse_claude(json.dumps({"result": "You've hit your 5-hour limit", "is_error": True}), 1, 0.2)
        self.assertEqual(lim["error"], "usage_limit")
        self.assertEqual(lim["text"], "")

    def test_codex_counts_commands(self):
        events = [{"type": "item.completed", "item": {"type": "command_execution", "command": "cat x"}},
                  {"type": "item.completed", "item": {"type": "agent_message", "text": "{\"score\": 1}"}},
                  {"type": "turn.completed", "usage": {"input_tokens": 100, "output_tokens": 3}}]
        r = clis.parse_codex("\n".join(json.dumps(e) for e in events), 0, 2.0)
        self.assertEqual(r["commands"], 1)
        self.assertEqual(r["input_tokens"], 100)
        self.assertIsNone(r["cost_usd"])

    def test_commands_are_neutral(self):
        c = clis.ClaudeText(binary="claude").command()
        self.assertIn("--no-session-persistence", c)
        self.assertEqual(c[c.index("--tools") + 1], "")
        x = clis.CodexText(binary="codex").command()
        for flag in ("--ephemeral", "--ignore-user-config", "read-only"):
            self.assertIn(flag, x)


def write_tiny_corpus(root: Path) -> Path:
    c = root / "corpus"
    for folder, name, text in [
        ("decisions", "dm-001-alder-db.md", "# Decision memo DM-001: Alder database\n\nDate: 2025-02-01\nType: decision memo\nProgramme: Alder\n\nUse Postgres.\n"),
        ("meeting-notes", "alder-2025-03-01.md", "# Alder meeting\n\nDate: 2025-03-01\nType: meeting notes\nProgramme: Alder\n\n" + "x" * 9000),
        ("meeting-notes", "birch-2025-03-02.md", "# Birch meeting\n\nDate: 2025-03-02\nType: meeting notes\nProgramme: Birch\n\nBirch text.\n"),
        ("steering", "steering-2025-03-05.md", "# Steering\n\nDate: 2025-03-05\nType: steering minutes\n\nAll programmes.\n"),
        ("registers", "assumption-log-2025-02-03.csv", "programme,assumption,value\nAlder,rate,5\n"),
    ]:
        (c / folder).mkdir(parents=True, exist_ok=True)
        (c / folder / name).write_text(text)
    return c


class TestTranscripts(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_one_transcript_per_programme_plus_organisation(self):
        c = write_tiny_corpus(self.tmp)
        self.assertEqual(arm_c.programmes(c), ["Alder", "Birch"])
        idx = arm_c.corpus_transcripts(c, self.tmp / "t")
        self.assertEqual([v["programme"] for v in idx.values()], ["Alder", "Birch", "Organisation"])
        alder = json.loads((self.tmp / "t" / "conversations" / "1.json").read_text())
        self.assertEqual(len(alder["chat"]), 2)  # one session per document, in date order
        first = alder["chat"][0]
        self.assertTrue(first[0]["content"].startswith("Document: Decision memo DM-001"))
        self.assertEqual(first[0]["time_anchor"], "2025-02-01")
        self.assertEqual(len(alder["chat"][1]), 6)  # 9,000+ characters split into three turns
        self.assertEqual(idx["3"]["documents"], 2)  # steering minutes and the CSV register

    def test_slice_by_programme_and_cap(self):
        c = write_tiny_corpus(self.tmp)
        idx = arm_c.corpus_transcripts(c, self.tmp / "t", only=["Alder"], include_org=False, max_docs=1)
        self.assertEqual(list(idx.values()), [{"programme": "Alder", "documents": 1, "turns": 1, "chars": idx["1"]["chars"]}])

    def test_questions_for_picks_by_programme_across_categories(self):
        qs = [{"id": "q1", "category": "why", "question": "Why did Alder change?"},
              {"id": "q2", "category": "why", "question": "Why did Alder move?"},
              {"id": "q3", "category": "lookup", "question": "Who owns the Alder plan?"},
              {"id": "q4", "category": "lookup", "question": "Alder and Birch both?"},
              {"id": "q5", "category": "conflict", "question": "Birch only"}]
        got = [q["id"] for q in arm_c.questions_for(qs, "Alder", ["Alder", "Birch"], 3)]
        self.assertEqual(got, ["q1", "q3", "q2"])


class TestJudging(unittest.TestCase):
    Q = {"question": "Q", "reference": "R", "rubric": {"must": ["a"], "should": ["b"], "must_not": ["c"]}}
    GOOD = '{"must": {"M1": "met"}, "should": {"S1": "met"}, "must_not": {"N1": false}}'

    def test_sanitise_hides_arm_c_citations(self):
        out = arm_c.sanitise("As turn 12 and turns 3-5 of the transcript in bench_corpus show (session 4), via conversation search.")
        for tell in ("turn 12", "turns 3", "transcript", "bench_corpus", "session 4", "conversation search"):
            self.assertNotIn(tell, out)

    def test_codex_judge_refuses_a_judgement_that_ran_commands(self):
        ok = arm_c.judge_codex(FakeText([self.GOOD]), self.Q, "answer", "AB12")
        self.assertEqual(ok["score"], 10.0)
        bad = arm_c.judge_codex(FakeText([self.GOOD], commands=1), self.Q, "answer", "AB12")
        self.assertIsNone(bad["score"])

    def test_parse_judgement_takes_the_last_complete_verdict(self):
        two = '{"must": {"M1": "missed"}}\nCorrection:\n{"must": {"M1": "met"}, "note": "{braces}"}'
        self.assertEqual(arm_c.parse_judgement(two)["must"]["M1"], "met")
        self.assertIsNone(arm_c.parse_judgement("no verdict"))

    def test_agreement(self):
        a = {"judgement": json.loads(self.GOOD), "score": 10.0, "correct": True}
        b = {"judgement": {"must": {"M1": "met"}, "should": {"S1": "partial"}, "must_not": {"N1": False}}, "score": 8.33,
             "correct": True}
        ag = arm_c.agreement([(a, b), (a, {"judgement": None, "score": None})])
        self.assertEqual(ag["answers_judged_by_both"], 1)
        self.assertEqual(ag["criterion_verdict_agreement"], round(2 / 3, 3))
        self.assertEqual(ag["fully_correct_agreement"], 1.0)


class FakeCLI:
    def __init__(self):
        self.prompts = []

    def run(self, prompt, cwd, model, tools, allowed, mcp_config, budget, disallowed=None):
        self.prompts.append((cwd.name, prompt))
        if cwd.name == "judge":
            return {"text": TestJudging.GOOD, "error": None, "cost_usd": 0.01, "seconds": 0.1, "tools": [], "mcp_servers": []}
        if cwd.name == "arm-a":
            return {"text": "A answer", "error": None, "cost_usd": 0.05, "seconds": 1.0, "turns": 3,
                    "tools": ["mcp__brainbench__brain_search"], "mcp_servers": ["brainbench"],
                    "mcp_status": {"brainbench": "connected"}}
        return {"text": "B answer", "error": None, "cost_usd": 0.04, "seconds": 1.0, "tools": ["Read", "Grep", "Glob"],
                "mcp_servers": []}


class FakePipeline:
    calls = []

    def __init__(self, run_dir, answer_be, build_be):
        self.shim = SimpleNamespace(ledger=shim.Ledger())

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def ingest(self, root, scope, ids):
        FakePipeline.calls.append(("ingest", scope, tuple(ids)))
        self.shim.ledger.set_phase("ingest")
        return {"ok": True, "turns": 10}

    def build(self, scope, cid, verify=True, subject_agent=True):
        FakePipeline.calls.append(("build", cid, verify, subject_agent))
        self.shim.ledger.set_phase("build")
        self.shim.ledger.add({"cost_usd": 0.5, "seconds": 3})
        return {"ok": True, "nodes": 5}

    def answer(self, items, scope, workers=2):
        FakePipeline.calls.append(("answer", len(items)))
        self.shim.ledger.set_phase("answer")
        self.shim.ledger.add({"cost_usd": 0.1, "seconds": 2})
        return {"ok": True, "answers": {i["key"]: {"text": "C answer, turn 4", "error": None, "seconds": 2} for i in items}}


class TestThreeArmRun(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.paths = runner.Paths(self.tmp / "bench")
        self.ks = crypto.MemoryKeyStore()
        with mock.patch("sys.stderr"):
            runner.generate(self.paths, self.ks, seed=991, programmes=2, quotas=SMALL)

    def test_dry_run(self):
        plan = arm_c.run(self.paths, self.ks, limit=2, dry_run=True)
        self.assertTrue(plan["dry_run"])
        self.assertEqual(plan["arms"], ["A", "B", "C"])

    def test_run_with_fakes(self):
        FakePipeline.calls = []
        fake, codex = FakeCLI(), FakeText([TestJudging.GOOD])
        with mock.patch.object(arm_c.R, "build_store", return_value={"reused": True}):
            res = arm_c.run(self.paths, self.ks, limit=2, backend=fake, pipeline_cls=FakePipeline, codex_backend=codex)
        self.assertEqual(res["summary"]["C"]["claude"]["scored"], 2)
        self.assertEqual(res["summary"]["A"]["codex"]["mean_score"], 10.0)
        self.assertEqual(res["judge_agreement"]["answers_judged_by_both"], 6)
        self.assertEqual(res["meter"]["C"]["build_cost_usd"], 1.5)
        self.assertTrue(res["meter"]["C"]["graph_valid"])  # 2 programmes + organisation
        self.assertEqual([c[0] for c in FakePipeline.calls], ["ingest", "build", "build", "build", "answer"])
        for p in codex.prompts:
            self.assertNotIn("turn 4", p.split("<<<")[1])
        saved = (self.paths.results / f"{res['stamp']}.json").read_text()
        bundle = runner.open_bundle(self.paths, self.ks)
        for q in bundle["questions"][:2]:
            self.assertNotIn(q["question"], saved)
        self.assertTrue((self.paths.runs / res["stamp"] / "details.enc").exists())
        self.assertFalse((self.paths.runs / res["stamp"] / "arm-b").exists())

    def test_private_store_never_points_at_the_weekly_store(self):
        p = arm_c.private_store(self.paths)
        self.assertNotEqual(p.store, self.paths.store)
        self.assertEqual(p.results, self.paths.results)


if __name__ == "__main__":
    unittest.main()
