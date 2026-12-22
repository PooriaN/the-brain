import random
import re
import unittest

import m3_helpers  # noqa: F401  puts the project on sys.path

from brain import quotes

PASSAGE = "Integration work for the client portal took six person-days in phase two.\nThis figure assumes the client supplies a stable API."


def m1_norm(s):
    return re.sub(r"\s+", " ", s).strip().lower()


class GradeTests(unittest.TestCase):
    def test_exact(self):
        r = quotes.grade("took six person-days", PASSAGE)
        self.assertEqual(r["grade"], "exact")
        self.assertEqual(r["matched"], "took six person-days")
        self.assertEqual(PASSAGE[r["span"][0]:r["span"][1]], "took six person-days")

    def test_normalised_case_whitespace(self):
        r = quotes.grade("TOOK  six\nperson-days", PASSAGE)
        self.assertEqual(r["grade"], "normalised")
        self.assertEqual(r["matched"], "took six person-days")

    def test_normalised_smart_quotes_and_dashes(self):
        text = "The client\u2019s API is \u201cstable\u201d \u2013 mostly."
        r = quotes.grade("the client's api is \"stable\" - mostly", text)
        self.assertEqual(r["grade"], "normalised")
        self.assertEqual(r["span"], [0, len(text) - 1])

    def test_normalised_punctuation(self):
        r = quotes.grade("portal took six person days", PASSAGE)
        self.assertEqual(r["grade"], "normalised")
        self.assertEqual(r["matched"], "portal took six person-days")

    def test_fuzzy_with_span(self):
        r = quotes.grade("integration work for the client portal took 6 person-days", PASSAGE)
        self.assertEqual(r["grade"], "fuzzy")
        self.assertGreaterEqual(r["score"], 0.85)
        self.assertTrue(r["matched"].startswith("Integration work"))
        self.assertIn("person-days", r["matched"])

    def test_none_reports_best_attempt(self):
        r = quotes.grade("the vendor refused to sign the contract", PASSAGE)
        self.assertEqual(r["grade"], "none")
        self.assertLess(r["score"], 0.85)
        self.assertIsNotNone(r["span"])

    def test_threshold_is_respected(self):
        q = "integration work for the client portal took 6 person-days"
        self.assertEqual(quotes.grade(q, PASSAGE, threshold=0.99)["grade"], "none")

    def test_empty_and_punctuation_only(self):
        self.assertEqual(quotes.grade("", PASSAGE)["grade"], "none")
        self.assertEqual(quotes.grade(" ... ", PASSAGE)["grade"], "none")

    def test_quote_longer_than_passage(self):
        r = quotes.grade("six person-days in phase two and then some more words", "six person-days in phase two")
        self.assertIn(r["grade"], ("fuzzy", "none"))
        self.assertEqual(r["span"], [0, len("six person-days in phase two")])

    def test_long_passage_is_bounded_but_finds_match(self):
        filler = " ".join(f"word{i}" for i in range(3000))
        text = filler + " the estimate assumes a stable api from the client " + filler
        r = quotes.grade("the estimate assumes a stabel API from the client", text)
        self.assertEqual(r["grade"], "fuzzy")
        self.assertIn("stable api", r["matched"])
        self.assertTrue(r.get("search_bounded"))

    def test_at_least(self):
        self.assertTrue(quotes.at_least({"grade": "exact"}, "normalised"))
        self.assertFalse(quotes.at_least({"grade": "fuzzy"}, "normalised"))

    def test_accepts_everything_the_m1_check_accepts(self):
        rng = random.Random(7)
        alphabet = "abcAB ,.;:-'\"\n\t\u2019\u201c\u2013xyz"
        checked = 0
        for _ in range(3000):
            text = "".join(rng.choice(alphabet) for _ in range(rng.randint(5, 40)))
            a = rng.randint(0, len(text) - 1)
            b = rng.randint(a + 1, len(text))
            q = text[a:b]
            q = "".join(ch.upper() if rng.random() < 0.3 else ch for ch in q)
            if rng.random() < 0.3:
                q = q.replace(" ", "  ")
            if not m1_norm(q) or m1_norm(q) not in m1_norm(text):
                continue
            checked += 1
            g = quotes.grade(q, text)["grade"]
            if re.search(r"[A-Za-z0-9]", q):
                self.assertIn(g, ("exact", "normalised"), (q, text))
        self.assertGreater(checked, 500)


if __name__ == "__main__":
    unittest.main()
