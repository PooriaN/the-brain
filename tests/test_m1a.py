import hashlib
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from brain import site as site_mod  # noqa: E402
from brain.index import Index, context, dependents  # noqa: E402
from brain.mcp_server import Server  # noqa: E402
from brain.service import Brain, Conflict, ValidationFailed  # noqa: E402
from brain.store import OutOfBandEdit, StaleRevision  # noqa: E402

DOCX = ROOT / "docs" / "sources" / "Alan_Watts_Brain_Research.docx"
DOCX_SHA = "806efd445f91f72b9f049a35a592427b544372100bcd97d9001d038b8d570d49"

NOTE = textwrap.dedent(
    """\
    # Estimation notes

    Integration work for the client portal took six person-days in phase two.

    This figure assumes the client supplies a stable API before the phase starts.

    ## Definitions

    A person-day is one person working one standard day; it is an effort unit, not elapsed time.
    """
).encode()

os.environ.setdefault("BRAIN_KEYSTORE", "memory")  # never touch the real Keychain in tests
os.environ.setdefault("BRAIN_ENGINE", "sqlite")  # the Postgres engine has its own tests on a throwaway database

AGENT = {"kind": "agent", "name": "test"}
USER = {"kind": "user", "name": "tester"}


def rec(rid, kind="claim", status="draft", **kw):
    base = {
        "id": rid,
        "kind": kind,
        "status": status,
        "attribution": "source_states",
        "scope": "client portal proposal, phase two",
        "rationale": {"status": "missing"},
        "qualifications": [],
        "evidence": [],
        "relations": [],
    }
    if kind in ("claim", "assumption"):
        base["statement"] = kw.pop("statement", "A statement")
    base.update(kw)
    return base


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.brain = Brain(t / "store", t / "cache")
        self.brain.init()
        r = self.brain.add_source(data=NOTE, filename="notes.md", title="Estimation notes", actor=AGENT)
        self.sid = r["source_id"]

    def tearDown(self):
        self.tmp.cleanup()

    def head(self):
        return self.brain.store.head()

    def submit(self, ops, op_id, actor=AGENT, base=None):
        return self.brain.submit_change(
            {"op_id": op_id, "base_revision": base or self.head(), "summary": op_id, "operations": ops}, actor
        )

    def seed(self):
        p = lambda n: f"{self.sid}:p{n}"  # noqa: E731
        self.submit(
            [
                {"op": "put_record", "record": rec("asm-stable-api", "assumption", statement="The client supplies a stable API before phase two.",
                                                   evidence=[{"passage": p(3), "quote": "client supplies a stable API"}])},
                {"op": "put_record", "record": rec("def-person-day", "definition", term="person-day", meaning="one person working one standard day",
                                                   evidence=[{"passage": p(5)}])},
                {"op": "put_record", "record": rec("clm-portal-six-days", statement="Integration took six person-days in phase two.",
                                                   evidence=[{"passage": p(2), "quote": "six person-days"}],
                                                   relations=[{"type": "assumes", "target": "asm-stable-api"}, {"type": "uses_definition", "target": "def-person-day"}])},
            ],
            "seed-1",
        )


class SourceTests(Base):
    @unittest.skipUnless(DOCX.exists(), "needs the private sample document docs/sources/Alan_Watts_Brain_Research.docx")
    def test_docx_hash_preserved_and_passages_resolve(self):
        r = self.brain.add_source(path=str(DOCX), actor=AGENT)
        self.assertEqual(r["sha256"], DOCX_SHA)
        snap = self.brain.snapshot()
        meta = snap.read_json(f"sources/{r['source_id']}/source.json")
        self.assertEqual(hashlib.sha256(snap.read(meta["original"])).hexdigest(), DOCX_SHA)
        self.assertGreater(r["passages"], 50)
        p = self.brain.get(f"{r['source_id']}:p1")
        self.assertEqual(p["type"], "passage")
        self.assertTrue(p["text"])
        # honest coverage: header/footer present in this docx, so partial
        self.assertEqual(r["coverage"], "partial")

    def test_duplicate_source_is_idempotent(self):
        before = self.head()
        r = self.brain.add_source(data=NOTE, filename="again.md", actor=AGENT)
        self.assertTrue(r["duplicate"])
        self.assertEqual(self.head(), before)

    def test_unsupported_type_preserved_with_no_coverage(self):
        r = self.brain.add_source(data=b"\x00\x01binary", filename="x.bin", actor=AGENT)
        self.assertEqual(r["coverage"], "none")
        self.assertEqual(r["passages"], 0)


class GovernanceTests(Base):
    def test_valid_change_publishes_atomically_with_receipt(self):
        self.seed()
        snap = self.brain.snapshot()
        self.assertTrue(snap.has("records/clm-portal-six-days.json"))
        ch = snap.read_json("changes/seed-1.json")
        self.assertEqual(ch["authority"]["generation"], 1)
        self.assertIn("records/clm-portal-six-days.json", ch["files"])
        msg = self.brain.store.git("log", "-1", "--format=%B").decode()
        self.assertIn("Brain-Op: seed-1", msg)
        self.assertIn("Brain-Authority: laptop-local/1", msg)

    def test_duplicate_op_id_returns_same_receipt(self):
        self.seed()
        rev = self.head()
        ops = [{"op": "put_record", "record": rec("clm-x", statement="x", evidence=[{"passage": f"{self.sid}:p2"}])}]
        r1 = self.submit(ops, "op-dup")
        r2 = self.brain.submit_change({"op_id": "op-dup", "base_revision": rev, "summary": "op-dup", "operations": ops}, AGENT)
        self.assertTrue(r2["duplicate"])
        self.assertEqual(r1["revision"], r2["revision"])
        with self.assertRaises(Conflict):
            self.submit([{"op": "put_record", "record": rec("clm-y", statement="y", evidence=[{"passage": f"{self.sid}:p2"}])}], "op-dup")

    def test_conflicting_stale_writes_cannot_both_publish(self):
        base = self.head()
        self.submit([{"op": "put_record", "record": rec("clm-a", statement="a", evidence=[{"passage": f"{self.sid}:p2"}])}], "op-a", base=base)
        with self.assertRaises(StaleRevision):
            self.submit([{"op": "put_record", "record": rec("clm-a", statement="b", evidence=[{"passage": f"{self.sid}:p2"}])}], "op-b", base=base)
        self.assertEqual(self.brain.get("clm-a")["statement"], "a")

    def test_validation_rejects_bad_evidence_and_implicit_rationale(self):
        bad = rec("clm-bad", statement="s", evidence=[{"passage": f"{self.sid}:p2", "quote": "nine person-days"}])
        bad.pop("rationale")
        with self.assertRaises(ValidationFailed) as cm:
            self.submit([{"op": "put_record", "record": bad}], "op-bad")
        msg = " ".join(cm.exception.errors)
        self.assertIn("quote does not appear", msg)
        self.assertIn("rationale.status", msg)
        with self.assertRaises(ValidationFailed):
            self.submit([{"op": "put_record", "record": rec("clm-ghost", statement="s", evidence=[{"passage": f"{self.sid}:p999"}])}], "op-ghost")
        with self.assertRaises(ValidationFailed):
            self.submit([{"op": "put_record", "record": rec("clm-rel", statement="s", evidence=[{"passage": f"{self.sid}:p2"}], relations=[{"type": "assumes", "target": "asm-nope"}])}], "op-rel")

    def test_agent_cannot_accept_but_user_review_can(self):
        self.seed()
        with self.assertRaises(ValidationFailed):
            self.submit([{"op": "set_status", "id": "clm-portal-six-days", "status": "accepted"}], "op-self-approve")
        with self.assertRaises(ValidationFailed):
            self.submit([{"op": "put_record", "record": rec("clm-z", status="accepted", statement="z", evidence=[{"passage": f"{self.sid}:p2"}])}], "op-z")
        r = self.brain.review("clm-portal-six-days", "accept", "Checked against the workbook.", "tester")
        self.assertFalse(r["duplicate"])
        got = self.brain.get("clm-portal-six-days")
        self.assertEqual(got["status"], "accepted")
        self.assertEqual(got["reviews"][-1]["by"], "tester")

    def test_agent_correction_of_accepted_record_reopens_review(self):
        self.seed()
        self.brain.review("clm-portal-six-days", "accept", "ok", "tester")
        corrected = rec("clm-portal-six-days", statement="Integration took six person-days in phase two, excluding testing.",
                        evidence=[{"passage": f"{self.sid}:p2"}],
                        relations=[{"type": "assumes", "target": "asm-stable-api"}])
        r = self.submit([{"op": "put_record", "record": corrected}], "op-correct")
        self.assertTrue(any("held as a proposal" in w for w in r["warnings"]))
        got = self.brain.get("clm-portal-six-days")
        # the accepted content stays in force; the correction waits beside it
        self.assertEqual(got["status"], "accepted")
        self.assertEqual(got["statement"], "Integration took six person-days in phase two.")
        self.assertEqual(got["pending_change"]["changed_fields"], ["evidence", "relations", "statement"])
        self.assertEqual(got["approval_check"]["state"], "valid")
        self.assertIn("clm-portal-six-days", self.brain.status()["needs_review"])
        self.brain.review("clm-portal-six-days", "accept", "Correction confirmed.", "tester")
        got = self.brain.get("clm-portal-six-days")
        self.assertEqual(got["status"], "accepted")
        self.assertIn("excluding testing", got["statement"])
        self.assertNotIn("pending_change", got)
        self.assertEqual(got["approval_check"]["state"], "valid")

    def test_rejecting_a_proposed_change_keeps_the_accepted_content(self):
        self.seed()
        self.brain.review("clm-portal-six-days", "accept", "ok", "tester")
        wrong = rec("clm-portal-six-days", statement="Integration took sixty person-days.", evidence=[{"passage": f"{self.sid}:p2"}])
        self.submit([{"op": "put_record", "record": wrong}], "op-wrong")
        self.brain.review("clm-portal-six-days", "reject", "No, it was six.", "tester")
        got = self.brain.get("clm-portal-six-days")
        self.assertEqual(got["status"], "accepted")
        self.assertEqual(got["statement"], "Integration took six person-days in phase two.")
        self.assertNotIn("pending_change", got)
        self.assertEqual(got["reviews"][-1]["status"], "rejected_change")
        self.assertEqual(got["approval_check"]["state"], "valid")
        self.assertNotIn("clm-portal-six-days", self.brain.status()["needs_review"])

    def test_out_of_band_edit_blocks_writes(self):
        self.seed()
        target = self.brain.store.root / "records" / "clm-portal-six-days.json"
        target.write_text(target.read_text().replace("six", "sixty"))
        v = self.brain.store.verify()
        self.assertFalse(v["clean"])
        with self.assertRaises(OutOfBandEdit):
            self.submit([{"op": "put_record", "record": rec("clm-q", statement="q", evidence=[{"passage": f"{self.sid}:p2"}])}], "op-q")
        # readers use committed objects, so the tampered file never reaches them
        self.assertIn("six person-days", self.brain.get("clm-portal-six-days")["statement"])

    def test_os_and_obsidian_files_are_not_out_of_band_edits(self):
        self.seed()
        root = self.brain.store.root
        (root / ".DS_Store").write_bytes(b"x")
        (root / ".obsidian").mkdir()
        (root / ".obsidian" / "app.json").write_text("{}")
        self.assertTrue(self.brain.store.verify()["clean"])
        self.submit([{"op": "put_record", "record": rec("clm-ok", statement="ok", evidence=[{"passage": f"{self.sid}:p2"}])}], "op-ok")
        # an untracked file inside canonical folders is still detected
        (root / "records" / "clm-sneaky.json").write_text("{}")
        self.assertFalse(self.brain.store.verify()["clean"])

    def test_feedback_is_recorded_with_observed_revision(self):
        self.seed()
        rev = self.head()
        r = self.brain.add_feedback("This answer ignored the newer decision.", ["clm-portal-six-days"], USER)
        item = self.brain.snapshot().read_json(f"feedback/{r['feedback_id']}.json")
        self.assertEqual(item["revision_observed"], rev)
        self.assertEqual(item["state"], "reported")
        self.assertEqual(item["targets"], ["clm-portal-six-days"])

    def test_article_citations_must_resolve(self):
        self.seed()
        with self.assertRaises(ValidationFailed):
            self.submit([{"op": "put_article", "article": {"id": "art-x", "title": "X", "status": "draft", "body": f"See [[{self.sid}:p77]]."}}], "op-art-bad")
        self.submit([{"op": "put_article", "article": {"id": "art-x", "title": "X", "status": "draft", "body": f"Six days [[{self.sid}:p2]] per [[clm-portal-six-days]]."}}], "op-art")
        self.assertEqual(self.brain.get("art-x")["title"], "X")


class CrashTests(Base):
    """Real process death at each publish stage; the store must show the old or new complete revision."""

    def crash_child(self, stage: str):
        code = textwrap.dedent(
            f"""
            import sys; sys.path.insert(0, {str(ROOT)!r})
            from brain.service import Brain
            b = Brain({str(self.brain.store.root)!r}, {str(self.brain.cache_path)!r})
            b.submit_change({{"op_id": "op-crash", "base_revision": b.store.head(), "summary": "crash",
              "operations": [{{"op": "put_record", "record": {json.dumps(rec("clm-crash", statement="c", evidence=[{"passage": f"{self.sid}:p2"}]))} }}]}},
              {{"kind": "agent", "name": "crash"}})
            print("completed")
            """
        )
        env = {**os.environ, "BRAIN_CRASH_AT": stage}
        return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)

    def check(self, stage: str, expect_published: bool):
        before = self.head()
        proc = self.crash_child(stage)
        self.assertEqual(proc.returncode, 91, proc.stderr)
        self.assertNotIn("completed", proc.stdout)
        v = self.brain.store.verify()  # recovery runs here
        self.assertTrue(v["clean"], v)
        snap = self.brain.snapshot()
        has_record = snap.has("records/clm-crash.json")
        has_receipt = snap.has("changes/op-crash.json")
        self.assertEqual(has_record, has_receipt, "content and receipt must publish together")
        self.assertEqual(has_record, expect_published)
        self.assertEqual(snap.rev != before, expect_published)
        # working tree matches the committed revision after recovery
        self.assertEqual((self.brain.store.root / "records" / "clm-crash.json").exists(), expect_published)
        # store remains usable: the same op either replays or publishes
        r = self.brain.submit_change(
            {"op_id": "op-crash", "base_revision": self.head(), "summary": "crash",
             "operations": [{"op": "put_record", "record": rec("clm-crash", statement="c", evidence=[{"passage": f"{self.sid}:p2"}])}]},
            {"kind": "agent", "name": "crash"},
        )
        self.assertEqual(r["duplicate"], expect_published)

    def test_crash_before_ref_update_keeps_old_revision(self):
        self.check("before_ref", False)

    def test_crash_after_marker_keeps_old_revision(self):
        self.check("after_marker", False)

    def test_crash_after_ref_update_completes_new_revision(self):
        self.check("after_ref", True)


class RetrievalTests(Base):
    def test_search_and_source_restriction(self):
        self.seed()
        other = self.brain.add_source(data=b"# Other\n\nPerson-day rates differ between vendors.\n", filename="other.md", actor=AGENT)
        idx = Index(self.brain)
        allres = [r["id"] for r in idx.search("person-day", types=["passage"])["results"]]
        self.assertIn(f"{other['source_id']}:p2", allres)
        restricted = [r["id"] for r in idx.search("person-day", source_ids=[self.sid])["results"]]
        self.assertTrue(restricted)
        self.assertTrue(all(r.startswith(self.sid) for r in restricted))
        recs = [r["id"] for r in idx.search("six person days integration", types=["record"])["results"]]
        self.assertEqual(recs[0], "clm-portal-six-days")

    def test_index_rebuilds_when_revision_moves(self):
        self.seed()
        idx = Index(self.brain)
        idx.search("integration")
        self.submit([{"op": "put_record", "record": rec("clm-zebra", statement="Zebra crossing analogy", evidence=[{"passage": f"{self.sid}:p2"}])}], "op-zebra")
        self.assertEqual(idx.search("zebra")["results"][0]["id"], "clm-zebra")

    def test_context_includes_basis_and_gaps(self):
        self.seed()
        ctx = context(self.brain, "clm-portal-six-days")
        ids = {r["id"] for r in ctx["records"]}
        self.assertEqual(ids, {"clm-portal-six-days", "asm-stable-api", "def-person-day"})
        self.assertTrue(any(g.startswith("clm-portal-six-days: rationale not recorded") for g in ctx["gaps"]))
        self.assertTrue(ctx["basis_ok"])
        self.assertEqual(dependents(self.brain, "asm-stable-api"), ["clm-portal-six-days"])

    def test_f015_rejected_assumption_flags_dependent_conclusion(self):
        self.seed()
        hypo = context(self.brain, "clm-portal-six-days", status_overrides={"asm-stable-api": "rejected"})
        self.assertFalse(hypo["basis_ok"])
        self.brain.review("asm-stable-api", "reject", "API was not stable", "tester")
        real = context(self.brain, "clm-portal-six-days")
        self.assertFalse(real["basis_ok"])
        self.assertTrue(any("BASIS CHANGED: asm-stable-api" in w for w in real["warnings"]))

    def test_assistant_generated_evidence_is_flagged(self):
        gen = self.brain.add_source(data=b"# Synthesis\n\nThe Brain should preserve arguments.\n", filename="syn.md", origin_kind="assistant_generated", actor=AGENT)
        self.submit([{"op": "put_record", "record": rec("clm-gen", statement="Preserve arguments", evidence=[{"passage": f"{gen['source_id']}:p2"}])}], "op-gen")
        ctx = context(self.brain, "clm-gen")
        self.assertTrue(any("cannot corroborate itself" in g for g in ctx["gaps"]))


class SiteTests(Base):
    def test_site_links_and_anchors_resolve(self):
        self.seed()
        self.submit([{"op": "put_article", "article": {"id": "art-x", "title": "X", "status": "draft", "body": f"## Point\n\nSix days [[{self.sid}:p2]] per [[clm-portal-six-days]]."}}], "op-art")
        out = Path(self.tmp.name) / "site"
        res = site_mod.build(self.brain, out)
        self.assertEqual(res["link_problems"], [])
        art = (out / "articles" / "art-x.html").read_text()
        self.assertIn(f"../sources/{self.sid}.html#p2", art)
        src = (out / "sources" / f"{self.sid}.html").read_text()
        self.assertIn('id="p2"', src)
        self.assertIn("clm-portal-six-days", src)  # backlink from passage
        self.assertTrue((out / "originals" / f"{self.sid}.md").exists())


class McpTests(Base):
    def test_stdio_handshake_and_tool_call(self):
        self.seed()
        env = {**os.environ, "BRAIN_STORE": str(self.brain.store.root), "BRAIN_CACHE": str(self.brain.cache_path)}
        msgs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "brain_search", "arguments": {"query": "person-day", "types": ["record"]}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "brain_submit_change", "arguments": {"change": {"op_id": "op-mcp", "base_revision": "0" * 40, "summary": "s", "operations": [{"op": "set_status", "id": "clm-portal-six-days", "status": "accepted"}]}}}},
        ]
        proc = subprocess.run([sys.executable, "-m", "brain.mcp_server"], input="\n".join(json.dumps(m) for m in msgs) + "\n",
                              capture_output=True, text=True, cwd=ROOT, env=env, timeout=60)
        lines = [json.loads(l) for l in proc.stdout.splitlines()]
        self.assertEqual([l["id"] for l in lines], [1, 2, 3, 4])  # no reply to the notification
        self.assertEqual(lines[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertIn("brain_context", [t["name"] for t in lines[1]["result"]["tools"]])
        found = json.loads(lines[2]["result"]["content"][0]["text"])
        self.assertIn("def-person-day", [r["id"] for r in found["results"]])
        self.assertTrue(lines[3]["result"]["isError"])  # stale base and agent self-approval are refused

    def test_mcp_cannot_self_approve(self):
        self.seed()
        s = Server(self.brain)
        resp = s.handle({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "brain_submit_change", "arguments": {"change": {
            "op_id": "op-self", "base_revision": self.head(), "summary": "s", "operations": [{"op": "set_status", "id": "clm-portal-six-days", "status": "accepted"}]}}}})
        self.assertTrue(resp["result"]["isError"])
        self.assertIn("only a user review", resp["result"]["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
