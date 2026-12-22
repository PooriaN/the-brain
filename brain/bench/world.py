"""The benchmark's ground truth: a fictional organisation built from a seed.

build_world(seed) returns a plain dict describing programmes, people, components and
the facts that change over time (decision chains, assumption revisions, conflicting
sources, dependency edits, renames), plus the document schedule those facts are
placed into. The corpus renderer turns it into documents; the question generator
turns it into held-out questions. The seed is secret (kept in the encrypted held-out
bundle), so this code alone does not reveal the facts or the questions.

Weeks are counted from START (a Monday). Every date is derived from a week index.
"""

from __future__ import annotations

import datetime as dt
import random

START = dt.date(2025, 1, 6)
WEEKS = 78

PROGRAMME_NAMES = ["Harbour", "Lumen", "Kestrel", "Orchard", "Basalt", "Meridian", "Tundra", "Saffron",
                   "Juniper", "Cobalt", "Larch", "Pebble", "Quarry", "Vesper", "Alder", "Marlin"]
FIRST = ["Anke", "Bram", "Chloe", "Dries", "Elif", "Femke", "Gilles", "Hanne", "Ines", "Jonas", "Katrien", "Lars",
         "Mira", "Niels", "Olivia", "Pieter", "Quinten", "Roos", "Sander", "Tess", "Ulrike", "Vince", "Wout", "Yara",
         "Zeno", "Amira", "Bilal", "Celine", "Daan", "Emma", "Fleur", "Gert", "Hugo", "Ilse", "Jelle", "Kobe",
         "Lotte", "Maarten", "Nora", "Omar"]
LAST = ["Aerts", "Bogaert", "Claes", "De Smet", "Everaert", "Fierens", "Goossens", "Hermans", "Jacobs", "Kerkhofs",
        "Lemmens", "Martens", "Nijs", "Op de Beeck", "Peeters", "Quintelier", "Renders", "Segers", "Thys",
        "Uyttendaele", "Van Damme", "Willems", "Wouters", "Yilmaz", "Zegers", "Baert", "Coppens", "Dewulf",
        "Engels", "Francken", "Geerts", "Heylen", "Janssens", "Lambrechts", "Mertens", "Pauwels", "Raes",
        "Stevens", "Torfs", "Vos"]
ROLES = ["delivery lead", "architect", "product owner", "engineering manager", "test lead", "data engineer",
         "security officer", "finance partner", "business analyst", "platform engineer"]
COMPONENT_NOUNS = ["ingestion gateway", "ledger service", "reporting portal", "identity bridge", "document archive",
                   "pricing engine", "notification hub", "search index", "mobile app", "data warehouse",
                   "scheduling service", "audit trail", "payments adapter", "customer API", "rules engine",
                   "export service", "analytics dashboard", "case manager"]
RENAME_NOUNS = ["balance service", "insight portal", "intake gateway", "records vault", "alerts hub",
                "tariff engine", "workflow engine", "partner API"]
VENDORS = ["Brightdesk", "Halden Services", "Corvel Systems", "Ashgrove Analytics", "Tessaract Labs",
           "Mirrorpoint", "Oakridge Data", "Velmora Consulting", "Strandline IT", "Copperfield Digital",
           "Nordvik Partners", "Galloway Software"]
AUDITORS = ["the data protection officer", "the client's internal audit team", "the external auditor",
            "the group security office", "the regulator's supervision team"]
REQUIREMENTS = ["data to stay within the EU", "a full audit log of every change", "customer-managed encryption keys",
                "single sign-on for all staff accounts", "a documented recovery time under four hours",
                "deletion of personal data on request within 30 days"]
CLIENT_REASONS = ["group-wide technology standard", "existing licence agreement", "internal security policy",
                  "procurement framework", "data centre strategy"]

TOPICS = {
    "hosting": ("hosting region", ["Frankfurt", "Dublin", "Amsterdam", "Paris", "Stockholm", "Milan"]),
    "database": ("primary database", ["PostgreSQL", "MySQL", "a managed document store", "SQL Server", "CockroachDB"]),
    "cadence": ("release cadence", ["weekly releases", "fortnightly releases", "monthly releases", "quarterly releases"]),
    "broker": ("message broker", ["Kafka", "RabbitMQ", "NATS", "a managed cloud queue"]),
    "auth": ("authentication provider", ["Norvane ID", "Keystone Auth", "an in-house identity service", "Quillgate"]),
    "frontend": ("front-end framework", ["React", "Vue", "Svelte", "server-rendered templates"]),
    "support": ("support model", ["an in-house support desk", "outsourced support with Brightdesk", "a follow-the-sun rota with Halden Services"]),
    "retention": ("data retention period", ["12 months", "24 months", "36 months", "seven years"]),
    "ocr": ("OCR vendor", ["Lexoria", "Scanwell", "Parsec Vision", "Inkbridge"]),
    "testenv": ("test environment strategy", ["a shared staging environment", "ephemeral per-branch environments", "a nightly rebuilt integration environment"]),
    "contract": ("delivery contract type", ["fixed price", "time and materials", "capped time and materials"]),
    "analytics": ("analytics platform", ["Metabase", "an in-house dashboard", "Looker", "Superset"]),
}

PARAMS = {
    "peak_tx": ("peak daily transactions", "transactions a day", lambda r: r.randrange(20, 90) * 1000),
    "users": ("active users at launch", "users", lambda r: r.randrange(16, 180) * 50),
    "doc_size": ("average document size", "MB", lambda r: round(r.uniform(0.4, 6.0), 1)),
    "fte": ("delivery team size", "FTE", lambda r: r.randrange(4, 22)),
    "cloud_cost": ("monthly cloud cost", "thousand euro a month", lambda r: r.randrange(6, 60)),
    "partners": ("integration partners at launch", "partners", lambda r: r.randrange(2, 14)),
    "review_rate": ("manual review rate", "percent", lambda r: r.randrange(2, 16)),
    "seat_cost": ("licence cost per seat", "euro a year", lambda r: r.randrange(12, 90) * 10),
    "migration": ("records to migrate", "million records", lambda r: r.randrange(2, 40)),
}
ASSUMPTION_REASONS = ["the {month} load test", "the client's revised forecast in {month}", "the pilot results from {month}",
                      "a scope change agreed at the {month} steering committee", "the finance review in {month}",
                      "the vendor's updated price list for {month}", "a capacity study completed in {month}"]

MILESTONES = ["design freeze", "pilot launch", "general availability"]
LAST_LOG_WEEK = 60  # assumption-log snapshots stop here; later changes live only in prose
LOG_WEEKS = list(range(4, LAST_LOG_WEEK + 1, 4))
BUDGET_WEEKS = [12, 25, 38, 51, 64, 77]


def week_date(w: int, offset: int = 0) -> str:
    return (START + dt.timedelta(days=7 * w + offset)).isoformat()


def month_name(w: int) -> str:
    d = START + dt.timedelta(days=7 * w)
    return d.strftime("%B %Y")


def slug(s: str) -> str:
    out = "".join(ch.lower() if ch.isalnum() else "-" for ch in s)
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-")


def fmt_value(v, unit: str) -> str:
    if isinstance(v, float):
        return f"{v:.1f}"
    if isinstance(v, int) and v >= 10000:
        return f"{v:,}"
    return str(v)


def build_world(seed: int, programmes: int = 10) -> dict:
    r = random.Random(seed)
    names = r.sample(PROGRAMME_NAMES, programmes)
    people = []
    used = set()
    while len(people) < 4 * programmes:
        n = f"{r.choice(FIRST)} {r.choice(LAST)}"
        if n in used:
            continue
        used.add(n)
        people.append({"name": n, "role": ROLES[len(people) % len(ROLES)]})
    W: dict = {"seed": seed, "start": START.isoformat(), "weeks": WEEKS, "people": people, "programmes": [], "components": {},
               "decisions": [], "assumptions": [], "conflicts": [], "dep_initial": [], "dep_changes": [], "renames": [],
               "docs": {}}
    vendors = r.sample(VENDORS, programmes) if programmes <= len(VENDORS) else [r.choice(VENDORS) for _ in range(programmes)]
    for i, name in enumerate(names):
        team = people[4 * i: 4 * i + 4]
        comps = r.sample(COMPONENT_NOUNS, 6)
        ckeys = []
        for noun in comps:
            key = slug(f"{name} {noun}")
            W["components"][key] = {"key": key, "prog": name, "noun": noun, "name": f"{name} {noun}",
                                    "owner": r.choice(team)["name"], "uptime": r.choice([99.0, 99.5, 99.9, 99.95]),
                                    "rename": None}
            ckeys.append(key)
        ms = sorted(r.sample(range(20, 76), 3))
        W["programmes"].append({
            "name": name, "index": i, "lead": team[0]["name"], "team": [p["name"] for p in team], "components": ckeys,
            "vendor": vendors[i], "contract_value": r.randrange(18, 90) * 5, "pilot_sites": r.randrange(2, 12),
            "headcount_q2": r.randrange(5, 24), "budget_fy2025": r.randrange(40, 160) * 10, "budget_fy2026": r.randrange(40, 160) * 10,
            "milestones": {m: week_date(w, 3) for m, w in zip(MILESTONES, ms)},
            "topics": r.sample(sorted(TOPICS), 4), "params": r.sample(sorted(PARAMS), 3),
        })
    _schedule(W, r)
    _decisions(W, r)
    _assumptions(W, r)
    _dependencies(W, r)
    _renames(W, r)
    _conflicts(W, r)
    return W


# ----- document schedule ----------------------------------------------------
def _add_doc(W, doc_id, dtype, prog, week, title, filename, offset=0, **extra):
    W["docs"][doc_id] = {"id": doc_id, "type": dtype, "prog": prog, "week": week, "date": week_date(week, offset),
                         "title": title, "filename": filename, "events": [], **extra}
    return W["docs"][doc_id]


def _schedule(W, r):
    for p in W["programmes"]:
        i, name = p["index"], p["name"]
        for w in range(WEEKS):
            if (w + i) % 3 == 0:
                d = week_date(w, i % 4)
                _add_doc(W, f"notes-{slug(name)}-{d}", "meeting_notes", name, w, f"{name} programme meeting notes, {d}",
                         f"meeting-notes/{slug(name)}-{d}.md", offset=i % 4)
        for q in range(6):
            w = min(13 * q + 12, WEEKS - 1)
            _add_doc(W, f"chat-{slug(name)}-q{q + 1}", "chat", name, w, f"{name} team channel export, {week_date(13 * q)} to {week_date(w, 4)}",
                     f"chat/{slug(name)}-{week_date(13 * q)}.md", offset=4, from_week=13 * q)
        for v, w in ((1, 1), (2, 30), (3, 58)):
            _add_doc(W, f"plan-{slug(name)}-v{v}", "plan", name, w + (i % 3), f"{name} programme plan, version {v}",
                     f"plans/{slug(name)}-plan-v{v}.md", offset=2, version=v)
        _add_doc(W, f"sla-{slug(name)}", "service_agreement", name, 20 + (i % 6), f"{name} service agreement summary",
                 f"agreements/{slug(name)}-service-agreement.md", offset=1)
        for j, ck in enumerate(p["components"]):
            _add_doc(W, f"spec-{ck}-v1", "spec", name, 3 + j, f"Component specification: {W['components'][ck]['name']}, version 1",
                     f"specs/{ck}-v1.md", offset=1, component=ck, version=1)
    for w in range(2, WEEKS, 4):
        d = week_date(w, 3)
        _add_doc(W, f"steering-{d}", "steering", None, w, f"Steering committee minutes, {d}", f"steering/steering-{d}.md", offset=3)
    _add_doc(W, "register-v1", "csv_register", None, 0, "Component register, January 2025", f"registers/component-register-{week_date(0)}.csv")
    _add_doc(W, "register-v2", "csv_register", None, 50, f"Component register, {month_name(50)}", f"registers/component-register-{week_date(50)}.csv")
    for w in LOG_WEEKS:
        _add_doc(W, f"assumptions-{w}", "csv_assumptions", None, w, f"Assumption log, {month_name(w)}", f"registers/assumption-log-{week_date(w)}.csv")
    for k, w in enumerate(BUDGET_WEEKS):
        _add_doc(W, f"budget-{k + 1}", "csv_budget", None, w, f"Budget tracker, {month_name(w)}", f"finance/budget-tracker-{week_date(w)}.csv")
    _add_doc(W, "resourcing-v1", "csv_resourcing", None, 20, f"Resourcing plan, {month_name(20)}", f"finance/resourcing-plan-{week_date(20)}.csv")
    _add_doc(W, "resourcing-v2", "csv_resourcing", None, 58, f"Resourcing plan, {month_name(58)}", f"finance/resourcing-plan-{week_date(58)}.csv")


def _docs_of(W, dtype, prog=None):
    return sorted((d for d in W["docs"].values() if d["type"] == dtype and (prog is None or d["prog"] == prog)), key=lambda d: d["week"])


def _next_doc(W, dtype, prog, week):
    for d in _docs_of(W, dtype, prog):
        if d["week"] >= week:
            return d
    return _docs_of(W, dtype, prog)[-1]


def _chat_for(W, prog, week):
    for d in _docs_of(W, "chat", prog):
        if d["from_week"] <= week <= d["week"]:
            return d
    return _docs_of(W, "chat", prog)[-1]


def _event(doc, kind, **payload):
    doc["events"].append({"kind": kind, **payload})


# ----- rationales -----------------------------------------------------------
def _rationale(r, new, old, week):
    kinds = ["cost", "perf", "compliance", "skills", "client"] + (["eol", "incident"] if old else [])
    k = r.choice(kinds)
    m = month_name(max(week - r.randrange(1, 4), 0))
    if k == "cost":
        a = r.randrange(30, 200)
        if old:
            b = a + r.randrange(15, 120)
            return {"kind": k, "text": f"{new} was quoted at €{a}k a year against €{b}k for {old}", "key": f"lower cost: about €{a}k a year against €{b}k for {old}"}
        n = r.randrange(3, 6)
        return {"kind": k, "text": f"{new} was quoted at €{a}k a year, the lowest of {n} bids", "key": f"lowest cost: €{a}k a year, cheapest of {n} bids"}
    if k == "perf":
        x = r.randrange(80, 400)
        if old:
            y = x + r.randrange(120, 900)
            return {"kind": k, "text": f"the {m} load test measured {x} ms at p95 on {new} against {y} ms on {old}", "key": f"performance: {x} ms p95 against {y} ms on {old} in the {m} load test"}
        t = x + r.randrange(50, 300)
        return {"kind": k, "text": f"the proof of concept in {m} measured {x} ms at p95, inside the {t} ms target", "key": f"performance: {x} ms p95 in the proof of concept, inside a {t} ms target"}
    if k == "compliance":
        who, req = r.choice(AUDITORS), r.choice(REQUIREMENTS)
        if old:
            return {"kind": k, "text": f"{who} required {req}, which {old} could not meet", "key": f"compliance: {who} required {req}, which {old} could not meet"}
        return {"kind": k, "text": f"{who} required {req}, and {new} was the only option that met it", "key": f"compliance: {who} required {req}"}
    if k == "skills":
        mm = r.randrange(6, 15)
        n = r.randrange(3, mm)
        return {"kind": k, "text": f"{n} of the {mm} engineers on the team already work with {new}", "key": f"team skills: {n} of {mm} engineers already know {new}"}
    if k == "client":
        why = r.choice(CLIENT_REASONS)
        return {"kind": k, "text": f"the client asked for {new} to match their {why}", "key": f"client request: to match the client's {why}"}
    if k == "eol":
        m2 = month_name(min(week + r.randrange(10, 30), WEEKS + 20)) if week + 30 < WEEKS + 20 else "December 2026"
        return {"kind": k, "text": f"the supplier announced the end of support for {old} from {m2}", "key": f"end of support for {old} announced (from {m2})"}
    h = r.randrange(3, 30)
    return {"kind": "incident", "text": f"the {m} outage on {old} lasted {h} hours and breached the client's service levels", "key": f"a {h}-hour outage on {old} in {m} breached service levels"}


# ----- decision chains --------------------------------------------------------
def _decisions(W, r):
    memo_no = 0
    for p in W["programmes"]:
        name = p["name"]
        for t in p["topics"]:
            label, options = TOPICS[t]
            n_steps = r.choices([1, 2, 3], weights=[2, 5, 3])[0]
            opts = r.sample(options, min(n_steps, len(options)))
            w0 = r.randrange(2, 14)
            weeks = [w0]
            for _ in opts[1:]:
                weeks.append(weeks[-1] + r.randrange(12, 26))
            weeks = [min(w, WEEKS - 4) for w in weeks]
            dec = {"prog": name, "topic": t, "label": label, "steps": []}
            prev = None
            for k, (opt, w) in enumerate(zip(opts, weeks)):
                rat = _rationale(r, opt, prev, w)
                mode = "memo" if k == 0 else r.choice(["memo", "marker", "marker", "chat"])
                step = {"option": opt, "week": w, "mode": mode, "rationale": rat, "previous": prev}
                if mode == "memo":
                    memo_no += 1
                    mid = f"DM-{memo_no:03d}"
                    doc = _add_doc(W, f"memo-{mid}", "memo", name, w, f"Decision memo {mid}: {name} {label}", f"decisions/{mid.lower()}-{slug(name)}-{slug(label)}.md", offset=2, memo_id=mid)
                    step["memo_id"] = mid
                    step["doc"] = doc["id"]
                    step["rationale_doc"] = doc["id"]
                    _event(doc, "decision_memo", prog=name, topic=t, label=label, option=opt, previous=prev,
                           supersedes=dec["steps"][-1].get("memo_id") if dec["steps"] else None, rationale=rat["text"])
                elif mode == "marker":
                    doc = _next_doc(W, "meeting_notes", name, w)
                    step["doc"] = doc["id"]
                    step["week"] = doc["week"]
                    _event(doc, "decision_marker", prog=name, topic=t, label=label, option=opt, previous=prev)
                    rdoc = _next_doc(W, "steering", None, doc["week"] + 1)
                    step["rationale_doc"] = rdoc["id"]
                    _event(rdoc, "rationale_prose", prog=name, label=label, option=opt, previous=prev, rationale=rat["text"])
                else:
                    doc = _chat_for(W, name, w)
                    step["doc"] = doc["id"]
                    step["rationale_doc"] = doc["id"]
                    _event(doc, "decision_chat", prog=name, label=label, option=opt, previous=prev, rationale=rat["text"], week=w)
                dec["steps"].append(step)
                prev = opt
            W["decisions"].append(dec)


def decision_at(W, dec: dict, week: int):
    cur = None
    for s in dec["steps"]:
        if s["week"] <= week:
            cur = s["option"]
    return cur


# ----- assumptions ------------------------------------------------------------
def _assumptions(W, r):
    for p in W["programmes"]:
        for key in p["params"]:
            label, unit, gen = PARAMS[key]
            v = gen(r)
            asm = {"prog": p["name"], "param": key, "label": label, "unit": unit, "owner": r.choice(p["team"]),
                   "steps": [{"week": 0, "value": v, "reason": None, "logged": True, "doc": None}]}
            n_changes = r.choices([0, 1, 2], weights=[3, 5, 3])[0]
            w = r.randrange(8, 30)
            for c in range(n_changes):
                late = c == n_changes - 1 and r.random() < 0.4
                if late:
                    w = max(w, LAST_LOG_WEEK + 2) + r.randrange(0, 12)
                    w = min(w, WEEKS - 3)
                for _ in range(20):
                    nv = gen(r)
                    if nv != v and (abs(nv - v) / max(v, 1)) > 0.15:
                        break
                reason = r.choice(ASSUMPTION_REASONS).format(month=month_name(max(w - 1, 0)))
                logged = w <= LAST_LOG_WEEK
                doc = _next_doc(W, "meeting_notes", p["name"], w)
                step = {"week": doc["week"], "value": nv, "previous": v, "reason": reason, "logged": logged, "doc": doc["id"]}
                if step["week"] > LAST_LOG_WEEK:
                    step["logged"] = False
                _event(doc, "assumption_change", prog=p["name"], label=label, unit=unit, value=nv, previous=v, reason=reason,
                       owner=asm["owner"], marker=step["logged"])
                asm["steps"].append(step)
                v = nv
                w = step["week"] + r.randrange(10, 22)
            W["assumptions"].append(asm)


def assumption_at(asm: dict, week: int, logged_only: bool = False):
    v = None
    for s in asm["steps"]:
        if s["week"] <= week and (s["logged"] or not logged_only):
            v = s["value"]
    return v


# ----- dependencies and renames -----------------------------------------------
def _dependencies(W, r):
    edges = set()
    for p in W["programmes"]:
        cs = p["components"]
        for i, c in enumerate(cs[1:], 1):
            for b in r.sample(cs[:i], min(i, r.choice([0, 1, 1, 2]))):
                edges.add((c, b))
    allc = sorted(W["components"])
    for _ in range(len(W["programmes"]) + 2):
        a, b = r.sample(allc, 2)
        if W["components"][a]["prog"] != W["components"][b]["prog"] and not _reaches(edges, b, a):
            edges.add((a, b))
    W["dep_initial"] = sorted([list(e) for e in edges])
    changes = []
    current = set(edges)
    # Removals first pick from the initial graph; additions avoid cycles.
    for _ in range(len(W["programmes"])):
        a, b = r.choice(sorted(current))
        w = r.randrange(24, 70)
        current.discard((a, b))
        changes.append({"op": "remove", "a": a, "b": b, "week": w})
    for _ in range(len(W["programmes"]) + 2):
        for _try in range(50):
            a, b = r.sample(allc, 2)
            if (a, b) not in current and (a, b) not in edges and not _reaches(current, b, a):
                break
        w = r.randrange(20, 70)
        current.add((a, b))
        changes.append({"op": "add", "a": a, "b": b, "week": w})
    changes.sort(key=lambda c: c["week"])
    for ch in changes:
        prog = W["components"][ch["a"]]["prog"]
        doc = _next_doc(W, "meeting_notes", prog, ch["week"])
        ch["week"] = doc["week"]
        ch["doc"] = doc["id"]
        ch["marker"] = r.random() < 0.7
        owner = W["components"][ch["a"]]["owner"]
        why = r.choice(["the new reconciliation flow needs it", "it reuses the shared customer records", "the client wants a single audit view",
                        "it removes a duplicate integration", "the data now arrives through it", "the redesign moved that logic"])
        ch["why"] = why
        _event(doc, "dep_" + ch["op"], a=ch["a"], b=ch["b"], marker=ch["marker"], owner=owner, why=why)
    W["dep_changes"] = changes
    # Revised specifications restate the current dependencies of some changed components.
    touched = sorted({c["a"] for c in changes})
    for ck in r.sample(touched, min(len(touched), len(touched) // 2 + 1)):
        last = max(c["week"] for c in changes if c["a"] == ck)
        w = min(last + r.randrange(2, 8), WEEKS - 1)
        comp = W["components"][ck]
        _add_doc(W, f"spec-{ck}-v2", "spec", comp["prog"], w, f"Component specification: {{name:{ck}}}, version 2", f"specs/{ck}-v2.md",
                 offset=1, component=ck, version=2)


def _reaches(edges, start, target) -> bool:
    seen, stack = set(), [start]
    while stack:
        n = stack.pop()
        if n == target:
            return True
        if n in seen:
            continue
        seen.add(n)
        stack += [b for a, b in edges if a == n]
    return False


def edges_at(W, week: int) -> set:
    e = {tuple(x) for x in W["dep_initial"]}
    for ch in W["dep_changes"]:
        if ch["week"] <= week:
            (e.add if ch["op"] == "add" else e.discard)((ch["a"], ch["b"]))
    return e


def dependents_closure(edges: set, target: str) -> set:
    out, frontier = set(), [target]
    while frontier:
        n = frontier.pop()
        for a, b in edges:
            if b == n and a not in out:
                out.add(a)
                frontier.append(a)
    return out


def _renames(W, r):
    cands = sorted(W["components"])
    picked = r.sample(cands, 4)
    used = set()
    for ck in picked:
        comp = W["components"][ck]
        noun = r.choice([n for n in RENAME_NOUNS if n not in used])
        used.add(noun)
        new = f"{comp['prog']} {noun}"
        if any(c["name"] == new for c in W["components"].values()):
            continue
        w = r.randrange(32, 52)
        doc = _next_doc(W, "meeting_notes", comp["prog"], w)
        comp["rename"] = {"week": doc["week"], "name": new, "doc": doc["id"]}
        W["renames"].append({"component": ck, "old": comp["name"], "new": new, "week": doc["week"], "doc": doc["id"]})
        _event(doc, "rename", component=ck, old=comp["name"], new=new)


def name_at(W, ck: str, week: int) -> str:
    comp = W["components"][ck]
    if comp["rename"] and comp["rename"]["week"] <= week:
        return comp["rename"]["name"]
    return comp["name"]


def current_name(W, ck: str) -> str:
    return name_at(W, ck, WEEKS + 1)


# ----- conflicting sources ----------------------------------------------------
def _conflicts(W, r):
    kinds = ["contract_value", "uptime", "headcount", "pilot_sites"]
    specs_v2 = {d["component"] for d in W["docs"].values() if d["type"] == "spec" and d.get("version") == 2}
    for p in W["programmes"]:
        for kind in r.sample(kinds, 2):
            c = {"prog": p["name"], "kind": kind}
            resolved = r.random() < 0.4
            if kind == "contract_value":
                a = p["contract_value"]
                b = a + r.choice([-1, 1]) * r.randrange(4, 16) * 5
                doc = _next_doc(W, "steering", None, r.randrange(16, 40))
                c.update(label=f"annual contract value with {p['vendor']}", unit="€k", a={"value": a, "source": "the budget tracker"},
                         b={"value": b, "source": f"the steering committee minutes of {doc['date']}", "doc": doc["id"]}, week=doc["week"])
                _event(doc, "conflict_contract", prog=p["name"], vendor=p["vendor"], value=b)
            elif kind == "uptime":
                choices = [ck for ck in p["components"] if ck not in specs_v2]
                if not choices:
                    continue
                ck = r.choice(choices)
                comp = W["components"][ck]
                a = comp["uptime"]
                b = r.choice([x for x in (99.0, 99.5, 99.9, 99.95) if x != a])
                c.update(component=ck, label=f"monthly uptime target for the {{name:{ck}}}", unit="%",
                         a={"value": a, "source": "the component specification", "doc": f"spec-{ck}-v1"},
                         b={"value": b, "source": "the service agreement summary", "doc": f"sla-{slug(p['name'])}"},
                         week=W["docs"][f"sla-{slug(p['name'])}"]["week"])
                comp["uptime_sla"] = b
            elif kind == "headcount":
                a = p["headcount_q2"]
                b = a + r.choice([-1, 1]) * r.randrange(2, 5)
                c.update(label="planned headcount for the second quarter of 2026", unit="FTE",
                         a={"value": a, "source": "the resourcing plan", "doc": "resourcing-v2"},
                         b={"value": b, "source": "programme plan version 3", "doc": f"plan-{slug(p['name'])}-v3"},
                         week=W["docs"][f"plan-{slug(p['name'])}-v3"]["week"])
                p["headcount_plan"] = b
            else:
                a = p["pilot_sites"]
                b = a + r.choice([-1, 1]) * r.randrange(1, 3)
                b = max(b, 1) if b != a else a + 2
                doc = _next_doc(W, "meeting_notes", p["name"], W["docs"][f"plan-{slug(p['name'])}-v2"]["week"] + 1)
                c.update(label="number of pilot sites", unit="sites", a={"value": a, "source": "programme plan version 2", "doc": f"plan-{slug(p['name'])}-v2"},
                         b={"value": b, "source": f"the meeting notes of {doc['date']}", "doc": doc["id"]}, week=doc["week"])
                _event(doc, "conflict_pilot", prog=p["name"], value=b, lead=p["lead"])
            if resolved:
                win = r.choice(["a", "b"])
                lose = "b" if win == "a" else "a"
                w = min(c["week"] + r.randrange(6, 14), WEEKS - 2)
                rdoc = _next_doc(W, "meeting_notes", p["name"], w)
                c["resolution"] = {"value": c[win]["value"], "wrong_source": c[lose]["source"], "doc": rdoc["id"], "week": rdoc["week"], "winner": win}
                _event(rdoc, "resolution", prog=p["name"], label=c["label"], value=c[win]["value"], unit=c["unit"], wrong=c[lose]["source"], who=r.choice(p["team"]))
            else:
                c["resolution"] = None
            W["conflicts"].append(c)


def contract_value_at(W, prog: dict, week: int):
    for c in W["conflicts"]:
        if c["prog"] == prog["name"] and c["kind"] == "contract_value":
            res = c.get("resolution")
            if res and res["week"] <= week:
                return res["value"]
            return c["a"]["value"]
    return prog["contract_value"]


def expand_names(W, text: str, week: int | None = None) -> str:
    """Replace {name:<component key>} placeholders with the component's name at a week."""
    import re

    return re.sub(r"\{name:([a-z0-9-]+)\}", lambda m: name_at(W, m.group(1), WEEKS + 1 if week is None else week), text)
