"""Statement layer, pure parts: identities, attribution, derivation, consolidation and audit."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from brain.statements import audit, consolidate, derive, model  # noqa: E402
from brain.statements.backend import BackendError, FakeBackend, parse_json  # noqa: E402


def st(sid, kind="state", key="", value="", turn=1, said="2026-12-01 10:00", subjects=("suite",), polarity="affirms",
       speaker="User", source="src-aaaaaaaaaaaa", occurred=None, passage=None, verified=True):
    pid = passage or f"{source}:p{(turn or 1) * 2}"
    return {"id": sid, "kind": kind, "text": f"{key} {value}", "subjects": list(subjects), "key": key, "value": value, "polarity": polarity,
            "speaker": speaker, "turn": turn, "said_on": said, "occurred_on": occurred, "order": (turn or 0) * 2, "source_id": source,
            "evidence": [{"passage": pid, "quote": "q", "grade": "exact", "quote_sha256": "x"}], "verified": verified}


class ModelTests(unittest.TestCase):
    def test_ids_are_deterministic_and_ignore_wording_and_key(self):
        a = model.statement_id("src-aaaaaaaaaaaa", "src-aaaaaaaaaaaa:p2", "The suite has 165 tests", "165", "affirms", "state")
        b = model.statement_id("src-aaaaaaaaaaaa", "src-aaaaaaaaaaaa:p2", "the  suite has 165 tests.", "165", "affirms", "state")
        self.assertEqual(a, b)
        self.assertRegex(a, model.STATEMENT_ID_RE)
        self.assertNotEqual(a, model.statement_id("src-aaaaaaaaaaaa", "src-aaaaaaaaaaaa:p2", "The suite has 165 tests", "172", "affirms", "state"))
        self.assertEqual(model.relation_id("contradicts", "a", "b"), model.relation_id("contradicts", "b", "a"))
        self.assertNotEqual(model.relation_id("supersedes", "a", "b"), model.relation_id("supersedes", "b", "a"))

    def test_attribution_comes_from_the_turn_heading(self):
        p = {"text": "x", "heading_path": ["S", "Turn 3: Agent message (2026-12-20 10:32 UTC)"]}
        att = model.attribution(p, {"origin": {"kind": "conversation"}, "capture": {"speaker_labels": 3}})
        self.assertEqual((att["speaker"], att["turn"], att["said_on"], att["speaker_basis"]), ("Agent message", 3, "2026-12-20 10:32", "turn_heading_v3"))
        old = model.attribution({"text": "x", "heading_path": ["S", "Turn 1: User (2026-10-01 09:00 UTC)"]}, {"origin": {"kind": "conversation"}})
        self.assertEqual(old["speaker_basis"], "turn_heading_v1")
        doc = model.attribution({"text": "x", "heading_path": ["Notes"]}, {"origin": {"kind": "user_supplied"}, "received": "2026-12-03T10:00:00Z"})
        self.assertEqual((doc["speaker"], doc["said_on"]), ("Document", "2026-12-03"))

    def test_users_own_words_excludes_quoted_lines(self):
        p = {"text": "> Option B is safer.\n\nGo for option A"}
        self.assertTrue(model.users_own_words(p, "Go for option A"))
        self.assertFalse(model.users_own_words(p, "Option B is safer"))

    def test_dates(self):
        self.assertEqual(str(model.parse_date("on 28 November 2026")), "2026-11-28")
        self.assertEqual(str(model.parse_date("March-10-2024")), "2024-03-10")
        self.assertIsNone(model.parse_date("soon"))

    def test_parse_json(self):
        self.assertEqual(parse_json('Here:\n```json\n{"a": 1}\n```'), {"a": 1})
        with self.assertRaises(BackendError):
            parse_json("no json")


class DeriveTests(unittest.TestCase):
    def test_revision_chain_restatement_and_same_turn_conflict(self):
        sts = [st("stm-000000000001", key="test_count", value="165", turn=1),
               st("stm-000000000002", key="test_count", value="165", turn=2),
               st("stm-000000000003", key="test_count", value="172", turn=3),
               st("stm-000000000004", key="test_count", value="180", turn=3, passage="src-aaaaaaaaaaaa:p7"),
               st("stm-000000000005", kind="target", key="test_count", value="200", turn=4)]
        rels, decided = derive.derive(sts)
        got = {(r["type"], r["source"][-1], r["target"][-1]) for r in rels}
        self.assertIn(("restates", "2", "1"), got)
        self.assertIn(("supersedes", "3", "1"), got)
        self.assertIn(("supersedes", "3", "2"), got)
        self.assertIn(("contradicts", "3", "4"), got)
        self.assertFalse(any("5" in (s, t) for _, s, t in got))  # a target never joins a revision chain
        self.assertTrue(all(r["basis"] == "derived" for r in rels))
        self.assertIn(frozenset(("stm-000000000003", "stm-000000000001")), decided)

    def test_going_back_to_an_earlier_value_is_a_revision(self):
        sts = [st("stm-00000000000a", key="cap", value="3000", turn=1), st("stm-00000000000b", key="cap", value="4800", turn=2),
               st("stm-00000000000c", key="cap", value="3000", turn=3)]
        got = {(r["type"], r["source"][-1], r["target"][-1]) for r in derive.derive(sts)[0]}
        self.assertEqual(got, {("supersedes", "b", "a"), ("supersedes", "c", "b")})

    def test_across_sources_dates_order_or_conflict(self):
        a = st("stm-0000000000a1", key="engine", value="sqlite", source="src-aaaaaaaaaaaa", said="2026-12-01 10:00")
        b = st("stm-0000000000b1", key="engine", value="postgres", source="src-bbbbbbbbbbbb", said="2026-12-20 10:00")
        c = st("stm-0000000000c1", key="engine", value="duckdb", source="src-cccccccccccc", said="2026-12-20 10:00")
        got = {(r["type"], r["source"], r["target"]) for r in derive.derive([a, b, c])[0]}
        self.assertIn(("supersedes", b["id"], a["id"]), got)
        self.assertTrue(any(t == "contradicts" and {s, g} == {b["id"], c["id"]} for t, s, g in got))

    def test_documents_have_no_time_order(self):
        a = st("stm-0000000000d1", key="budget", value="10", turn=None, said="2026-12-01", speaker="Document", passage="src-aaaaaaaaaaaa:p2")
        b = st("stm-0000000000d2", key="budget", value="12", turn=None, said="2026-12-01", speaker="Document", passage="src-aaaaaaaaaaaa:p5")
        self.assertEqual([r["type"] for r in derive.derive([a, b])[0]], ["contradicts"])

    def test_polarity_retraction_and_dispute(self):
        a = st("stm-0000000000e1", key="token_obtained", value="yes", turn=1, speaker="Assistant")
        b = st("stm-0000000000e2", key="token_obtained", value="", polarity="denies", turn=2, speaker="Assistant")
        c = st("stm-0000000000e3", key="token_obtained", value="", polarity="denies", turn=2, speaker="User")
        self.assertEqual(derive.derive([a, b])[0][0]["type"], "supersedes")
        self.assertEqual(derive.derive([a, c])[0][0]["type"], "contradicts")

    def test_event_order_by_date(self):
        e1 = st("stm-0000000000f1", kind="event", occurred="2026-11-28")
        e2 = st("stm-0000000000f2", kind="event", occurred="2026-12-01", turn=2)
        rels = derive.derive([e2, e1])[0]
        self.assertEqual((rels[0]["type"], rels[0]["source"], rels[0]["target"]), ("precedes", e1["id"], e2["id"]))
        self.assertIn("3 day(s)", rels[0]["reason"])


class ConsolidateTests(unittest.TestCase):
    def test_duplicates_merge_revisions_do_not(self):
        a = st("stm-000000000101", key="k", value="1")
        b = dict(st("stm-000000000102", key="k", value="1"), evidence=[{"passage": "src-aaaaaaaaaaaa:p3", "quote": "q2", "grade": "exact", "quote_sha256": "y"}])
        c = st("stm-000000000103", key="k", value="2")
        out, merges = consolidate.merge_duplicates([a, b, c])
        self.assertEqual(len(out), 2)
        self.assertEqual(len(out[0]["evidence"]), 2)
        self.assertEqual(merges, [{"kept": a["id"], "merged": b["id"]}])

    def test_key_merges_only_within_one_subject_and_offered_keys(self):
        sts = [st("stm-000000000201", key="daily_cap", value="3000", turn=1), st("stm-000000000202", key="rate_limit_per_day", value="4800", turn=2),
               st("stm-000000000203", key="other", value="1", subjects=("elsewhere",))]
        fake = FakeBackend(replies=['{"merges": [{"subject": "suite", "keys": ["daily_cap", "rate_limit_per_day"], "into": "daily_cap"},'
                                    ' {"subject": "suite", "keys": ["daily_cap", "other"], "into": "other"}]}'])
        out, applied = consolidate.reconcile_keys(sts, fake)
        self.assertEqual([s["key"] for s in out], ["daily_cap", "daily_cap", "other"])
        self.assertEqual(len(applied), 1)
        self.assertEqual(derive.derive(out)[0][0]["type"], "supersedes")


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.sts = [st("stm-000000000301", key="rate", value="9%", turn=1), st("stm-000000000302", key="rate", value="2%", turn=2),
                    st("stm-000000000303", key="peak", value="180ms", turn=1), st("stm-000000000304", key="peak", value="450ms", turn=2)]
        self.passages = {f"src-aaaaaaaaaaaa:p{n}": {"id": f"src-aaaaaaaaaaaa:p{n}", "ordinal": n, "text": "q text",
                                                    "heading_path": ["S", f"Turn {n // 2}: User (2026-12-01 10:00 UTC)"]} for n in (2, 4)}

    def test_structure_finds_loops_mutual_and_misdated(self):
        e1 = st("stm-000000000401", kind="event", occurred="2026-12-05")
        e2 = st("stm-000000000402", kind="event", occurred="2026-12-01")
        rels = [{"id": "rel-000000000001", "type": "supersedes", "source": "stm-000000000301", "target": "stm-000000000302", "basis": "derived", "reason": "r"},
                {"id": "rel-000000000002", "type": "supersedes", "source": "stm-000000000302", "target": "stm-000000000301", "basis": "derived", "reason": "r"},
                {"id": "rel-000000000003", "type": "precedes", "source": e1["id"], "target": e2["id"], "basis": "derived", "reason": "r"},
                {"id": "rel-000000000004", "type": "qualifies", "source": "stm-000000000301", "target": "stm-000000000301", "basis": "adjudicated", "reason": "r"}]
        rep = audit.structure(self.sts + [e1, e2], rels)
        self.assertEqual(rep["mutual"], [["rel-000000000001", "rel-000000000002"]])
        self.assertEqual(rep["misdated"], ["rel-000000000003"])
        self.assertEqual(rep["loops"], ["rel-000000000004"])

    def test_model_verdicts_turn_round_and_drop(self):
        rels = derive.derive(self.sts)[0]
        rate = next(r for r in rels if r["source"] == "stm-000000000302")
        peak = next(r for r in rels if r["source"] == "stm-000000000304")

        def answer(prompt):
            order = [line for line in prompt.splitlines() if line[:3] in ("1. ", "2. ")]
            verdicts = [{"number": n, "verdict": "reversed" if "rate" in line else "separate", "reason": "test"} for n, line in enumerate(order, 1)]
            return '{"verdicts": %s}' % __import__("json").dumps(verdicts)

        kept, rep = audit.apply(self.sts, rels, self.passages.get, lambda s: {"origin": {"kind": "conversation"}}, FakeBackend(answer))
        self.assertEqual(len(kept), 1)
        self.assertEqual((kept[0]["source"], kept[0]["target"]), (rate["target"], rate["source"]))
        self.assertEqual(kept[0]["audit"]["verdict"], "reversed")
        self.assertIn(peak["id"], [d["id"] for d in rep["dropped"]])

    def test_without_a_backend_nothing_is_dropped_but_marked_unchecked(self):
        rels = derive.derive(self.sts)[0]
        kept, rep = audit.apply(self.sts, rels, self.passages.get, lambda s: {}, None)
        self.assertEqual(len(kept), len(rels))
        self.assertTrue(all(r["audit"]["verdict"] == "unchecked" for r in kept))
        self.assertEqual(rep["unchecked"], len(rels))


if __name__ == "__main__":
    unittest.main()
