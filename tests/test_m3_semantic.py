import hashlib
import re
import unittest
from unittest import mock
from array import array

import m3_helpers as h

from brain import extras, semantic
from brain.ingest import versions

SYNONYMS = {"effort": "person", "workload": "person", "interface": "api", "customer": "client"}


class FakeBackend(semantic.EmbeddingBackend):
    """Deterministic bag of words with a small synonym table standing in for meaning."""

    name = "fake"

    def __init__(self, model="bow-64"):
        self.model = model
        self.calls = []

    def embed(self, texts):
        self.calls.append(list(texts))
        out = []
        for t in texts:
            v = [0.0] * 64
            for w in re.findall(r"[a-z]+", t.lower()):
                w = SYNONYMS.get(w, w)
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1.0
            out.append(v)
        return out


class VectorTests(unittest.TestCase, h.TempBrain):
    def setUp(self):
        self.make_brain()
        self.sid = self.brain.add_source(data=h.NOTE, filename="notes.md", title="Estimation notes", actor=h.AGENT)["source_id"]
        self.backend = FakeBackend()
        self.vi = semantic.VectorIndex(self.brain, self.backend)

    def tearDown(self):
        self.drop_brain()

    def test_cache_lives_under_cache_path_per_model(self):
        self.assertEqual(self.vi.path.parent, self.brain.cache_path)
        other = semantic.VectorIndex(self.brain, FakeBackend("bow-other"))
        self.assertNotEqual(self.vi.path, other.path)

    def test_incremental_update(self):
        first = self.vi.update()
        self.assertEqual(first["embedded"], 3)
        self.assertEqual(first["total"], 3)
        again = self.vi.update()
        self.assertEqual((again["embedded"], again["unchanged"]), (0, 3))
        self.brain.add_source(data=b"# Other\n\nA new paragraph about hosting.\n", filename="o.md", actor=h.AGENT)
        third = self.vi.update()
        self.assertEqual((third["embedded"], third["removed"]), (2, 0))
        self.assertEqual(self.backend.calls[-1], ["Other", "Other\nA new paragraph about hosting."])
        full = self.vi.update(rebuild=True)
        self.assertEqual(full["embedded"], 5)

    def test_reextraction_swaps_vectors_to_current_extraction(self):
        from test_m3_versions import MarkdownLines  # noqa: F401  registers the test adapter

        self.vi.update()
        res = versions.reextract(self.brain, self.sid, "markdown-lines-test", actor=h.AGENT)
        up = self.vi.update()
        self.assertEqual(up["removed"], 3)
        hits = self.vi.search("six person-days", 1, ["passage"])
        self.assertTrue(hits[0]["id"].startswith(f"{self.sid}:{res['key']}:"))

    def test_float32_blob_and_cosine(self):
        self.vi.update()
        hits = self.vi.search("effort for the customer portal integration", 3)
        self.assertEqual(hits[0]["id"], f"{self.sid}:p2")
        self.assertLessEqual(hits[0]["similarity"], 1.0)
        a = array("f", [3, 4])
        self.assertAlmostEqual(semantic._dot(semantic._unit(a), semantic._unit(a)), 1.0, places=5)

    def test_rrf(self):
        fused = semantic.rrf({"fts": ["a", "b", "c"], "vector": ["c", "a"]}, k=60)
        self.assertEqual([f[0] for f in fused], ["a", "c", "b"])
        self.assertEqual(fused[0][2], {"fts": 1, "vector": 2})

    def test_hybrid_finds_what_full_text_misses(self):
        q = "customer workload"
        from brain.index import Index

        fts_ids = [r["id"] for r in Index(self.brain).search(q)["results"]]
        self.assertNotIn(f"{self.sid}:p2", fts_ids)
        res = semantic.hybrid_search(self.brain, q, self.backend, limit=3)
        self.assertEqual(res["backend"], "fake:bow-64")
        top = res["results"][0]
        self.assertEqual(top["id"], f"{self.sid}:p2")
        self.assertIn("vector", top["ranks"])
        self.assertIn("person-days", top["snippet"])

    def test_none_backend_falls_back_to_full_text(self):
        res = semantic.hybrid_search(self.brain, "stable API", semantic.get_backend("none"), limit=3)
        self.assertEqual(res["backend"], "none")
        self.assertIn("full-text only", res["notes"][0])
        self.assertEqual(res["results"][0]["id"], f"{self.sid}:p3")
        with self.assertRaises(extras.NotInstalled):
            semantic.VectorIndex(self.brain, semantic.get_backend("none")).update()

    @mock.patch.object(semantic.OllamaBackend, "available", lambda self: (False, "not contacted in tests"))
    def test_optional_backends_report_not_installed(self):
        status = {s["backend"]: s for s in semantic.backends_status() if s["backend"] != "ollama"}
        self.assertFalse(status["none"]["available"])
        for name in ("fastembed", "sentence-transformers"):
            self.assertFalse(status[name]["available"], name)
            self.assertIn("not installed", status[name]["detail"])
        with self.assertRaises(KeyError):
            semantic.get_backend("nope")


if __name__ == "__main__":
    unittest.main()
