"""Render the benchmark world into a plain-file corpus (Markdown and CSV).

Rendering is deterministic for a given world. Routine prose ("filler") is built from
templates and only ever restates facts that are true at the document's date, so the
stale values of superseded decisions and revised assumptions recur in older documents
exactly as they would in a real archive. No model is used.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import random
from pathlib import Path

from . import world as wd

BANNER = "> SYNTHETIC BENCHMARK DOCUMENT. Invented material for a benchmark; not a real organisation, client, meeting or person."
TARGET_WORDS = {"meeting_notes": 1900, "chat": 3000, "plan": 2200, "steering": 3200, "spec": 1000, "memo": 650, "service_agreement": 900}

DISCUSSION = [
    "{p1} walked the group through the latest test run on the {c}; {n} of {m} cases passed and the failures were traced to stale test data.",
    "{p1} raised that the {c} backlog has grown to {n} items, most of them small fixes that can wait for the next sprint.",
    "The team agreed to keep the current sprint scope for the {c} unchanged and to revisit it at the next planning session.",
    "{p1} and {p2} paired on the {c} logging changes and expect to finish by {weekday}.",
    "There was a short discussion about naming conventions in the {c} code base; nobody felt strongly and no change was agreed.",
    "{p1} reported that the accessibility review of the {c} found {n} minor issues, none of them blocking.",
    "Code review turnaround on the {c} averaged {h} hours over the last fortnight, which the group considered acceptable.",
    "{p1} noted that the {c} runbook is out of date in {n} places and offered to update it before the next release.",
    "The demo of the {c} to the client's operations team went well; their questions were mostly about reporting and exports.",
    "{p1} will check whether the {c} alerts are too noisy, since {n} alerts fired last week and most were false alarms.",
    "{p2} asked whether the {c} could reuse the shared error page; {p1} thought so but wants to check the styling first.",
    "The group reviewed the open defects for the {c}: {n} are cosmetic, {k} affect data quality and need attention first.",
    "{p1} described a flaky integration test on the {c} that fails roughly one run in {n}; it is now quarantined.",
    "{p2} shared the draft user guide for the {c}; comments are due by {weekday}.",
    "The team spent some time on estimation for the {c} reporting stories and settled on {n} points in total.",
    "{p1} pointed out that the {c} still depends on a manual export step during month end, which costs about {h} hours.",
    "Velocity was {n} points this sprint against a rolling average of {m}, mostly because of planned leave.",
    "{p2} reminded everyone that the knowledge-sharing session on the {c} is on {weekday} afternoon.",
    "A question came up about who signs off the {c} release notes; {p1} will check with the product owner.",
    "{p1} summarised the security scan for the {c}: {n} medium findings, all in third-party libraries with fixes available.",
    "The group agreed that the {c} dashboard should show weekly rather than daily figures for now.",
    "{p2} has started the data quality checks for the {c} and found {n} records with missing postcodes.",
    "There was general agreement that the {c} onboarding checklist is too long; {p1} will shorten it.",
    "{p1} confirmed the {c} test data refresh completed overnight without errors.",
    "{p2} reported that the client's testers logged {n} tickets against the {c}, {k} of which were duplicates.",
    "The retrospective actions from the last sprint were reviewed; {n} of {m} are done.",
    "{p1} wants to trial pair reviews on the {c} for two weeks and report back.",
    "{p2} noted that build times for the {c} have crept up to {h} minutes and suggested caching dependencies.",
    "The team discussed whether to split the {c} epic into smaller pieces and agreed to do so at refinement.",
    "{p1} explained the rollback procedure for the {c} to the newer team members.",
    "Feedback from the pilot users on the {c} was mostly positive; the main complaint was slow search on large lists.",
    "{p2} will draft a short note on the {c} data model for the client's architects.",
    "The group looked at the cloud bill line for the {c}; it is within the forecast for the month.",
    "{p1} flagged that two people will be on leave in {month}, which may slow work on the {c}.",
    "{p2} proposed a naming scheme for feature flags on the {c}; it was accepted without changes.",
    "The definition of done for the {c} was updated to include a check of the audit log entries.",
    "{p1} said the {c} performance dashboards now cover all endpoints except the bulk export.",
    "There was a brief update on recruitment: {n} candidates are in the pipeline for the {c} team.",
    "{p2} asked for more realistic test volumes on the {c}; {p1} will ask the client for anonymised samples.",
    "{p1} reported that the {c} translation files are complete for two of the three languages.",
]
ECHO_DECISION = [
    "Work on the {label} setup ({option}) continued without issues this period.",
    "{p1} noted that the current {label}, {option}, is behaving as expected in the test environment.",
    "Nothing new to report on the {label}; the team is still on {option}.",
    "{p1} updated the onboarding notes to explain how the team uses {option} as its {label}.",
]
ECHO_ASSUMPTION = [
    "Capacity planning for {prog} still uses {value} {unit} for the {label}.",
    "{p1} reminded the group that the plan assumes {value} {unit} ({label}).",
    "The {label} figure in the planning sheet remains {value} {unit}.",
]
ECHO_DEP = [
    "The integration between the {a} and the {b} was tested end to end with no new defects.",
    "{p1} confirmed the {a} picked up the latest interface change from the {b}.",
]
RISKS = [
    "Key-person dependency on {p1} for the {c} deployment scripts.",
    "Client test resources may not be available in {month}, which could delay acceptance of the {c}.",
    "Third-party library used by the {c} has an open vulnerability with no fix date yet.",
    "Data migration rehearsal for the {c} has not yet run at full volume.",
    "Scope creep on the {c} reporting features; the product owner is managing the backlog.",
    "Possible delay in the client's network change needed for the {c}.",
    "Test environment instability affecting the {c} regression suite.",
]
ACTIONS = [
    "Action: {p1} to update the {c} runbook by {date}.",
    "Action: {p2} to share the {c} test report with the client by {date}.",
    "Action: {p1} to confirm the {c} release window with operations by {date}.",
    "Action: {p2} to book the {c} knowledge-sharing session before {date}.",
    "Action: {p1} to follow up on the open {c} security findings by {date}.",
    "Action: {p2} to clean up the {c} feature flags by {date}.",
]
CHAT = [
    "anyone else seeing the {c} build failing on main?",
    "fixed, it was a missing env var on the {c} pipeline",
    "can someone review my PR for the {c}? small one, {n} files",
    "reminder: demo of the {c} at 14:00",
    "the {c} test data refresh is done",
    "lunch? the usual place at 12:30",
    "is the {c} staging environment down or is it just me",
    "back now, sorry, the client call overran",
    "I've moved the {c} tickets to the next sprint, {n} of them",
    "thanks {p2}, that did the trick",
    "who owns the {c} alert routing these days?",
    "updated the {c} dashboard, should be quicker now",
    "out tomorrow afternoon, {p2} covers the {c} questions",
    "client asked again about the {c} export format, I pointed them to the guide",
    "the {c} nightly job took {h} minutes last night, longer than usual",
    "merged, thanks all",
    "quick one: do we still need the old {c} feature flag?",
    "retro notes are in the shared folder",
    "the {c} load test results are in, nothing alarming",
    "can we move standup to 9:45 tomorrow?",
]
STEERING = [
    "{prog} is on track overall; {p1} summarised progress on the {c} and the next two milestones.",
    "{p1} reported that {prog} spent €{n}k this month against a forecast of €{m}k.",
    "The committee noted the {prog} risk on test resources and asked for an update next month.",
    "{p1} presented the {prog} quality figures: {n} open defects, {k} of them high priority.",
    "{prog} recruitment is progressing; {n} roles remain open.",
    "The committee asked {prog} to share the {c} rollout plan with the client's operations lead.",
    "{p1} confirmed that the {prog} client satisfaction survey scored {n} out of 10.",
    "No escalations from {prog} this month.",
]
GENERIC = [
    "This section describes the scope and approach in enough detail for the delivery team and the client to work from it.",
    "Changes to this document follow the usual review process and are recorded in the version history.",
    "The team works in two-week sprints with a shared backlog that the product owner prioritises.",
    "Testing covers unit, integration and acceptance levels, with acceptance tests agreed with the client.",
    "Operational support during the pilot is provided by the delivery team during office hours.",
    "Interfaces are versioned, and breaking changes are announced at least one sprint in advance.",
    "Personal data is processed only where needed and is masked in test environments.",
    "Monitoring covers availability, latency and error rates, with alerts routed to the on-call engineer.",
    "Documentation lives next to the code and is reviewed as part of each change.",
    "Releases go through a staging step and need sign-off from the product owner.",
]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]


class Renderer:
    def __init__(self, W: dict):
        self.W = W
        self.progs = {p["name"]: p for p in W["programmes"]}
        self.r = random.Random(W["seed"] * 7919 + 17)

    # ----- helpers -----------------------------------------------------------
    def comp_names(self, prog, week):
        return [wd.name_at(self.W, ck, week) for ck in self.progs[prog]["components"]]

    def fill(self, tpl, prog, week, **extra):
        r = self.r
        p = self.progs.get(prog) if prog else r.choice(self.W["programmes"])
        team = p["team"]
        n = r.randrange(2, 40)
        vals = {"p1": r.choice(team), "p2": r.choice(team), "c": r.choice(self.comp_names(p["name"], week)), "n": n,
                "m": n + r.randrange(1, 30), "k": r.randrange(1, max(2, n)), "h": r.randrange(2, 48), "weekday": r.choice(WEEKDAYS),
                "month": wd.month_name(min(week + r.randrange(1, 8), wd.WEEKS + 10)), "date": wd.week_date(min(week + r.randrange(1, 4), wd.WEEKS + 4), r.randrange(0, 5)),
                "prog": p["name"]}
        vals.update(extra)
        return tpl.format(**vals)

    def echo(self, prog, week):
        r = self.r
        p = self.progs[prog]
        opts = []
        for dec in self.W["decisions"]:
            if dec["prog"] == prog:
                cur = wd.decision_at(self.W, dec, week)
                if cur:
                    opts.append(self.fill(r.choice(ECHO_DECISION), prog, week, label=dec["label"], option=cur))
        for asm in self.W["assumptions"]:
            if asm["prog"] == prog:
                v = wd.assumption_at(asm, week)
                opts.append(self.fill(r.choice(ECHO_ASSUMPTION), prog, week, label=asm["label"], unit=asm["unit"], value=wd.fmt_value(v, asm["unit"])))
        edges = [e for e in wd.edges_at(self.W, week) if e[0] in p["components"]]
        for a, b in edges:
            opts.append(self.fill(r.choice(ECHO_DEP), prog, week, a=wd.name_at(self.W, a, week), b=wd.name_at(self.W, b, week)))
        return opts

    def paragraphs(self, prog, week, words, pool, echo_rate=0.12):
        r = self.r
        out, count = [], 0
        echoes = self.echo(prog, week) if prog else []
        while count < words:
            sents = []
            for _ in range(r.randrange(3, 7)):
                if echoes and r.random() < echo_rate:
                    sents.append(r.choice(echoes))
                else:
                    sents.append(self.fill(r.choice(pool), prog, week))
            para = " ".join(sents)
            out.append(para)
            count += len(para.split())
        return out

    def header(self, doc, kind, extra=()):
        lines = [f"# {wd.expand_names(self.W, doc['title'], doc['week'])}", "", BANNER, "", f"Date: {doc['date']}", f"Type: {kind}"]
        if doc.get("prog"):
            lines.append(f"Programme: {doc['prog']}")
        lines += list(extra)
        return lines

    # ----- event prose -------------------------------------------------------
    def event_text(self, ev, doc):
        W, wk = self.W, doc["week"]
        k = ev["kind"]
        n = lambda ck: wd.name_at(W, ck, wk)  # noqa: E731
        if k == "decision_marker":
            lead = self.progs[ev["prog"]]["lead"]
            prose = f"{lead} explained that {ev['prog']} will move its {ev['label']} from {ev['previous']} to {ev['option']}. The change takes effect from the next sprint."
            return prose, f"Decision: {ev['prog']} moves its {ev['label']} from {ev['previous']} to {ev['option']}."
        if k == "rationale_prose":
            lead = self.progs[ev["prog"]]["lead"]
            return f"Asked why {ev['prog']} moved its {ev['label']} to {ev['option']}, {lead} said that {ev['rationale']}.", None
        if k == "assumption_change":
            prose = f"{ev['owner']} revised the {ev['label']} assumption for {ev['prog']} from {wd.fmt_value(ev['previous'], ev['unit'])} to {wd.fmt_value(ev['value'], ev['unit'])} {ev['unit']} because of {ev['reason']}."
            if not ev["marker"]:
                prose = f"{ev['owner']} mentioned that, following {ev['reason']}, the team now plans on {wd.fmt_value(ev['value'], ev['unit'])} {ev['unit']} for the {ev['label']}, not {wd.fmt_value(ev['previous'], ev['unit'])}."
                return prose, None
            return prose, f"Assumption updated: {ev['label']} for {ev['prog']} is now {wd.fmt_value(ev['value'], ev['unit'])} {ev['unit']} (was {wd.fmt_value(ev['previous'], ev['unit'])})."
        if k == "dep_add":
            prose = f"{ev['owner']} confirmed that the {n(ev['a'])} will now also depend on the {n(ev['b'])}, because {ev['why']}."
            return prose, (f"Dependency added: {n(ev['a'])} depends on {n(ev['b'])}." if ev["marker"] else None)
        if k == "dep_remove":
            prose = f"After the redesign, the {n(ev['a'])} no longer depends on the {n(ev['b'])}; {ev['owner']} said {ev['why']}."
            return prose, (f"Dependency removed: {n(ev['a'])} no longer depends on {n(ev['b'])}." if ev["marker"] else None)
        if k == "rename":
            return (f"To avoid confusion with the client's own systems, the {ev['old']} is now called the {ev['new']}.",
                    f"Renamed: {ev['old']} is now called {ev['new']}.")
        if k == "conflict_contract":
            return f"{ev['prog']}'s annual contract with {ev['vendor']} is €{ev['value']}k, as reported to the committee.", None
        if k == "conflict_pilot":
            return f"{ev['lead']} said the {ev['prog']} pilot will run at {ev['value']} sites.", None
        if k == "resolution":
            label = wd.expand_names(W, ev["label"], wk)
            val = f"{wd.fmt_value(ev['value'], ev['unit'])}{'' if ev['unit'] in ('%',) else ' '}{'' if ev['unit'] == '%' else ev['unit']}".strip()
            if ev["unit"] == "€k":
                val = f"€{ev['value']}k"
            elif ev["unit"] == "%":
                val = f"{ev['value']}%"
            return (f"{ev['who']} checked the figures: the correct {label} for {ev['prog']} is {val}; the figure in {ev['wrong']} was a mistake.",
                    f"Confirmed: the {label} for {ev['prog']} is {val}.")
        raise ValueError(k)

    # ----- document types ----------------------------------------------------
    def meeting_notes(self, doc):
        r, prog, wk = self.r, doc["prog"], doc["week"]
        p = self.progs[prog]
        lines = self.header(doc, "meeting notes", [f"Attendees: {', '.join(p['team'])}", ""])
        prose, markers = [], []
        for ev in doc["events"]:
            t, m = self.event_text(ev, doc)
            prose.append(t)
            if m:
                markers.append(m)
        target = TARGET_WORDS["meeting_notes"]
        upd = self.paragraphs(prog, wk, target * 0.35, DISCUSSION)
        disc = self.paragraphs(prog, wk, target * 0.45, DISCUSSION)
        for t in prose:
            disc.insert(r.randrange(0, len(disc) + 1), t)
        lines += ["## Updates", ""] + _join(upd) + ["## Discussion", ""] + _join(disc) + ["## Risks", ""]
        lines += [f"- {self.fill(r.choice(RISKS), prog, wk)}" for _ in range(r.randrange(2, 5))] + ["", "## Actions and decisions", ""]
        acts = [self.fill(r.choice(ACTIONS), prog, wk) for _ in range(r.randrange(3, 7))] + markers
        r.shuffle(acts)
        lines += [f"- {a}" for a in acts]
        return "\n".join(lines) + "\n"

    def chat(self, doc):
        r, prog = self.r, doc["prog"]
        p = self.progs[prog]
        lines = self.header(doc, "chat export", [""])
        msgs = []
        span = list(range(doc["from_week"], doc["week"] + 1))
        words, target = 0, TARGET_WORDS["chat"]
        while words < target:
            w = r.choice(span)
            text = self.fill(r.choice(CHAT), prog, w) if r.random() > 0.08 or not self.echo(prog, w) else r.choice(self.echo(prog, w))
            msgs.append((w, r.randrange(0, 5), r.randrange(8, 18), r.randrange(0, 60), r.choice(p["team"]), text))
            words += len(text.split()) + 3
        for ev in doc["events"]:
            lead = p["lead"]
            text = f"heads up: we're switching the {ev['label']} from {ev['previous']} to {ev['option']}. reason: {ev['rationale']}. no memo for this one, it's agreed with the client"
            msgs.append((ev["week"], 1, 10, 5, lead, text))
        msgs.sort(key=lambda m: (m[0], m[1], m[2], m[3]))
        for w, d, hh, mm, who, text in msgs:
            lines += [f"[{wd.week_date(w, d)} {hh:02d}:{mm:02d}] {who}: {text}", ""]
        return "\n".join(lines)

    def steering(self, doc):
        r, wk = self.r, doc["week"]
        lines = self.header(doc, "steering committee minutes", ["Attendees: programme leads, finance partner, client sponsor", ""])
        by_prog: dict = {}
        for ev in doc["events"]:
            by_prog.setdefault(ev["prog"], []).append(self.event_text(ev, doc)[0])
        for p in self.W["programmes"]:
            paras = self.paragraphs(p["name"], wk, TARGET_WORDS["steering"] / len(self.W["programmes"]), STEERING + DISCUSSION[:10], echo_rate=0.05)
            for t in by_prog.get(p["name"], []):
                paras.insert(r.randrange(0, len(paras) + 1), t)
            lines += [f"## {p['name']}", ""] + _join(paras)
        lines += ["## Actions and decisions", ""] + [f"- {self.fill(r.choice(ACTIONS), None, wk)}" for _ in range(4)]
        return "\n".join(lines) + "\n"

    def plan(self, doc):
        W, r, prog, wk = self.W, self.r, doc["prog"], doc["week"]
        p = self.progs[prog]
        lines = self.header(doc, f"programme plan, version {doc['version']}", [f"Programme lead: {p['lead']}", ""])
        lines += ["## Scope and approach", ""] + _join(self.paragraphs(prog, wk, 500, GENERIC + DISCUSSION[:8], echo_rate=0))
        lines += ["## Components", ""] + [f"- {wd.name_at(W, ck, wk)} (owner: {W['components'][ck]['owner']})" for ck in p["components"]] + [""]
        lines += ["## Key decisions in force", ""]
        for dec in W["decisions"]:
            if dec["prog"] == prog and wd.decision_at(W, dec, wk):
                lines.append(f"- {dec['label'].capitalize()}: {wd.decision_at(W, dec, wk)}")
        lines += ["", "## Planning assumptions", ""]
        for asm in W["assumptions"]:
            if asm["prog"] == prog:
                lines.append(f"- {asm['label'].capitalize()}: {wd.fmt_value(wd.assumption_at(asm, wk), asm['unit'])} {asm['unit']}")
        lines += ["", "## Milestones", ""] + [f"- {m.capitalize()}: {d}" for m, d in p["milestones"].items()] + [""]
        if doc["version"] == 2:
            lines += ["## Pilot", "", f"Pilot sites: {p['pilot_sites']}", ""]
        if doc["version"] == 3:
            lines += ["## Resourcing", "", f"Planned headcount for the second quarter of 2026: {p.get('headcount_plan', p['headcount_q2'])} FTE", ""]
        lines += ["## Budget", "", f"Approved budget for 2025: €{p['budget_fy2025']}k. Approved budget for 2026: €{p['budget_fy2026']}k.", ""]
        lines += ["## Delivery notes", ""] + _join(self.paragraphs(prog, wk, TARGET_WORDS["plan"] - 700, DISCUSSION + GENERIC))
        return "\n".join(lines)

    def spec(self, doc):
        W, wk, ck = self.W, doc["week"], doc["component"]
        comp = W["components"][ck]
        name = wd.name_at(W, ck, wk)
        extra = [f"Component: {name}" + (f" (formerly {comp['name']})" if name != comp["name"] else ""), f"Owner: {comp['owner']}", ""]
        lines = self.header(doc, f"component specification, version {doc['version']}", extra)
        lines += ["## Purpose", ""] + _join(self.paragraphs(doc["prog"], wk, 250, GENERIC + DISCUSSION[:6], echo_rate=0))
        deps = sorted(b for a, b in wd.edges_at(W, wk) if a == ck)
        lines += ["## Depends on", ""] + ([f"- {wd.name_at(W, b, wk)}" for b in deps] or ["- None"]) + [""]
        if doc["version"] == 1:
            lines += ["## Service levels", "", f"Uptime target: {comp['uptime']}% per month.", ""]
        lines += ["## Interfaces and operations", ""] + _join(self.paragraphs(doc["prog"], wk, TARGET_WORDS["spec"] - 350, GENERIC + DISCUSSION, echo_rate=0))
        return "\n".join(lines)

    def memo(self, doc):
        ev = doc["events"][0]
        wk = doc["week"]
        sup = ev["supersedes"] or "none"
        lines = self.header(doc, "decision memo", [f"Decision ID: {doc['memo_id']}", f"Topic: {ev['label']}", "Status: Accepted", f"Supersedes: {sup}", ""])
        ctx = self.paragraphs(doc["prog"], wk, 250, GENERIC + DISCUSSION[:10], echo_rate=0)
        if ev["previous"]:
            ctx.insert(0, f"{ev['prog']} currently uses {ev['previous']} as its {ev['label']}. This memo records the decision to change that.")
        lines += ["## Context", ""] + _join(ctx)
        lines += ["## Decision", "", f"{ev['prog']} will use {ev['option']} as its {ev['label']}.", ""]
        lines += ["## Rationale", "", f"We chose {ev['option']} because {ev['rationale']}.", ""]
        lines += ["## Consequences", ""] + _join(self.paragraphs(doc["prog"], wk, 250, DISCUSSION, echo_rate=0))
        return "\n".join(lines)

    def service_agreement(self, doc):
        W, wk, prog = self.W, doc["week"], doc["prog"]
        lines = self.header(doc, "service agreement summary", [""])
        lines += ["## Service levels", ""]
        for ck in self.progs[prog]["components"]:
            comp = W["components"][ck]
            lines.append(f"- {wd.name_at(W, ck, wk)}: {comp.get('uptime_sla', comp['uptime'])}% monthly uptime, support during office hours")
        lines += [""] + ["## Terms", ""] + _join(self.paragraphs(prog, wk, TARGET_WORDS["service_agreement"] - 150, GENERIC, echo_rate=0))
        return "\n".join(lines)

    # ----- CSVs --------------------------------------------------------------
    def csv_doc(self, doc):
        W, wk, t = self.W, doc["week"], doc["type"]
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        if t == "csv_register":
            w.writerow(["component", "programme", "owner", "status", "note"])
            for p in W["programmes"]:
                for ck in p["components"]:
                    w.writerow([wd.name_at(W, ck, wk), p["name"], W["components"][ck]["owner"], "in delivery", "synthetic benchmark data"])
        elif t == "csv_assumptions":
            w.writerow(["id", "programme", "assumption", "value", "unit", "owner", "note"])
            for i, asm in enumerate(W["assumptions"]):
                w.writerow([f"A-{i + 1:03d}", asm["prog"], asm["label"], wd.fmt_value(wd.assumption_at(asm, wk, logged_only=True), asm["unit"]), asm["unit"], asm["owner"], "synthetic benchmark data"])
        elif t == "csv_budget":
            w.writerow(["programme", "line", "approved_k_eur", "spent_to_date_k_eur", "note"])
            for p in W["programmes"]:
                frac = wk / wd.WEEKS
                w.writerow([p["name"], "budget 2025", p["budget_fy2025"], round(p["budget_fy2025"] * min(1, frac * 1.4)), "synthetic benchmark data"])
                w.writerow([p["name"], "budget 2026", p["budget_fy2026"], round(p["budget_fy2026"] * max(0, frac * 1.4 - 0.7)), "synthetic benchmark data"])
                w.writerow([p["name"], f"{p['vendor']} annual contract", wd.contract_value_at(W, p, wk), "", "synthetic benchmark data"])
        elif t == "csv_resourcing":
            w.writerow(["programme", "quarter", "planned_fte", "note"])
            for p in W["programmes"]:
                for q, base in (("2025 Q3", 0), ("2025 Q4", 1), ("2026 Q1", 1), ("2026 Q2", 0)):
                    v = p["headcount_q2"] if q == "2026 Q2" else max(3, p["headcount_q2"] - 2 + base)
                    if doc["id"] == "resourcing-v1" and q == "2026 Q2":
                        continue
                    w.writerow([p["name"], q, v, "synthetic benchmark data"])
        return "# SYNTHETIC BENCHMARK DATA. Invented; not a real organisation.\n" + buf.getvalue()

    def render(self, doc) -> str:
        t = doc["type"]
        if t.startswith("csv_"):
            return self.csv_doc(doc)
        return getattr(self, t)(doc)


def _join(paras):
    out = []
    for p in paras:
        out += [p, ""]
    return out


def write_corpus(W: dict, out_dir: Path) -> dict:
    """Write every document under out_dir. Returns a manifest (titles, dates, sizes; no answers)."""
    out_dir = Path(out_dir)
    rnd = Renderer(W)
    files = []
    words = 0
    for doc in sorted(W["docs"].values(), key=lambda d: (d["week"], d["id"])):
        text = rnd.render(doc)
        path = out_dir / doc["filename"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        n = len(text.split())
        words += n
        files.append({"path": doc["filename"], "type": doc["type"], "date": doc["date"], "words": n,
                      "sha256": hashlib.sha256(text.encode()).hexdigest()})
    manifest = {"documents": len(files), "words": words, "corpus_sha256": corpus_hash(out_dir), "files": files}
    return manifest


def corpus_hash(out_dir: Path) -> str:
    out_dir = Path(out_dir)
    pairs = []
    for p in sorted(out_dir.rglob("*")):
        if p.is_file() and p.suffix in (".md", ".csv"):
            pairs.append((str(p.relative_to(out_dir)), hashlib.sha256(p.read_bytes()).hexdigest()))
    return hashlib.sha256(json.dumps(pairs).encode()).hexdigest()


def verify(W: dict, out_dir: Path) -> dict:
    """Check that every ground-truth fact is actually stated in the document it was placed in.

    Returns failure counts per fact family (never the facts themselves).
    """
    out_dir = Path(out_dir)
    text = {d["id"]: (out_dir / d["filename"]).read_text() for d in W["docs"].values()}
    fails: dict = {"decision": 0, "rationale": 0, "assumption": 0, "conflict": 0, "resolution": 0, "dependency": 0, "rename": 0}
    for dec in W["decisions"]:
        for s in dec["steps"]:
            fails["decision"] += s["option"] not in text[s["doc"]]
            fails["rationale"] += s["rationale"]["text"] not in text[s["rationale_doc"]]
    for asm in W["assumptions"]:
        for s in asm["steps"][1:]:
            fails["assumption"] += wd.fmt_value(s["value"], asm["unit"]) not in text[s["doc"]]
    for c in W["conflicts"]:
        for side in ("a", "b"):
            doc = c[side].get("doc")
            if doc:
                fails["conflict"] += str(c[side]["value"]) not in text[doc]
        if c.get("resolution"):
            fails["resolution"] += str(c["resolution"]["value"]) not in text[c["resolution"]["doc"]]
    for ch in W["dep_changes"]:
        t = text[ch["doc"]]
        fails["dependency"] += not (wd.name_at(W, ch["a"], ch["week"]) in t and wd.name_at(W, ch["b"], ch["week"]) in t)
    for rn in W["renames"]:
        fails["rename"] += rn["new"] not in text[rn["doc"]]
    return fails
