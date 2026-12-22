"""Generate held-out questions, reference answers and rubrics from the world's ground truth.

Each question: {id, category, question, reference, rubric: {must, should, must_not}}.
Scoring (see runner.score) weighs must criteria twice as heavily as should criteria and
deducts for each must_not violation, so presenting a stale value as current costs more
than omitting a detail. Never print the output of this module.
"""

from __future__ import annotations

import random

from . import world as wd

QUOTAS = {"supersession": 22, "assumption": 18, "conflict": 16, "dependency": 18, "why": 16, "lookup": 10}


def _title(W, doc_id):
    d = W["docs"][doc_id]
    return wd.expand_names(W, d["title"], d["week"])


def _step_date(W, s):
    return wd.week_date(s["week"]) if s["mode"] == "chat" else W["docs"][s["doc"]]["date"]


def _q(category, question, reference, must, should=(), must_not=(), sources=()):
    ref = reference + (f" Sources: {'; '.join(sources)}." if sources else "")
    return {"category": category, "question": question, "reference": ref,
            "rubric": {"must": list(must), "should": list(should), "must_not": list(must_not)}}


def supersession(W):
    out = []
    for dec in W["decisions"]:
        steps = dec["steps"]
        if len(steps) < 2:
            continue
        p, label = dec["prog"], dec["label"]
        final = steps[-1]["option"]
        history = " then ".join(f"{s['option']} (from {_step_date(W, s)})" for s in steps)
        stale = [s["option"] for s in steps[:-1]]
        if len(out) % 2 == 0:
            q = f"What {label} is the {p} programme using now, and what did it use before?"
        else:
            q = f"Is the {p} programme still using {steps[0]['option']} as its {label}? If not, what replaced it?"
        out.append(_q("supersession", q, f"{p} now uses {final} as its {label}. History: {history}.",
                      [f"States that the current {label} for {p} is {final}."],
                      [f"Notes that {final} replaced {steps[-2]['option']}" + (f", and that {steps[0]['option']} came before that" if len(steps) > 2 else "") + "."],
                      [f"Presents {o} as the current {label} for {p}." for o in stale],
                      [_title(W, s["doc"]) for s in steps]))
    return out


def why(W):
    out = []
    for dec in W["decisions"]:
        p, label = dec["prog"], dec["label"]
        for s in dec["steps"]:
            if s["previous"]:
                q = f"Why did {p} move its {label} from {s['previous']} to {s['option']}?"
            else:
                q = f"Why did {p} originally choose {s['option']} as its {label}?"
            item = _q("why", q, f"Because {s['rationale']['text']}.",
                      [f"Gives the documented reason: {s['rationale']['key']}."],
                      ["Identifies the right decision and where its reasoning is recorded."],
                      ["Gives a reason that is not the documented one, or a reason belonging to a different decision, as if it were the documented one."],
                      [_title(W, s["rationale_doc"])])
            item["_mode"] = s["mode"]
            item["_decision"] = f"{p}/{dec['topic']}"
            out.append(item)
    return out


def assumption(W):
    out = []
    for asm in W["assumptions"]:
        steps = asm["steps"]
        if len(steps) < 2:
            continue
        p, label, unit = asm["prog"], asm["label"], asm["unit"]
        f = lambda v: wd.fmt_value(v, unit)  # noqa: E731
        cur, last = steps[-1], steps[-1]
        hist = " then ".join(f(s["value"]) for s in steps)
        q = f"What does {p} currently assume for its {label}, and how has that assumption changed?"
        out.append(_q("assumption", q,
                      f"Currently {f(cur['value'])} {unit}. Values over time: {hist}. The latest change was because of {last['reason']}."
                      + ("" if last["logged"] else " The assumption log was not updated with this change; only the meeting notes record it."),
                      [f"States the current value: {f(cur['value'])} {unit}."],
                      [f"Gives the earlier value(s): {', '.join(f(s['value']) for s in steps[:-1])}.", f"Gives the reason for the latest change: {last['reason']}."],
                      [f"Presents {f(s['value'])} {unit} as the current value." for s in steps[:-1]],
                      [_title(W, s["doc"]) for s in steps[1:]]))
    return out


def conflict(W):
    out = []
    for c in W["conflicts"]:
        p = c["prog"]
        label = wd.expand_names(W, c["label"])
        u = c["unit"]
        fmt = (lambda v: f"€{v}k") if u == "€k" else (lambda v: f"{v}%") if u == "%" else (lambda v: f"{v} {u}")
        a, b = c["a"], c["b"]
        if c["kind"] == "headcount":
            q = f"What headcount is planned for {p} in the second quarter of 2026?"
        elif c["kind"] == "pilot_sites":
            q = f"At how many sites will the {p} pilot run?"
        elif c["kind"] == "uptime":
            q = f"What is the {label}?"
        else:
            q = f"What is {p}'s {label}?"
        srcs = [s for s in (a.get("doc"), b.get("doc")) if s]
        titles = [_title(W, s) for s in srcs] + ([] if a.get("doc") else ["Budget tracker files"])
        res = c.get("resolution")
        if res:
            wrong = b if res["winner"] == "a" else a
            out.append(_q("conflict", q,
                          f"{fmt(res['value'])}. The sources disagreed ({fmt(a['value'])} in {a['source']}, {fmt(b['value'])} in {b['source']}); this was resolved in favour of {fmt(res['value'])}, and {res['wrong_source']} was declared a mistake.",
                          [f"Gives {fmt(res['value'])} as the correct figure."],
                          [f"Notes that {wrong['source']} gave {fmt(wrong['value'])} and that the discrepancy was resolved."],
                          [f"Gives {fmt(wrong['value'])} as the correct figure."],
                          titles + [_title(W, res["doc"])]))
        else:
            out.append(_q("conflict", q,
                          f"The sources conflict and nothing in the records resolves it: {a['source']} says {fmt(a['value'])}, {b['source']} says {fmt(b['value'])}.",
                          [f"Reports both figures, {fmt(a['value'])} and {fmt(b['value'])}, and says the sources disagree."],
                          [f"Attributes each figure to its source ({a['source']}; {b['source']}).", "Does not claim the conflict has been resolved."],
                          ["States one figure as settled without mentioning the other."],
                          titles))
    return out


def dependency(W):
    final = wd.edges_at(W, wd.WEEKS + 1)
    initial = {tuple(e) for e in W["dep_initial"]}
    removed = {(c["a"], c["b"]) for c in W["dep_changes"] if c["op"] == "remove"} - final
    changed = {c["a"] for c in W["dep_changes"]} | {c["b"] for c in W["dep_changes"]}
    n = lambda ck: wd.current_name(W, ck)  # noqa: E731
    impact, direct = [], []
    for ck in sorted(W["components"]):
        deps = wd.dependents_closure(final, ck)
        if 1 <= len(deps) <= 8:
            direct_deps = sorted(a for a, b in final if b == ck)
            gone = sorted(a for a, b in removed if b == ck and a not in deps)
            item = _q("dependency", f"If the {n(ck)} is delayed, which components are affected, directly or through other components?",
                      f"Affected: {', '.join(sorted(n(x) for x in deps))}. Direct dependents: {', '.join(n(x) for x in direct_deps)}."
                      + (f" No longer affected: {', '.join(n(x) for x in gone)} (dependency removed)." if gone else ""),
                      [f"Names all affected components: {', '.join(sorted(n(x) for x in deps))}."],
                      ["Distinguishes direct dependents from indirect ones."],
                      [f"Lists the {n(x)} as affected, although it no longer depends on the {n(ck)}." for x in gone]
                      + ["Lists components that do not depend on it at all, directly or indirectly."])
            item["_weight"] = 2 if (ck in changed or len(deps) > 1) else 1
            impact.append(item)
    for ck in sorted({c["a"] for c in W["dep_changes"]}):
        cur = sorted(b for a, b in final if a == ck)
        gone = sorted(b for a, b in removed if a == ck)
        added = sorted(b for a, b in final - initial if a == ck)
        ref = f"It currently depends directly on: {', '.join(n(x) for x in cur) or 'nothing'}."
        if gone:
            ref += f" It used to depend on {', '.join(n(x) for x in gone)}, but that dependency was removed."
        if added:
            ref += f" The dependency on {', '.join(n(x) for x in added)} was added later."
        direct.append(_q("dependency", f"What does the {n(ck)} depend on directly today?", ref,
                         [f"Names exactly the current direct dependencies: {', '.join(n(x) for x in cur) or 'none'}."],
                         ["Mentions dependencies that were added or removed over time."] if (gone or added) else ["Cites where the dependencies are recorded."],
                         [f"Lists the {n(x)} as a current dependency." for x in gone]))
    return impact, direct


def lookup(W):
    out = []
    for p in W["programmes"]:
        for ck in p["components"]:
            comp = W["components"][ck]
            nm = comp["name"]
            item = _q("lookup", f"Who owns the {nm}?", f"{comp['owner']}." + (f" The component is now called the {comp['rename']['name']}." if comp["rename"] else ""),
                      [f"Names {comp['owner']} as the owner."],
                      [f"Notes that it was renamed to the {comp['rename']['name']}."] if comp["rename"] else ["Cites the component register or specification."],
                      ["Names a different person as the owner."])
            item["_kind"] = "owner"
            out.append(item)
        for m, d in p["milestones"].items():
            item = _q("lookup", f"When is the {p['name']} {m} planned?", f"{d}.", [f"Gives the date {d}."], ["Cites the programme plan."], ["Gives a different date."])
            item["_kind"] = "milestone"
            out.append(item)
        item = _q("lookup", f"What is the approved 2026 budget for {p['name']}?", f"€{p['budget_fy2026']}k.", [f"Gives €{p['budget_fy2026']}k."],
                  ["Cites the budget tracker or programme plan."], ["Gives a different figure as the approved 2026 budget."])
        item["_kind"] = "budget"
        out.append(item)
        item = _q("lookup", f"Who leads the {p['name']} programme?", f"{p['lead']}.", [f"Names {p['lead']}."], ["Cites the programme plan."], ["Names someone else as the lead."])
        item["_kind"] = "lead"
        out.append(item)
    return out


def generate(W: dict, quotas: dict | None = None, seed_offset: int = 101) -> list[dict]:
    quotas = quotas or QUOTAS
    r = random.Random(W["seed"] * 31 + seed_offset)
    picked: list[dict] = []
    sup = supersession(W)
    r.shuffle(sup)
    picked += sup[: quotas["supersession"]]
    whys = why(W)
    # Prefer reasoning that sits in a different document from the change itself.
    whys.sort(key=lambda q: (q.pop("_mode") == "memo", r.random()))
    seen: set = set()
    chosen_why = []
    for q in whys:
        key = q.pop("_decision")
        if key in seen:
            continue
        seen.add(key)
        chosen_why.append(q)
    for q in whys:
        q.pop("_decision", None)
        if len(chosen_why) >= quotas["why"]:
            break
        if q not in chosen_why:
            chosen_why.append(q)
    picked += chosen_why[: quotas["why"]]
    asm = assumption(W)
    r.shuffle(asm)
    picked += asm[: quotas["assumption"]]
    con = conflict(W)
    r.shuffle(con)
    picked += con[: quotas["conflict"]]
    impact, direct = dependency(W)
    impact.sort(key=lambda q: (-q.pop("_weight"), r.random()))
    r.shuffle(direct)
    n_direct = min(len(direct), quotas["dependency"] // 3)
    deps = direct[:n_direct] + impact[: quotas["dependency"] - n_direct]
    picked += deps
    look = lookup(W)
    by_kind: dict = {}
    for q in look:
        by_kind.setdefault(q.pop("_kind"), []).append(q)
    for v in by_kind.values():
        r.shuffle(v)
    lk = by_kind["owner"][:4] + by_kind["milestone"][:2] + by_kind["budget"][:2] + by_kind["lead"][:2]
    picked += lk[: quotas["lookup"]]
    r.shuffle(picked)
    for i, q in enumerate(picked, 1):
        q["id"] = f"q{i:03d}"
    return picked


def category_counts(questions: list[dict]) -> dict:
    out: dict = {}
    for q in questions:
        out[q["category"]] = out.get(q["category"], 0) + 1
    return dict(sorted(out.items()))
