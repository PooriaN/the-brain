"""The overnight run, neural embeddings through the shim, usage-limit waits and the judgement parser, with fakes only.

Nothing here calls a model, starts fastembed, touches Postgres or reads ~/.brain-benchmark.
"""

from __future__ import annotations

import datetime as dt
import json
import shutil
import sys
import tempfile
import textwrap
import threading
import unittest
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from brain.bench import arm_c, beam, clis, crypto, overnight, runner, shim

SMALL = {"supersession": 2, "assumption": 2, "conflict": 2, "dependency": 2, "why": 2, "lookup": 2}
GOOD = '{"must": {"M1": "met"}, "should": {"S1": "met"}, "must_not": {"N1": false}}'

FAKE_EMBED_WORKER = textwrap.dedent('''
    import json, os, sys
    dims = None
    for line in sys.stdin:
        req = json.loads(line)
        if req["cmd"] == "init":
            if req["model"] == "missing":
                print(json.dumps({"ok": False, "error": "model not cached and downloads are off"}), flush=True)
                continue
            dims = 8 if os.environ.get("HF_HUB_OFFLINE") == "1" else 9
            print(json.dumps({"ok": True, "dims": dims}), flush=True)
        else:
            v = 1.0 if req.get("input_type") == "query" else 0.5
            print(json.dumps({"ok": True, "vectors": [[v] * dims for _ in req["texts"]]}), flush=True)
''')


class FakeText:
    def __init__(self, reply="x"):
        self.reply = reply
        self.prompts = []

    def complete(self, prompt):
        self.prompts.append(prompt)
        return {"text": self.reply, "error": None, "cost_usd": 0.01, "seconds": 0.1, "input_tokens": 3, "output_tokens": 1,
                "commands": 0}


def post(url, body, token):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())


# ----- 1. neural embeddings through the shim -------------------------------------------------------------
class TestEmbeddings(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.script = self.tmp / "fake_embed_worker.py"
        self.script.write_text(FAKE_EMBED_WORKER)

    def embedder(self, model="BAAI/bge-small-en-v1.5"):
        return shim.FastEmbedder(model=model, python=sys.executable, script=self.script, cache_dir=str(self.tmp))

    def test_shim_serves_the_worker_vectors_with_the_probed_width(self):
        s = shim.Shim(FakeText(), embedder=self.embedder())
        s.start()
        self.addCleanup(s.stop)
        self.assertEqual(s.dims, 8)  # probed from the worker, which ran with HF_HUB_OFFLINE=1
        q = post(s.url + "/embeddings", {"model": "m", "input": ["a", "b"], "input_type": "query"}, s.token)
        p = post(s.url + "/embeddings", {"model": "m", "input": "c", "input_type": "passage"}, s.token)
        self.assertEqual([len(d["embedding"]) for d in q["data"]], [8, 8])
        self.assertEqual((q["data"][0]["embedding"][0], p["data"][0]["embedding"][0]), (1.0, 0.5))
        self.assertEqual(q["model"], "BAAI/bge-small-en-v1.5")
        self.assertEqual(s.ledger.snapshot()["default"]["embedding_requests"], 2)

    def test_pipeline_configures_their_code_with_the_probed_width(self):
        pl = arm_c.Pipeline(self.tmp / "run", FakeText(), embedder=self.embedder())
        with pl:
            env = pl.env
        self.assertEqual(env["EMBED_DIMENSIONS"], "8")
        self.assertEqual(env["EMBED_MODEL"], "BAAI/bge-small-en-v1.5")
        self.assertGreater(int(env["LLM_INVOKE_TIMEOUT_S"]), 12 * 3600)  # longer than any usage-limit wait

    def test_a_dead_worker_is_restarted_once(self):
        e = self.embedder()
        e.start()
        self.addCleanup(e.stop)
        old = e.proc
        old.kill()
        old.wait()
        self.assertEqual(len(e.embed(["a"], "passage")[0]), 8)
        self.assertIsNot(e.proc, old)

    def test_a_model_that_would_need_a_download_fails(self):
        with self.assertRaises(shim.EmbedderUnavailable):
            self.embedder("missing").start()

    def test_hashed_is_only_an_explicit_fallback(self):
        self.assertIsInstance(shim.make_embedder("hashed"), shim.HashedEmbedder)
        self.assertIsInstance(shim.make_embedder("fastembed"), shim.FastEmbedder)
        self.assertIsInstance(shim.Shim(FakeText()).embedder, shim.FastEmbedder)
        with self.assertRaises(ValueError):
            shim.make_embedder("other")

    def test_run_worker_reports_a_timeout_instead_of_crashing(self):
        with mock.patch.object(arm_c.subprocess, "run", side_effect=arm_c.subprocess.TimeoutExpired("x", 1)):
            res = arm_c.run_worker({"cmd": "build"}, {}, self.tmp / "logs" / "b.log", timeout=1)
        self.assertFalse(res["ok"])
        self.assertIn("timed out", res["error"])


# ----- 2. usage limits ----------------------------------------------------------------------------------
class FakeClock:
    def __init__(self, t=1_800_000_000.0):
        self.t = t
        self.slept = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s
        self.slept += s


class TestUsageLimits(unittest.TestCase):
    NOW = dt.datetime(2026, 12, 20, 22, 0, tzinfo=dt.timezone.utc).timestamp()

    def test_limit_detection(self):
        for msg in ("You've hit your 5-hour limit", "Claude AI usage limit reached|1734567890",
                    "You've hit your usage limit. Upgrade to Pro or try again at 3:42 PM.", "5-hour limit reached ∙ resets 2am"):
            self.assertTrue(clis.is_limit_message(msg), msg)
        for msg in ("Exceeded USD budget limit", "prompt is too long", "context length limit exceeded", "", None,
                    "Context limit reached", "You've hit your monthly spend limit", "out of usage credits"):
            self.assertFalse(clis.is_limit_message(msg), msg)

    def test_parse_reset(self):
        now = self.NOW
        self.assertEqual(clis.parse_reset("usage limit reached|1734567890", now), 1734567890.0)
        self.assertEqual(clis.parse_reset("try again in 2 hours 30 minutes", now), now + 9000)
        self.assertEqual(clis.parse_reset("Try again in 1 day 4 hours", now), now + 100800)
        t = clis.parse_reset("You've hit your limit · resets 3am (UTC)", now)
        self.assertEqual(dt.datetime.fromtimestamp(t, dt.timezone.utc), dt.datetime(2026, 12, 21, 3, 0, tzinfo=dt.timezone.utc))
        t = clis.parse_reset("limit reached, resets 11:30pm (Europe/Brussels)", now)  # 22:00 UTC is 23:00 in Brussels
        self.assertEqual(t - now, 30 * 60)
        t = clis.parse_reset("try again at Dec 24th, 2026 3:05 AM (UTC)", now)
        self.assertEqual(dt.datetime.fromtimestamp(t, dt.timezone.utc), dt.datetime(2026, 12, 24, 3, 5, tzinfo=dt.timezone.utc))
        self.assertIsNone(clis.parse_reset("You've hit your limit", now))
        self.assertIsNone(clis.parse_reset("resets soon", now))

    def gate(self, **kw):
        clk = FakeClock(self.NOW)
        return clis.LimitGate(clock=clk, sleep=clk.sleep, **kw), clk

    def test_gate_waits_until_the_parsed_reset_and_logs_without_the_message(self):
        log = Path(tempfile.mkdtemp()) / "limits.jsonl"
        self.addCleanup(shutil.rmtree, log.parent, True)
        g, clk = self.gate(log_path=log)
        self.assertTrue(g.wait("claude", "SECRET-ISH You've hit your limit · try again in 2 hours"))
        self.assertAlmostEqual(clk.slept, 7200 + 60, delta=1)
        self.assertEqual(g.summary()["waits"], 1)
        text = log.read_text()
        self.assertIn('"usage_limit_wait"', text)
        self.assertIn('"basis": "reset time"', text)
        self.assertNotIn("SECRET-ISH", text)

    def test_gate_backs_off_up_to_30_minutes(self):
        g, clk = self.gate()
        waits = []
        for _ in range(5):
            before = clk.t
            g.wait("codex", "usage limit")
            waits.append(round(clk.t - before))
        self.assertEqual(waits, [300, 600, 1200, 1800, 1800])
        g.note_success("codex")
        before = clk.t
        g.wait("codex", "usage limit")
        self.assertEqual(round(clk.t - before), 300)

    def test_gate_cap_stops_waiting(self):
        g, clk = self.gate(cap_seconds=3600)
        self.assertFalse(g.wait("claude", "limit reached, try again in 5 hours"))
        self.assertTrue(g.exhausted)
        self.assertEqual(clk.slept, 0)
        self.assertFalse(g.wait("claude", "limit reached, try again in 1 minute"))

    def test_threads_hitting_the_same_limit_share_one_wait(self):
        g = clis.LimitGate(sleep=lambda s: None, clock=lambda: self.NOW)
        g.until["claude"] = self.NOW + 600  # a wait already in progress
        g.waited = 600.0
        g.clock = iter([self.NOW, self.NOW + 601]).__next__
        self.assertTrue(g.wait("claude", "try again in 3 hours"))
        self.assertEqual(g.waited, 600.0)  # the follower added nothing

    def test_with_limit_retry_waits_then_returns_the_real_result(self):
        g, clk = self.gate()
        results = iter([{"error": "usage_limit", "limit_message": "try again in 10 minutes"}, {"error": None, "text": "ok"}])
        with mock.patch.object(clis, "GATE", g):
            res = clis.with_limit_retry("claude", lambda: next(results))
        self.assertEqual(res["text"], "ok")
        self.assertAlmostEqual(clk.slept, 660, delta=1)

    def test_parsers_flag_limits_only(self):
        lim = clis.parse_claude(json.dumps({"result": "Claude AI usage limit reached|1734567890", "is_error": True}), 1, 0.1)
        self.assertEqual((lim["error"], lim["text"]), ("usage_limit", ""))
        budget = clis.parse_claude(json.dumps({"result": "limit", "is_error": True, "subtype": "error_max_budget_usd"}), 1, 0.1)
        self.assertEqual(budget["error"], "error_max_budget_usd")
        stderr_only = clis.parse_claude("", 1, 0.1, "Error: You've hit your session limit")
        self.assertEqual(stderr_only["error"], "usage_limit")
        cx = clis.parse_codex(json.dumps({"type": "error", "message": "You've hit your usage limit. Try again in 3 hours."}), 1, 0.1)
        self.assertEqual(cx["error"], "usage_limit")
        self.assertIn("3 hours", cx["limit_message"])

    def test_weekly_runner_cli_waits_and_retries(self):
        limit = json.dumps({"type": "result", "is_error": True, "result": "You've hit your limit · try again in 5 minutes"})
        good = "\n".join([json.dumps({"type": "system", "subtype": "init", "tools": ["Read"], "mcp_servers": []}),
                          json.dumps({"type": "result", "is_error": False, "result": "done", "total_cost_usd": 0.01})])
        procs = iter([SimpleNamespace(stdout=limit.encode(), stderr=b"", returncode=1),
                      SimpleNamespace(stdout=good.encode(), stderr=b"", returncode=0)])
        g, clk = self.gate()
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        with mock.patch.object(clis, "GATE", g), mock.patch.object(runner.subprocess, "run", side_effect=lambda *a, **k: next(procs)):
            res = runner.ClaudeCLI(binary="claude").run("p", tmp, "sonnet", ["Read"], ["Read"], {"mcpServers": {}}, 0.5)
        self.assertEqual((res["text"], res["error"]), ("done", None))
        self.assertEqual(g.waits, 1)
        self.assertAlmostEqual(clk.slept, 360, delta=1)


# ----- 3. the weekly runner's judgement parser ---------------------------------------------------------
class TestJudgementParser(unittest.TestCase):
    def test_two_objects_take_the_last_valid_verdict(self):
        two = '{"must": {"M1": "missed"}}\nOn reflection:\n{"must": {"M1": "met"}, "comment": "a {brace}"}'
        self.assertEqual(runner.parse_judgement(two)["must"]["M1"], "met")
        trailing = '{"must": {"M1": "met"}} and an aside {"note": 1}'
        self.assertEqual(runner.parse_judgement(trailing)["must"]["M1"], "met")
        self.assertEqual(runner.parse_judgement('```json\n' + GOOD + '\n```')["should"]["S1"], "met")
        self.assertIsNone(runner.parse_judgement("no verdict at all"))
        self.assertIs(arm_c.parse_judgement, runner.parse_judgement)


# ----- 4. the overnight run ------------------------------------------------------------------------------
class FakeCLI:
    """Stands in for runner.ClaudeCLI: arms A and B, the Claude judge and BEAM arm A."""

    def __init__(self, limit_after: int | None = None, fail_first_answer: bool = False):
        self.calls = []
        self.limit_after = limit_after
        self.fail_first_answer = fail_first_answer
        self.lock = threading.Lock()

    def run(self, prompt, cwd, model, tools, allowed, mcp_config, budget, disallowed=None):
        with self.lock:
            self.calls.append(cwd.name)
            n = len(self.calls)
            fail = self.fail_first_answer and cwd.name == "arm-a" and "Question:" in prompt
            if fail:
                self.fail_first_answer = False
        if self.limit_after is not None and n > self.limit_after:
            clis.GATE.exhausted = True
            return {"text": "", "error": "usage_limit", "tools": [], "mcp_servers": []}
        if fail:  # a timeout: no text, no tool list
            return {"text": "", "error": "timeout", "seconds": 900.0}
        if cwd.name == "judge":
            return {"text": GOOD, "error": None, "cost_usd": 0.01, "seconds": 0.1, "tools": [], "mcp_servers": []}
        if cwd.name == "arm-a":
            return {"text": "ANSWERTEXT-A", "error": None, "cost_usd": 0.05, "seconds": 1.0, "turns": 3,
                    "tools": ["mcp__brainbench__brain_search"], "mcp_servers": ["brainbench"],
                    "mcp_status": {"brainbench": "connected"}}
        return {"text": "B answer", "error": None, "cost_usd": 0.04, "seconds": 1.0, "tools": ["Read", "Grep", "Glob"],
                "mcp_servers": []}


class FakePipeline:
    calls: list = []

    def __init__(self, run_dir, answer_be, build_be):
        self.shim = SimpleNamespace(ledger=shim.Ledger())

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def ingest(self, root, scope, ids):
        FakePipeline.calls.append(("ingest", scope))
        return {"ok": True, "turns": 10}

    def build(self, scope, cid, verify=True, subject_agent=True):
        FakePipeline.calls.append(("build", scope, cid, verify, subject_agent))
        self.shim.ledger.set_phase("build")
        self.shim.ledger.add({"cost_usd": 0.5, "seconds": 3})
        return {"ok": True, "statements": 7}

    def answer(self, items, scope, workers=2):
        FakePipeline.calls.append(("answer", scope, len(items)))
        self.shim.ledger.set_phase("answer")
        self.shim.ledger.add({"cost_usd": 0.1, "seconds": 2})
        return {"ok": True, "answers": {i["key"]: {"text": "C answer, turn 4", "error": None, "seconds": 2} for i in items}}


def tiny_beam(home: Path) -> beam.BeamPaths:
    bp = beam.BeamPaths(home)
    bp.conversations.mkdir(parents=True)
    chat = [[{"role": "user", "content": "I moved to Ghent.", "time_anchor": "March-01-2024"},
             {"role": "assistant", "content": "Noted."}]]
    (bp.conversations / "7.json").write_text(json.dumps({"conversation_id": "7", "chat": chat}))
    qs = [{"conversation_id": "7", "ability": "knowledge_update", "question_index": 0, "question": "SECRETQ where do I live",
           "ideal_response": "", "difficulty": "easy", "rubric": ["Ghent"]},
          {"conversation_id": "7", "ability": "abstention", "question_index": 0, "question": "SECRETQ my pet",
           "ideal_response": "unknown", "difficulty": "easy", "rubric": ["says unknown"]}]
    bp.questions.write_text(json.dumps(qs))
    return bp


class TestOvernight(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = self.tmp / "bench"
        self.paths = runner.Paths(self.home)
        self.ks = crypto.MemoryKeyStore()
        with mock.patch("sys.stderr"):
            runner.generate(self.paths, self.ks, seed=991, programmes=2, quotas=SMALL)
        self.bp = tiny_beam(self.home)
        self.gate = clis.LimitGate(sleep=lambda s: None)
        p = mock.patch.object(clis, "GATE", self.gate)
        p.start()
        self.addCleanup(p.stop)
        for target in (mock.patch.object(overnight.R, "build_store", return_value={"reused": True}),
                       mock.patch.object(overnight, "embed_arm_a", return_value={"embedded": 0, "total": 0}),
                       mock.patch.object(beam, "build_brain_store", return_value={"sessions": 1}),
                       mock.patch("sys.stderr")):
            target.start()
            self.addCleanup(target.stop)
        FakePipeline.calls = []

    def ctx(self, cli, name="2026-12-20-overnight"):
        cfg = overnight.Config(repo_summary=False, workers=2, judge_workers=2, beam_build_workers=2)
        judges = {"claude": FakeText('{"score": 1, "reason": "ok"}'), "codex": FakeText('{"score": 0.5}')}
        return overnight.Context(self.paths, self.bp, self.ks.get_or_create(), name, cfg, backend=cli,
                                 codex_backend=FakeText(GOOD), judge_backends=judges, pipeline_cls=FakePipeline)

    def test_full_run_then_nothing_left_to_do(self):
        cli = FakeCLI()
        out = overnight.run(self.ctx(cli))
        self.assertEqual(out["status"], "finished", out)
        res_dir = self.paths.results / "2026-12-20-overnight"
        t3 = json.loads((res_dir / "track3.json").read_text())
        bm = json.loads((res_dir / "beam.json").read_text())
        self.assertEqual(t3["questions"], 12)
        self.assertEqual(t3["summary"]["A"]["claude"]["scored"], 12)
        self.assertEqual(t3["summary"]["C"]["codex"]["scored"], 12)
        self.assertEqual(t3["judge_agreement"]["answers_judged_by_both"], 36)
        self.assertTrue(t3["arm_c_graph"]["graph_valid"])
        self.assertEqual(bm["summary"]["A"]["claude"]["overall"], 1.0)
        self.assertEqual(bm["summary"]["C"]["codex"]["overall"], 0.5)
        builds = [c for c in FakePipeline.calls if c[0] == "build"]
        self.assertEqual(len(builds), 3 + 1)  # 2 programmes + organisation, then 1 BEAM conversation
        self.assertTrue(all(c[3] and c[4] for c in builds))  # verify and subject agent always on
        # Nothing revealing outside the sealed files.
        bundle = runner.open_bundle(self.paths, self.ks)
        for f in list(res_dir.iterdir()):
            text = f.read_text()
            self.assertNotIn("SECRETQ", text)
            self.assertNotIn("ANSWERTEXT", text)
            for q in bundle["questions"]:
                self.assertNotIn(q["question"], text)
                self.assertNotIn(q["reference"], text)
        self.assertTrue((res_dir / "summary.md").exists())
        self.assertIn("Usage-limit waits: 0", (res_dir / "summary.md").read_text())
        # A restart finds every stage done and makes no calls.
        n = len(cli.calls)
        again = overnight.run(self.ctx(cli))
        self.assertEqual(again["status"], "finished")
        self.assertEqual(len(cli.calls), n)

    def test_cap_reached_pauses_and_a_restart_skips_finished_work(self):
        first = FakeCLI(limit_after=10)  # 2 probes and 8 answers, then the cap is spent
        out = overnight.run(self.ctx(first))
        self.assertEqual(out["status"], "paused")
        prog = json.loads((self.paths.results / "2026-12-20-overnight" / "progress.json").read_text())
        self.assertEqual(prog["stages"]["store"]["status"], "done")
        self.assertEqual(prog["stages"]["graph"]["status"], "done")
        self.assertEqual(prog["stages"]["track3"]["status"], "interrupted")
        done = len(overnight.Checkpoints(self.paths.runs / "2026-12-20-overnight" / "state", self.ks.get()).all("t3-answer"))
        self.assertEqual(done, 8)
        builds_before = len([c for c in FakePipeline.calls if c[0] == "build"])
        self.gate.exhausted = False
        second = FakeCLI()
        out = overnight.run(self.ctx(second))
        self.assertEqual(out["status"], "finished")
        self.assertEqual(second.calls.count("arm-a") + second.calls.count("arm-b"), 2 + (24 - 8) + 2)  # probes, the rest, BEAM arm A
        self.assertEqual(len([c for c in FakePipeline.calls if c[0] == "build"]), builds_before + 1)  # only the BEAM graph
        self.assertEqual(len(prog["sessions"]) + 1, len(json.loads(
            (self.paths.results / "2026-12-20-overnight" / "progress.json").read_text())["sessions"]))

    def test_a_failed_answer_is_asked_again(self):
        cli = FakeCLI(fail_first_answer=True)
        out = overnight.run(self.ctx(cli))
        self.assertEqual(out["status"], "finished", out)
        self.assertEqual(cli.calls.count("arm-a"), 1 + 12 + 1 + 2)  # probe, 12 questions, one retry, BEAM arm A
        answers = overnight.Checkpoints(self.paths.runs / "2026-12-20-overnight" / "state", self.ks.get()).all("t3-answer")
        self.assertTrue(all(v.get("text") and not v.get("error") for v in answers.values()))

    def test_the_wait_cap_covers_every_session(self):
        d = self.paths.results / "2026-12-20-overnight"
        d.mkdir(parents=True)
        (d / "progress.json").write_text(json.dumps({"stages": {}, "sessions": [{}], "status": "paused",
                                                     "limit_waits": {"waits": 3, "total_waited_seconds": 11 * 3600}}))
        overnight.run(self.ctx(FakeCLI()))
        self.assertEqual(self.gate.cap, 3600)  # 12 hours less the 11 already waited

    def test_restart_resumes_the_latest_unfinished_run(self):
        d = self.paths.results / "2026-12-19-overnight"
        d.mkdir(parents=True)
        (d / "progress.json").write_text(json.dumps({"status": "paused"}))
        self.assertEqual(overnight.run_name(self.paths), "2026-12-19-overnight")
        (d / "progress.json").write_text(json.dumps({"status": "finished"}))
        self.assertTrue(overnight.run_name(self.paths).endswith("-overnight"))
        self.assertNotEqual(overnight.run_name(self.paths), "2026-12-19-overnight")

    def test_checkpoints_are_sealed(self):
        ck = overnight.Checkpoints(self.tmp / "state", self.ks.get_or_create())
        ck.put("t3-answer", "q001:A", {"text": "SECRET answer"})
        raw = b"".join(p.read_bytes() for p in (self.tmp / "state").rglob("*.enc"))
        self.assertNotIn(b"SECRET", raw)
        self.assertNotIn(b"q001", b"".join(str(p).encode() for p in (self.tmp / "state").rglob("*")))
        self.assertEqual(overnight.Checkpoints(self.tmp / "state", self.ks.get()).get("t3-answer", "q001:A")["text"], "SECRET answer")

    def test_second_copy_refuses_to_start(self):
        (self.home / "overnight.pid").write_text(str(__import__("os").getpid() + 0))
        with mock.patch.object(overnight.os, "getpid", return_value=1):
            with self.assertRaises(SystemExit):
                overnight.acquire_lock(self.home)


if __name__ == "__main__":
    unittest.main()
