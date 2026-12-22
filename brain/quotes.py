"""Graded quote matching: how faithfully does a quote appear in a passage?

Grades, strongest first:
- exact: the quote occurs character for character.
- normalised: it occurs after normalising Unicode (NFKC), case, whitespace, punctuation,
  smart quotes and dashes. Accepts everything the M1 check accepts (whitespace collapse
  plus lower case), so wiring this in cannot reject a citation that passes today.
- fuzzy: the best matching span scores at least the threshold (difflib ratio).
- none: nothing scores high enough; the best span and score are still reported.

Spans are character offsets into the original passage text. Pure functions, no I/O.
"""

from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

GRADES = ("exact", "normalised", "fuzzy", "none")
DEFAULT_THRESHOLD = 0.85
# Written as escapes so no typographic dash or quote character sits in the source.
_TRANSLATE = {
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'", "\u2032": "'", "\u00b4": "'", "\u0060": "'",
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u201f": '"', "\u2033": '"', "\u00ab": '"', "\u00bb": '"',
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2015": "-", "\u2212": "-",
    "\u00a0": " ", "\u2007": " ", "\u202f": " ", "\u200b": "",
}
_MAX_COMPARISONS = 20000


def normalise(s: str) -> tuple[str, list[int]]:
    """Return the normalised string and, per output character, its index in s."""
    out: list[str] = []
    idx: list[int] = []
    for i, ch in enumerate(s):
        t = unicodedata.normalize("NFKC", _TRANSLATE.get(ch, ch)).casefold()
        for c in t:
            if c.isspace() or unicodedata.category(c).startswith("P"):
                if out and out[-1] != " ":
                    out.append(" ")
                    idx.append(i)
            else:
                out.append(c)
                idx.append(i)
    if out and out[-1] == " ":
        out.pop()
        idx.pop()
    return "".join(out), idx


def _result(grade: str, score: float, text: str, span: tuple[int, int] | None, threshold: float, **extra) -> dict:
    return {
        "grade": grade,
        "score": round(score, 4),
        "span": list(span) if span else None,
        "matched": text[span[0]:span[1]] if span else None,
        "threshold": threshold,
        **extra,
    }


def grade(quote: str, text: str, threshold: float = DEFAULT_THRESHOLD) -> dict:
    """Grade how well quote appears in text."""
    if not quote or not quote.strip():
        return _result("none", 0.0, text, None, threshold, reason="empty quote")
    i = text.find(quote)
    if i >= 0:
        return _result("exact", 1.0, text, (i, i + len(quote)), threshold)
    nq, _ = normalise(quote)
    nt, mt = normalise(text)
    if not nq:
        return _result("none", 0.0, text, None, threshold, reason="quote has no letters or digits")
    j = nt.find(nq)
    if j >= 0:
        return _result("normalised", 1.0, text, (mt[j], mt[j + len(nq) - 1] + 1), threshold)
    if not nt:
        return _result("none", 0.0, text, None, threshold)
    score, span, bounded = _best_window(nq, nt)
    orig = (mt[span[0]], mt[span[1] - 1] + 1)
    extra = {"search_bounded": True} if bounded else {}
    return _result("fuzzy" if score >= threshold else "none", score, text, orig, threshold, **extra)


def _best_window(nq: str, nt: str) -> tuple[float, tuple[int, int], bool]:
    """Best SequenceMatcher ratio over word windows of nt near the quote's length."""
    words = [(m.start(), m.end()) for m in re.finditer(r"\S+", nt)]
    qwords = nq.split()
    n = len(qwords)
    d = max(1, n // 5)
    sizes = list(range(max(1, n - d), n + d + 1))
    sm = SequenceMatcher(None, autojunk=False)
    sm.set_seq2(nq)
    best, best_span = -1.0, (0, len(nt))
    if len(words) <= n + d:
        sm.set_seq1(nt)
        best, best_span = sm.ratio(), (0, len(nt))
    if len(words) > 400:
        # Long passage: only start windows at words the quote contains.
        qset = set(qwords)
        starts = [k for k, (a, b) in enumerate(words) if nt[a:b] in qset]
    else:
        starts = list(range(len(words)))
    comparisons, bounded = 0, False
    for s in starts:
        for size in sizes:
            e = s + size
            if e > len(words):
                break
            comparisons += 1
            if comparisons > _MAX_COMPARISONS:
                bounded = True
                break
            sm.set_seq1(nt[words[s][0]:words[e - 1][1]])
            if sm.real_quick_ratio() <= best or sm.quick_ratio() <= best:
                continue
            r = sm.ratio()
            if r > best:
                best, best_span = r, (words[s][0], words[e - 1][1])
        if bounded:
            break
    return max(best, 0.0), best_span, bounded or (len(words) > 400)


def at_least(result: dict, minimum: str) -> bool:
    """True when result's grade is minimum or stronger."""
    return GRADES.index(result["grade"]) <= GRADES.index(minimum)
