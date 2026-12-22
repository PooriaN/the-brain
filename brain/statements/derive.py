"""Relations that follow from the statements themselves and need no model.

Ported from NVIDIA auto-ontology (auto_ontology/conversations/semantic/derive.py,
Apache-2.0, commit 2c485bedaf3efd1b0f73eb12bb3472c9a720bae0) and extended from one
transcript to many sources:

- A revised value. Statements about one subject with one property key and different
  values are readings of one quantity by construction. Which is current is a question of
  order, settled by comparing turn numbers or timestamps, not by asking a model. Chained,
  not every pair: the third reading supersedes the second, the second the first.
- Readings with no order. Two values in the same turn, two values in one document (its
  passage order is not a time order), or two sources whose dates do not order them, are
  a contradiction, not a revision (D-053: across sources, fall back to a conflict).
- Polarity. A denial of an earlier statement under the same key supersedes it when the
  same speaker takes it back later, and contradicts it when someone else disagrees.
- Restatement. A later reading that repeats the value just before it restates it; it is
  not a revision. Only consecutive repeats: 3000, then 4800, then 3000 again is two
  revisions, and deduplicating across the group would wrongly make 4800 current.
- Event order. Events with parsed dates are ordered by subtraction, with the interval in
  the reason. A model ordering events scored 0.193 against a published 0.788.

Targets, proposals and requests never enter a revision chain: a goal beside a reading is
not the figure changing.
"""

from __future__ import annotations

import itertools
from collections import defaultdict

from . import model

MAX_EVENT_PAIRS = 600


def _rel(rtype: str, source: dict, target: dict, reason: str) -> dict:
    return {"id": model.relation_id(rtype, source["id"], target["id"]), "type": rtype, "source": source["id"],
            "target": target["id"], "basis": "derived", "reason": reason}


def _sort_key(st: dict) -> tuple:
    return (st.get("said_on") or "", st.get("source_id", ""), st.get("order", 0))


def order(a: dict, b: dict) -> int | None:
    """-1 if a was said before b, 1 if after, 0 if at once, None if nothing orders them."""
    if a.get("source_id") == b.get("source_id"):
        if a.get("turn") is not None and b.get("turn") is not None:
            return (a["turn"] > b["turn"]) - (a["turn"] < b["turn"])
        return 0 if a["evidence"][0]["passage"] == b["evidence"][0]["passage"] else None
    sa, sb = a.get("said_on"), b.get("said_on")
    if sa and sb and sa != sb:
        return -1 if sa < sb else 1
    return None


def _reading(st: dict) -> tuple[str, str]:
    return (st["polarity"], model.norm_value(st.get("value", "")))


def _show(st: dict) -> str:
    return repr(st["value"]) if st.get("value") else ("a denial" if st["polarity"] == "denies" else "an affirmation")


def _pair(earlier: dict, later: dict, key: str, emitted: set, out: list) -> None:
    rel = order(earlier, later)
    polarity_flip = earlier["polarity"] != later["polarity"]
    if rel is None or rel == 0:
        why = ("both state it in one turn" if rel == 0 and earlier.get("turn") is not None else
               "one passage states both" if rel == 0 else
               "nothing orders the two sources" if earlier.get("source_id") != later.get("source_id") else
               "one document states both; its passage order is not a time order")
        r = _rel("contradicts", earlier, later, f"both state {key!r} with different readings ({_show(earlier)} and {_show(later)}); {why}")
    elif polarity_flip and earlier.get("speaker") != later.get("speaker"):
        r = _rel("contradicts", later, earlier, f"{later.get('speaker')} disputes what {earlier.get('speaker')} said about {key!r}")
    else:
        r = _rel("supersedes", later, earlier, f"both state {key!r}: {_show(earlier)} then {_show(later)}"
                 + (" (taken back by the same speaker)" if polarity_flip else ""))
    if r["id"] not in emitted:
        emitted.add(r["id"])
        out.append(r)


def revisions(statements: list[dict]) -> list[dict]:
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for st in statements:
        key = (st.get("key") or "").strip()
        if not key or st["kind"] in model.UNREALISED_KINDS:
            continue
        # A statement with several subjects groups under each; one with none groups by key
        # alone and never with a subjected reading (ported rule).
        for s in sorted(st.get("subjects") or []) or [""]:
            grouped[(key, s)].append(st)
    out: list[dict] = []
    emitted: set[str] = set()
    for (key, _s), group in grouped.items():
        ordered = sorted(group, key=_sort_key)
        runs: list[list[dict]] = []
        for st in ordered:
            if runs and _reading(runs[-1][-1]) == _reading(st):
                prev = runs[-1][-1]
                if order(prev, st) == -1:
                    r = _rel("restates", st, prev, f"repeats {key!r} = {_show(st)} said earlier")
                    if r["id"] not in emitted:
                        emitted.add(r["id"])
                        out.append(r)
                runs[-1].append(st)
            else:
                runs.append([st])
        for replaced, replacing in itertools.pairwise(runs):
            later = replacing[0]
            # A value in the same turn as the run's last reading conflicts with that reading
            # rather than replacing the whole run.
            if order(replaced[-1], later) in (0, None):
                replaced = replaced[-1:]
            for earlier in replaced:
                _pair(earlier, later, key, emitted, out)
    return out


def orderings(statements: list[dict]) -> list[dict]:
    dated = [(st, d) for st in statements if st["kind"] == "event" and (d := model.parse_date(st.get("occurred_on")))]
    if len(dated) < 2:
        return []
    dated.sort(key=lambda x: x[1])
    pairs = [(a, da, b, db) for (a, da), (b, db) in itertools.combinations(dated, 2) if da < db]
    if len(pairs) > MAX_EVENT_PAIRS:
        pairs = [(a, da, b, db) for (a, da), (b, db) in itertools.pairwise(dated) if da < db]
    return [_rel("precedes", a, b, f"{da.isoformat()} is {(db - da).days} day(s) before {db.isoformat()}") for a, da, b, db in pairs]


def derive(statements: list[dict]) -> tuple[list[dict], set[frozenset]]:
    """Derived relations, and the unordered pairs they settle (not to be adjudicated again)."""
    rels = revisions(statements) + orderings(statements)
    return rels, {frozenset((r["source"], r["target"])) for r in rels}
