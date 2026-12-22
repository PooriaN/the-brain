"""Statement layer end to end with a fake model backend: extraction, the governed writer,
sealing, derivation, retrieval, MCP tools and the CLI."""

import io
import json
import os
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_m1a import AGENT, USER  # noqa: E402  (also forces the in-memory keystore)

from brain import sealed  # noqa: E402
from brain.mcp_server import Server  # noqa: E402
from brain.service import Brain, ValidationFailed  # noqa: E402
from brain.statements import pipeline, retrieve, storage  # noqa: E402
from brain.statements import cli as st_cli  # noqa: E402
from brain.statements.backend import FakeBackend  # noqa: E402
from brain.statements.digest import render  # noqa: E402

TRANSCRIPT = """# Session about the test suite

Transcript of a Claude Code session, speaker labels v2.

## Turn 1: User (2026-12-01 10:00 UTC)

We will run the test suite on Postgres 16 for now.

## Turn 2: Assistant (2026-12-01 10:01 UTC)

Noted: the suite has 165 tests and takes about five minutes.

## Turn 3: User (2026-12-02 09:00 UTC)

> the suite has 165 tests

Change of plan: we use Postgres 17 instead. Keep the suite under three minutes.

## Turn 4: Assistant (2026-12-02 09:05 UTC)

The suite now has 172 tests. The pgvector extension was installed on 2026-11-28. The first benchmark ran on 2026-12-01.
"""

# What the fake extractor "finds": (kind, text, subjects, key, value, quote, occurred_on).
FINDINGS = [
    ("fact", "The test suite runs on Postgres 16.", ["test suite"], "database_engine", "Postgres 16", "run the test suite on Postgres 16", ""),
    ("state", "The suite has 165 tests.", ["test suite"], "test_count", "165", "the suite has 165 tests", ""),
    ("fact", "The suite uses Postgres 17.", ["Test Suite"], "database_engine", "Postgres 17", "we use Postgres 17 instead", ""),
    ("target", "The suite should run in under three minutes.", ["test suite"], "suite_runtime", "under three minutes", "Keep the suite under three minutes", ""),
    ("state", "The suite has 172 tests.", ["test suite"], "test_count", "172", "The suite now has 172 tests", ""),
    ("event", "The pgvector extension was installed on 2026-11-28.", ["pgvector"], "", "", "pgvector extension was installed on 2026-11-28", "2026-11-28"),
    ("event", "The first benchmark ran on 2026-12-01.", ["benchmark"], "", "", "The first benchmark ran on 2026-12-01", "2026-12-01"),
    ("fact", "Invented claim.", ["test suite"], "", "", "this sentence is nowhere in the source", ""),
]
PASSAGE = re.compile(r'<passage id="([^"]+)"[^>]*>\n(.*?)\n</passage>', re.S)


def responder(prompt: str) -> str:
    if prompt.startswith("You extract atomic statements"):
        window = prompt.split("WINDOW:", 1)[1]
        ps = PASSAGE.findall(window)
        out = []
        for kind, text, subs, key, value, quote, occ in FINDINGS:
            pid = next((i for i, t in ps if quote.lower() in t.lower()), ps[0][0] if ps else "")
            if quote == "the suite has 165 tests":
                # Also cite the user's quoted copy in turn 3: it must be refused as the user's words.
                pid3 = next((i for i, t in ps if t.startswith("> the suite")), None)
                if pid3:
                    out.append({"kind": "state", "text": "User says the suite has 165 tests.", "subjects": subs, "key": key, "value": value,
                                "polarity": "affirms", "passage": pid3, "quote": quote, "occurred_on": ""})
            if any(quote.lower() in t.lower() for _, t in ps) or quote.startswith("this sentence"):
                out.append({"kind": kind, "text": text, "subjects": subs, "key": key, "value": value, "polarity": "affirms",
                            "passage": pid, "quote": quote, "occurred_on": occ})
        return json.dumps({"statements": out})
    if prompt.startswith("You decide which property keys"):
        return '{"merges": []}'
    if prompt.startswith("You judge how pairs"):
        n = len(re.findall(r"^\d+\.$", prompt, re.M))
        return json.dumps({"verdicts": [{"number": i, "verdict": "unrelated", "reason": "different topics"} for i in range(1, n + 1)]})
    if prompt.startswith("You check claims"):
        n = len(re.findall(r"^\d+\. \(", prompt, re.M))
        return json.dumps({"verdicts": [{"number": i, "verdict": "changed", "reason": "one quantity"} for i in range(1, n + 1)]})
    raise AssertionError("unexpected prompt: " + prompt[:80])


class PipelineBase(unittest.TestCase):
    sealed_source = False

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.brain = Brain(t / "store", t / "cache")
        self.brain.init()
        r = self.brain.add_source(data=TRANSCRIPT.encode(), filename="s.md", title="Session about the test suite", origin_kind="conversation",
                                  actor=AGENT, sealed=self.sealed_source, capture={"speaker_labels": 2, "session_id": "s", "turns": 4})
        self.sid = r["source_id"]
        self.fake = FakeBackend(responder)

    def tearDown(self):
        self.tmp.cleanup()

    def extract(self):
        return pipeline.extract(self.brain.snapshot(), self.sid, self.fake)


class ExtractTests(PipelineBase):
    def test_extraction_verifies_quotes_and_computes_attribution(self):
        s = self.extract()
        rep = s["report"]
        self.assertEqual(rep["dropped_unmatched_quote"], 1)
        self.assertEqual(rep["dropped_quoted_not_own_words"], 1)
        by = {x["text"]: x for x in s["statements"]}
        p17 = by["The suite uses Postgres 17."]
        self.assertEqual((p17["speaker"], p17["turn"], p17["said_on"], p17["speaker_basis"]), ("User", 3, "2026-12-02 09:00", "turn_heading_v2"))
        self.assertEqual(p17["subjects"], ["test-suite"])
        self.assertTrue(all(x["verified"] for x in s["statements"]))
        self.assertEqual(by["The suite has 165 tests."]["speaker"], "Assistant")
        self.assertEqual(by["The pgvector extension was installed on 2026-11-28."]["occurred_on"], "2026-11-28")
        self.assertEqual(s["status"], "draft")
        self.assertRegex(s["run"], r"^r[0-9a-f]{10}$")

    def test_publish_derive_and_retrieve(self):
        receipt = storage.submit(self.brain, self.extract(), AGENT)
        self.assertIn(f"statements/{self.sid}/current.json", receipt["files"])
        change = self.brain.snapshot().read_json(f"changes/{receipt['op_id']}.json")
        self.assertNotIn("set", change["operations"][0])  # the change record keeps a stub
        self.assertEqual(change["operations"][0]["op"], "put_statement_set")

        d = pipeline.derive(self.brain.snapshot(), self.sid, self.fake)
        types = sorted(r["type"] for r in d["relations"])
        self.assertEqual(types, ["precedes", "supersedes", "supersedes"])
        self.assertTrue(all(r["audit"]["verdict"] == "changed" for r in d["relations"] if r["type"] == "supersedes"))
        storage.submit(self.brain, d, AGENT)
        snap = self.brain.snapshot()
        self.assertEqual(storage.current_run(snap, self.sid), d["run"])

        cur = retrieve.ask(snap, "current", "test suite")
        self.assertEqual(sorted(x["value"] for x in cur["current"] if x["key"] == "test_count"), ["172"])
        self.assertEqual(sorted(x["value"] for x in cur["replaced"]), ["165", "Postgres 16"])
        self.assertEqual([x["kind"] for x in cur["wanted_or_proposed"]], ["target"])
        self.assertTrue(all(c.startswith(self.sid + ":p") for x in cur["current"] for c in x["citations"]))
        rep = retrieve.ask(snap, "replaced", "Postgres 16")
        self.assertEqual(rep["replacements"][0]["replaced_by"][-1]["replacement"]["value"], "Postgres 17")

        md = render(storage.load_set(snap, self.sid))
        self.assertIn("[replaced] The suite has 165 tests.", md)
        self.assertNotIn("\u2014", md)

        mcp = Server(self.brain)
        names = {t["name"] for t in __import__("brain.mcp_server", fromlist=["TOOLS"]).TOOLS}
        self.assertTrue({"brain_statements_current", "brain_statements_replaced", "brain_statements_contradicts"} <= names)
        res = mcp.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "brain_statements_contradicts", "arguments": {"query": "test suite"}}})
        self.assertFalse(res["result"]["isError"])

    def test_writer_enforces_attribution_drafts_and_runs(self):
        s = self.extract()
        bad = json.loads(json.dumps(s))
        bad["statements"][0]["speaker"] = "Assistant"
        with self.assertRaises(ValidationFailed) as e:
            storage.submit(self.brain, bad, AGENT)
        self.assertIn("from the passage heading", str(e.exception))
        bad = json.loads(json.dumps(s))
        bad["status"] = "accepted"
        with self.assertRaises(ValidationFailed):
            storage.submit(self.brain, bad, AGENT)
        bad = json.loads(json.dumps(s))
        bad["statements"][0]["evidence"][0]["quote"] = "words that are not there at all"
        bad["statements"][0]["evidence"][0]["quote_sha256"] = __import__("brain.statements.model", fromlist=["x"]).quote_sha256("words that are not there at all")
        with self.assertRaises(ValidationFailed):
            storage.submit(self.brain, bad, AGENT)
        storage.submit(self.brain, s, AGENT)
        with self.assertRaises(ValidationFailed) as e:
            storage.submit(self.brain, s, AGENT, op_id="statements-again")
        self.assertIn("never rewritten", str(e.exception))

    def test_cross_source_relations_are_computed_at_query_time(self):
        storage.submit(self.brain, self.extract(), AGENT)
        later = TRANSCRIPT.replace("2026-12-0", "2026-12-1").replace("172 tests", "190 tests")
        r = self.brain.add_source(data=later.encode(), filename="s2.md", title="Later session", origin_kind="conversation",
                                  actor=AGENT, capture={"speaker_labels": 2})
        FINDINGS.append(("state", "The suite has 190 tests.", ["test suite"], "test_count", "190", "The suite now has 190 tests", ""))
        try:
            s2 = pipeline.extract(self.brain.snapshot(), r["source_id"], self.fake)
        finally:
            FINDINGS.pop()
        storage.submit(self.brain, s2, AGENT)
        view = retrieve.View(self.brain.snapshot())
        cross = [x for x in view.relations if x["scope"] == "cross_source" and x["type"] == "supersedes"]
        # The later session's first reading of test_count replaces the earlier session's last one.
        self.assertTrue(any(view.statements[x["source"]]["source_id"] == r["source_id"] and view.statements[x["target"]]["value"] == "172" for x in cross))
        cur = retrieve.current_about(view, "test_count")
        self.assertEqual([x["value"] for x in cur["current"]], ["190"])
        self.assertFalse(any(p.startswith("statements/") and "relations" in p for p in self.brain.snapshot().glob("statements/")))

    def test_cli_dry_run_writes_nothing(self):
        rev = self.brain.store.head()
        out = []
        import brain.statements.cli as c
        orig = c.get_backend
        c.get_backend = lambda *a, **k: self.fake
        try:
            args = type("A", (), {"action": "extract", "source_id": self.sid, "backend": None, "model": None, "dry_run": True, "out": None, "derive": True})()
            with redirect_stdout(io.StringIO()):
                st_cli.dispatch(args, self.brain, out.append)
        finally:
            c.get_backend = orig
        self.assertTrue(out[0]["dry_run"])
        self.assertGreater(out[0]["relations"], 0)
        self.assertEqual(self.brain.store.head(), rev)


class SealedTests(PipelineBase):
    sealed_source = True

    def test_sealed_statements_never_reach_plain_files_and_die_with_the_key(self):
        s = self.extract()
        with self.assertRaises(ValidationFailed):
            self.brain.save_draft({"op_id": "draft-st", "operations": [storage.operation(s)]}, AGENT)
        storage.submit(self.brain, s, AGENT)
        storage.submit(self.brain, pipeline.derive(self.brain.snapshot(), self.sid, self.fake), AGENT)
        snap = self.brain.snapshot()
        secrets = [x["text"] for x in s["statements"]] + [e["quote"] for x in s["statements"] for e in x["evidence"]] + ["Postgres 17", "test_count"]
        for path in snap.glob(""):
            data = snap.read(path)
            for text in secrets:
                self.assertNotIn(text.encode(), data, f"{text!r} leaked into {path}")
        self.assertIsNotNone(storage.load_set(snap, self.sid))
        cur = retrieve.ask(snap, "current", "test suite")
        self.assertTrue(cur["current"])
        self.brain.shred_source(self.sid, USER, "test erase", keys=sealed._MEMORY)
        snap = self.brain.snapshot()
        self.assertIsNone(storage.load_set(snap, self.sid))
        self.assertEqual(retrieve.ask(snap, "current", "test suite")["unreadable_sources"], [self.sid])


if __name__ == "__main__":
    unittest.main()
