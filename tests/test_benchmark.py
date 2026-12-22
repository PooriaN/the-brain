"""Track 3 benchmark: generator, encryption, loader, scoring and runner with fake CLI backends.

These tests use their own seeds and temporary directories. They never touch the real
held-out set, the real Keychain item or ~/.brain-benchmark, and they print nothing.
"""

from __future__ import annotations

import ast
import json
import secrets
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from brain.bench import corpus, crypto, loader, questions, runner, world
from brain.service import Brain

SMALL = {"supersession": 2, "assumption": 2, "conflict": 2, "dependency": 2, "why": 2, "lookup": 2}


class TestGenerator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.W = world.build_world(424242)
        cls.manifest = corpus.write_corpus(cls.W, cls.tmp / "corpus")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_deterministic_for_a_seed(self):
        self.assertEqual(json.dumps(world.build_world(424242), sort_keys=True), json.dumps(self.W, sort_keys=True))
        self.assertNotEqual(json.dumps(world.build_world(1), sort_keys=True), json.dumps(self.W, sort_keys=True))

    def test_scale_is_beyond_one_context(self):
        self.assertGreaterEqual(self.manifest["documents"], 150)
        self.assertGreaterEqual(self.manifest["words"], 400_000)
        types = {f["type"] for f in self.manifest["files"]}
        for t in ("meeting_notes", "memo", "chat", "plan", "spec", "steering", "csv_assumptions", "csv_budget"):
            self.assertIn(t, types)

    def test_every_document_is_marked_synthetic(self):
        for f in self.manifest["files"]:
            head = (self.tmp / "corpus" / f["path"]).read_text()[:400]
            self.assertIn("SYNTHETIC BENCHMARK", head, f["path"])

    def test_every_fact_is_stated_where_it_was_placed(self):
        fails = corpus.verify(self.W, self.tmp / "corpus")
        self.assertEqual(sum(fails.values()), 0, fails)

    def test_ground_truth_has_the_hard_cases(self):
        W = self.W
        self.assertTrue(any(len(d["steps"]) >= 2 for d in W["decisions"]))
        self.assertTrue(any(s["mode"] == "chat" for d in W["decisions"] for s in d["steps"]))
        self.assertTrue(any(not s["logged"] for a in W["assumptions"] for s in a["steps"][1:]))
        self.assertTrue(any(c["resolution"] is None for c in W["conflicts"]))
        self.assertTrue(any(c["resolution"] for c in W["conflicts"]))
        self.assertTrue(any(c["op"] == "remove" for c in W["dep_changes"]))
        self.assertTrue(W["renames"])

    def test_questions_cover_the_quotas(self):
        qs = questions.generate(self.W)
        self.assertEqual(len(qs), 100)
        self.assertEqual(questions.category_counts(qs), dict(sorted(questions.QUOTAS.items())))
        self.assertEqual(len({q["id"] for q in qs}), 100)
        self.assertEqual(len({q["question"] for q in qs}), 100)
        for q in qs:
            self.assertTrue(q["rubric"]["must"] and q["reference"])
            self.assertFalse(any(k.startswith("_") for k in q))

    def test_current_state_helpers(self):
        dec = next(d for d in self.W["decisions"] if len(d["steps"]) >= 2)
        self.assertEqual(world.decision_at(self.W, dec, world.WEEKS + 1), dec["steps"][-1]["option"])
        self.assertEqual(world.decision_at(self.W, dec, dec["steps"][1]["week"] - 1), dec["steps"][0]["option"])


class TestCrypto(unittest.TestCase):
    def test_round_trip_and_tamper(self):
        ks = crypto.MemoryKeyStore()
        key = ks.get_or_create()
        blob = crypto.seal(b"held-out payload", key)
        self.assertEqual(crypto.unseal(blob, key), b"held-out payload")
        self.assertNotIn(b"held-out payload", blob)
        self.assertNotEqual(blob[8:24], crypto.seal(b"held-out payload", key)[8:24], "IV must be fresh per write")
        bad = bytearray(blob)
        bad[-1] ^= 1
        with self.assertRaises(crypto.CryptoError):
            crypto.unseal(bytes(bad), key)
        with self.assertRaises(crypto.CryptoError):
            crypto.unseal(blob, secrets.token_bytes(32))

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("security"), "macOS Keychain only")
    def test_keychain_round_trip_with_temporary_item(self):
        ks = crypto.KeychainKeyStore(service=f"the-brain-benchmark-test-{secrets.token_hex(4)}", account="test")
        try:
            key = ks.create()
            self.assertEqual(ks.get(), key)
            self.assertEqual(crypto.unseal(crypto.seal(b"x", key), ks.get()), b"x")
        finally:
            ks.delete()
        self.assertIsNone(ks.get())


class TestLoader(unittest.TestCase):
    def test_loader_reads_only_the_corpus(self):
        tree = ast.parse(Path(loader.__file__).read_text())
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                imported |= {a.name for a in node.names} | {node.module or ""}
            elif isinstance(node, ast.Import):
                imported |= {a.name for a in node.names}
        for forbidden in ("world", "questions", "runner", "crypto", "brain.bench.world", "brain.bench.questions"):
            self.assertNotIn(forbidden, imported)

    def test_explicit_marker_curation(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            W = world.build_world(5150, programmes=2)
            corpus.write_corpus(W, tmp / "corpus")
            files = loader.corpus_files(tmp / "corpus")
            chains: dict = {}
            for d, p in files:
                if p.parent.name == "decisions":
                    t = p.read_text()
                    key = (t.split("Programme: ")[1].split("\n")[0], t.split("Topic: ")[1].split("\n")[0])
                    chains.setdefault(key, []).append(p)
            chain = next((v for v in chains.values() if len(v) >= 2), None)
            marker_notes = [p for d, p in files if p.parent.name == "meeting-notes" and "- Dependency " in p.read_text()][:1]
            keep = [p for d, p in files if "component-register" in p.name][:1]
            keep += [p for d, p in files if "assumption-log" in p.name][:2]
            keep += [p for d, p in files if p.parent.name == "specs" and p.name.endswith("-v1.md")][:3]
            keep += (chain or []) + marker_notes
            sel = [(d, p) for d, p in files if p in keep]
            brain = Brain(tmp / "store", tmp / "cache", writer_id="laptop-local", drafts_path=tmp / "drafts")
            brain.init()
            ld = loader.Loader(brain)
            for d, p in sel:
                ld.load_file(d, p, tmp / "corpus")
            recs = brain.records(brain.snapshot())
            kinds = {r["kind"] for r in recs.values()}
            self.assertIn("component", kinds)
            self.assertIn("assumption", kinds)
            self.assertEqual(ld.stats["sources"], len(sel))
            # CSV rows became citable passages.
            reg = [r for r in recs.values() if r["kind"] == "component"]
            self.assertTrue(all(r["evidence"] for r in reg))
            if chain:
                decs = [r for r in recs.values() if r["kind"] == "decision"]
                self.assertTrue(any(r["status"] == "superseded" for r in decs))
                self.assertTrue(any(any(rel["type"] == "supersedes" for rel in r["relations"]) for r in decs))
            self.assertTrue(brain.status()["store_clean"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_csv_conversion_keeps_every_row(self):
        md = loader.csv_to_markdown("# comment\na,b\n1,2\n3,\"4,5\"\n", "T", "2025-01-01")
        self.assertIn("- a: 1; b: 2", md)
        self.assertIn("- a: 3; b: 4,5", md)


class TestScoring(unittest.TestCase):
    RUB = {"must": ["x"], "should": ["y", "z"], "must_not": ["n"]}

    def test_full_marks(self):
        s = runner.score(self.RUB, {"must": {"M1": "met"}, "should": {"S1": "met", "S2": "met"}, "must_not": {"N1": False}})
        self.assertEqual((s["score"], s["correct"]), (10.0, True))

    def test_partial_and_violation(self):
        s = runner.score(self.RUB, {"must": {"M1": "partial"}, "should": {"S1": "met", "S2": "missed"}, "must_not": {"N1": True}})
        self.assertEqual(s["score"], 2.5)
        self.assertFalse(s["correct"])

    def test_unparseable_judgement(self):
        self.assertIsNone(runner.score(self.RUB, runner.parse_judgement("no json here"))["score"])

    def test_sanitise_hides_the_arm(self):
        text = "Per src-0123456789ab:p12 and dec-dm-004 (meeting-notes/x-2025-01-01.md), the Brain says so; brain_search found passages."
        out = runner.sanitise(text)
        for tell in ("src-", "dec-dm", ".md", "Brain", "brain_search", "passages"):
            self.assertNotIn(tell, out)


class FakeCLI:
    """Stands in for `claude -p`: canned answers, a canned judge, and a record of prompts."""

    def __init__(self, arm_b_tools=("Read", "Grep", "Glob"), arm_a_tools=("mcp__brainbench__brain_search", "mcp__brainbench__brain_get")):
        self.prompts = []
        self.arm_b_tools = list(arm_b_tools)
        self.arm_a_tools = list(arm_a_tools)

    def run(self, prompt, cwd, model, tools, allowed, mcp_config, budget, disallowed=None):
        self.prompts.append((cwd.name, prompt))
        if cwd.name == "judge":
            return {"text": '{"must": {"M1": "met"}, "should": {"S1": "partial"}, "must_not": {"N1": false}, "comment": "ok"}',
                    "error": None, "cost_usd": 0.01, "seconds": 0.1, "turns": 1, "tools": [], "mcp_servers": []}
        if cwd.name == "arm-a":
            return {"text": "Answer citing src-0123456789ab:p3 and dec-dm-001 from the Brain.", "error": None, "cost_usd": 0.05,
                    "seconds": 1.0, "turns": 3, "tools": self.arm_a_tools,
                    "mcp_servers": ["brainbench"], "mcp_status": {"brainbench": "connected"}}
        return {"text": "Answer citing notes/x.md.", "error": None, "cost_usd": 0.04, "seconds": 1.0, "turns": 4,
                "tools": self.arm_b_tools, "mcp_servers": []}


class TestRunner(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.paths = runner.Paths(self.tmp / "bench")
        self.ks = crypto.MemoryKeyStore()
        with mock.patch("sys.stderr"):
            self.gen = runner.generate(self.paths, self.ks, seed=777, programmes=2, quotas=SMALL)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_bundle_is_encrypted_and_bound_to_the_corpus(self):
        blob = self.paths.bundle.read_bytes()
        self.assertTrue(blob.startswith(crypto.MAGIC))
        self.assertNotIn(b"question", blob)
        bundle = runner.open_bundle(self.paths, self.ks)
        self.assertEqual(bundle["corpus_sha256"], corpus.corpus_hash(self.paths.corpus))
        self.assertEqual(self.gen["questions"], len(bundle["questions"]))
        with self.assertRaises(SystemExit):
            runner.generate(self.paths, self.ks, seed=778, programmes=2, quotas=SMALL)

    def test_dry_run_makes_no_calls(self):
        fake = FakeCLI()
        plan = runner.run(self.paths, self.ks, backend=fake, dry_run=True, repo_summary=False)
        self.assertTrue(plan["dry_run"])
        self.assertEqual(fake.prompts, [])

    def test_full_run_with_fake_backend(self):
        fake = FakeCLI()
        with mock.patch.object(runner, "build_store", return_value={"reused": True}), mock.patch("sys.stderr"):
            res = runner.run(self.paths, self.ks, backend=fake, limit=3, repo_summary=False, workers=2, stamp="test")
        self.assertEqual(res["summary"]["overall"]["questions"], 3)
        self.assertEqual(len(fake.prompts), 14)  # 2 probes + 3 questions x (2 answers + 2 blind judgements)
        judge_prompts = [p for c, p in fake.prompts if c == "judge"]
        for p in judge_prompts:
            for tell in ("src-0123456789ab", "dec-dm-001", "Brain", ".md", "arm"):
                self.assertNotIn(tell, p.split("<<<")[1])
        saved = json.loads((self.paths.results / "test.json").read_text())
        self.assertNotIn("question", json.dumps(saved["rows"]))
        details = json.loads(crypto.unseal((self.paths.runs / "test" / "details.enc").read_bytes(), self.ks.get()))
        self.assertEqual(len(details["labels"]), 6)
        self.assertFalse((self.paths.runs / "test" / "arm-b").exists())
        self.assertIn("Brain", runner.summary_markdown(saved))

    def test_guard_aborts_before_spending(self):
        for fake in (FakeCLI(arm_b_tools=("Read", "Bash")), FakeCLI(arm_a_tools=("mcp__brainbench__brain_search", "mcp__brainbench__brain_submit_change"))):
            with mock.patch.object(runner, "build_store", return_value={"reused": True}), mock.patch("sys.stderr"):
                with self.assertRaises(SystemExit):
                    runner.run(self.paths, self.ks, backend=fake, limit=1, repo_summary=False, workers=1, stamp="guard")
            self.assertLessEqual(len(fake.prompts), 2, "only the probes may run before the guard aborts")

    def test_corpus_change_is_refused(self):
        f = next(self.paths.corpus.rglob("*.md"))
        f.write_text(f.read_text() + "\nedited\n")
        with self.assertRaises(SystemExit):
            runner.run(self.paths, self.ks, backend=FakeCLI(), dry_run=True)


class TestCLI(unittest.TestCase):
    def test_help(self):
        proc = subprocess.run([sys.executable, "-m", "brain.bench", "--help"], capture_output=True, cwd=Path(__file__).resolve().parent.parent)
        self.assertEqual(proc.returncode, 0)
        self.assertIn(b"generate", proc.stdout)


if __name__ == "__main__":
    unittest.main()
