"""The Postgres engine (D-053) against a throwaway database on the Brain's own server.

Each run creates brain_test_<random> and drops it afterwards. Skipped cleanly when the
driver is missing or the server is down.
"""

import json
import os
import secrets
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from test_m1a import AGENT, USER, Base, rec  # noqa: E402
from test_m3_semantic import FakeBackend  # noqa: E402

from brain import engine, pg, sealed  # noqa: E402
from brain.index import Index, context, dependents  # noqa: E402

DB = f"brain_test_{secrets.token_hex(4)}"


def setUpModule():
    try:
        admin = pg.connect(timeout=1.0)
    except pg.Unavailable as e:
        raise unittest.SkipTest(f"Postgres engine not testable: {e}")
    admin.run(f"create database {DB}")
    admin.close()
    global _env
    _env = mock.patch.dict(os.environ, {"BRAIN_PG": f"{os.environ.get('BRAIN_PG', pg.DEFAULT_URL).rsplit('/', 1)[0]}/{DB}", "BRAIN_ENGINE": "auto"})
    _env.start()
    pg._shared.clear()


def tearDownModule():
    _env.stop()
    for con in pg._shared.values():
        con.close()
    pg._shared.clear()
    admin = pg.connect(timeout=1.0)
    admin.run(f"drop database if exists {DB} with (force)")
    admin.close()


class PgBase(Base):
    def setUp(self):
        super().setUp()
        self.eng = engine.select(self.brain)
        self.assertEqual(self.eng.name, "postgres")

    def tearDown(self):
        self.eng.con.run(f"drop schema if exists {self.eng.schema} cascade")
        super().tearDown()


class SearchTests(PgBase):
    def test_search_matches_the_sqlite_index(self):
        self.seed()
        other = self.brain.add_source(data=b"# Other\n\nPerson-day rates differ between vendors.\n", filename="other.md", actor=AGENT)
        res = self.eng.search("person-day", types=["passage"])
        self.assertEqual(res["engine"], "postgres")
        self.assertIn(f"{other['source_id']}:p2", [r["id"] for r in res["results"]])
        restricted = [r["id"] for r in self.eng.search("person-day", source_ids=[self.sid])["results"]]
        self.assertTrue(restricted and all(r.startswith(self.sid) for r in restricted))
        self.assertEqual(self.eng.search("six person days integration", types=["record"])["results"][0]["id"], "clm-portal-six-days")
        sqlite = Index(self.brain).search("stable API")["results"]
        pgres = self.eng.search("stable API")["results"]
        self.assertEqual(pgres[0]["id"], sqlite[0]["id"])
        self.assertEqual(set(pgres[0]) - {"warning"}, set(sqlite[0]) - {"warning"})
        self.assertIn("[", pgres[0]["snippet"])

    def test_stemming_and_accents(self):
        self.brain.add_source(data="# Café\n\nThe estimators were estimating résumé effort.\n".encode(), filename="c.md", actor=AGENT)
        self.assertTrue(self.eng.search("estimate resume")["results"])

    def test_sync_is_incremental_by_revision(self):
        self.seed()
        self.eng.search("integration")
        self.submit([{"op": "put_record", "record": rec("clm-zebra", statement="Zebra crossing analogy", evidence=[{"passage": f"{self.sid}:p2"}])}], "op-zebra")
        self.assertEqual(self.eng.search("zebra")["results"][0]["id"], "clm-zebra")
        last = json.loads(self.eng._meta()["last_sync"])
        self.assertEqual((last["upserted"], last["removed"]), (1, 0))
        self.assertEqual(self.eng._meta()["revision"], self.head())

    def test_superseded_sources_leave_results_but_still_resolve(self):
        new = self.brain.add_source(data=b"# Estimation notes v2\n\nIntegration took seven person-days.\n", filename="notes2.md",
                                    actor=AGENT, supersedes=self.sid)["source_id"]
        ids = [r["id"] for r in self.eng.search("integration person-days")["results"]]
        self.assertIn(f"{new}:p2", ids)
        self.assertFalse(any(i.startswith(self.sid) for i in ids))
        explicit = [r["id"] for r in self.eng.search("integration", source_ids=[self.sid])["results"]]
        self.assertTrue(explicit and explicit[0].startswith(self.sid))
        self.seed()  # records citing the superseded source still get their evidence
        ctx = self.eng.context("clm-portal-six-days")
        self.assertIn("six person-days", ctx["records"][0]["evidence"][0]["text"])

    def test_rebuild_from_the_store(self):
        self.seed()
        res = self.eng.rebuild()
        self.assertEqual(res["revision"], self.head())
        self.assertEqual(res["items"], res["upserted"])
        self.assertTrue(self.eng.search("stable API")["results"])


class GraphTests(PgBase):
    def test_context_and_dependents_match_the_store_path(self):
        self.seed()
        self.submit([{"op": "put_record", "record": rec("arg-portal", "argument", premises=["asm-stable-api"], conclusion="clm-portal-six-days",
                                                        inference="if the API is stable the estimate holds",
                                                        evidence=[{"passage": f"{self.sid}:p3"}])},
                     {"op": "put_record", "record": rec("clm-qualifier", statement="Only for the portal",
                                                        evidence=[{"passage": f"{self.sid}:p2"}],
                                                        relations=[{"type": "qualifies", "target": "clm-portal-six-days"}])}], "op-arg")
        for rid in ("clm-portal-six-days", "asm-stable-api", "arg-portal"):
            self.assertEqual(self.eng.context(rid), context(self.brain, rid))
            self.assertEqual(self.eng.dependents(rid), dependents(self.brain, rid))
        what_if = {"asm-stable-api": "rejected"}
        self.assertEqual(self.eng.context("clm-portal-six-days", 2, what_if), context(self.brain, "clm-portal-six-days", 2, what_if))
        self.assertEqual(self.eng.dependents("asm-stable-api"), ["arg-portal", "clm-portal-six-days"])
        with self.assertRaises(KeyError):
            self.eng.context("clm-missing")


class VectorTests(PgBase):
    def test_hybrid_search_with_pgvector(self):
        from brain import semantic

        backend = FakeBackend()
        n = len(semantic.collect_items(self.brain))
        first = self.eng.semantic_index(backend)
        self.assertEqual((first["embedded"], first["total"]), (n, n))
        again = self.eng.semantic_index(backend)
        self.assertEqual((again["embedded"], again["unchanged"]), (0, n))
        res = self.eng.semantic_search("customer workload", backend, limit=3)
        self.assertNotIn(f"{self.sid}:p2", [r["id"] for r in self.eng.search("customer workload")["results"]])
        top = res["results"][0]
        self.assertEqual(top["id"], f"{self.sid}:p2")
        self.assertIn("vector", top["ranks"])
        self.assertIn("person-days", top["snippet"])
        self.assertEqual(self.eng.vector_search(backend, "customer portal", 5, ["record"]), [])

    def test_new_revision_embeds_only_changes_and_drops_superseded(self):
        backend = FakeBackend()
        n = self.eng.semantic_index(backend)["total"]
        new = self.brain.add_source(data=b"# Notes v2\n\nA new paragraph about hosting.\n", filename="n2.md", actor=AGENT, supersedes=self.sid)["source_id"]
        up = self.eng.semantic_index(backend)
        self.assertEqual((up["embedded"], up["removed"], up["total"]), (2, n, 2))
        self.assertTrue(all(h["id"].startswith(new) for h in self.eng.vector_search(backend, "hosting", 5)))

    def test_none_backend_falls_back_to_full_text(self):
        from brain import semantic

        res = self.eng.semantic_search("stable API", semantic.get_backend("none"), limit=3)
        self.assertEqual(res["backend"], "none")
        self.assertIn("full-text only", res["notes"][0])
        self.assertEqual(res["results"][0]["id"], f"{self.sid}:p3")


class SealedTests(PgBase):
    def setUp(self):
        super().setUp()
        self.keys = sealed.default_keys()  # memory keystore in tests
        self.sealed_sid = self.brain.add_source(data=b"# Private\n\nThe walrus budget is confidential.\n", filename="p.md",
                                                actor=AGENT, sealed=True)["source_id"]

    def rows(self, sid):
        return self.eng.con.run(f"select count(*) from {self.eng.schema}.items where source_id = :s", s=sid)[0][0]

    def test_unavailable_key_is_skipped_then_picked_up(self):
        key = self.keys.get(self.sealed_sid)
        self.keys.destroy(self.sealed_sid)
        try:
            self.assertEqual(self.eng.search("walrus")["results"], [])
            self.assertEqual(self.eng.status()["skipped_sealed"], [self.sealed_sid])
        finally:
            self.keys.put(self.sealed_sid, key)
        engine._sealed_checked.clear()
        self.assertTrue(self.eng.search("walrus")["results"][0]["id"].startswith(self.sealed_sid))

    def test_shred_deletes_the_rows(self):
        self.assertTrue(self.eng.search("walrus")["results"])
        res = self.brain.shred_source(self.sealed_sid, USER, "test")
        self.assertTrue(res["search_engine_purge"]["purged"])
        self.assertEqual(self.rows(self.sealed_sid), 0)
        self.assertEqual(self.eng.search("walrus")["results"], [])

    def test_shred_while_down_is_queued_and_applied_on_reconnect(self):
        self.eng.search("walrus")
        with mock.patch.dict(os.environ, {"BRAIN_PG": "postgresql://brain@localhost:1/nowhere"}):
            res = self.brain.shred_source(self.sealed_sid, USER, "test")
        self.assertEqual(res["search_engine_purge"]["queued"], [self.sealed_sid])
        self.assertEqual(self.rows(self.sealed_sid), 1 + 1)  # still there until the next connection
        engine.select(self.brain)
        self.assertEqual(self.rows(self.sealed_sid), 0)
        self.assertFalse((self.brain.cache_path / engine.PENDING).exists())


class SelectionTests(Base):
    def test_modes(self):
        with mock.patch.dict(os.environ, {"BRAIN_ENGINE": "sqlite"}):
            self.assertEqual(engine.select(self.brain).name, "sqlite")
        with mock.patch.dict(os.environ, {"BRAIN_ENGINE": "auto", "BRAIN_PG": "postgresql://brain@localhost:1/nowhere"}):
            pg._shared.clear()
            eng = engine.select(self.brain)
            self.assertEqual(eng.name, "sqlite")
            res = eng.search("stable API")
            self.assertEqual(res["engine"], "sqlite")
            self.assertIn("SQLite", res["engine_notes"][0])
        with mock.patch.dict(os.environ, {"BRAIN_ENGINE": "postgres", "BRAIN_PG": "postgresql://brain@localhost:1/nowhere"}):
            with self.assertRaises(pg.Unavailable):
                engine.select(self.brain)
        pg._shared.clear()


if __name__ == "__main__":
    unittest.main()
