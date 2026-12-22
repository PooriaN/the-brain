"""Static HTML workspace generated from one canonical revision.

The site is a derived projection: sources with passage anchors, records, articles with
exact-passage citations, backlinks, pending reviews and change receipts. It is written for
readers who are not technical: plain-language labels come first, and the underlying codes
stay available as secondary detail and in a glossary. Uncertainty is never hidden: every
entry says both where it stands and whether the owner has checked it.

The output is fully static (no network fetches); styles and scripts are copied from
`site_assets/`.
"""

from __future__ import annotations

import html
import json
import re
import shutil
from datetime import date
from pathlib import Path

from .sealed import SealError, read_original, read_passages
from . import schema
from .service import Brain, parse_article

ASSETS = Path(__file__).parent / "site_assets"

# --------------------------------------------------------------------------------------
# Plain-language vocabulary. Every visible label maps back to a stored code, which stays
# available under "Technical details" and in the glossary.
# --------------------------------------------------------------------------------------

KINDS = {
    # code: (singular, plural, what it is)
    "decision": ("Decision", "Decisions", "A choice that was made, with who made it and why."),
    "question": ("Question", "Questions", "Something still to be decided or found out."),
    "risk": ("Risk", "Risks", "Something that could go wrong, with how likely and how serious it is."),
    "roadmap_item": ("Roadmap item", "Roadmap items", "A piece of planned work, grouped by milestone."),
    "issue": ("Issue", "Issues", "A problem that has already happened and needs fixing."),
    "assumption": ("Assumption", "Assumptions", "Something taken as true to keep moving, until it is checked."),
    "lesson": ("Lesson", "Lessons", "Something learned along the way, so it is not repeated."),
    "requirement": ("Requirement", "Requirements", "Something the Brain must do or be."),
    "component": ("Component", "Components", "A part of the system, built or planned."),
    "dependency": ("Dependency", "Dependencies", "Something outside the project that it relies on."),
    "conflict": ("Conflict", "Conflicts", "Two entries or sources that disagree."),
    "convention": ("Convention", "Conventions", "An agreed way of writing or working."),
    "process": ("Process", "Processes", "A repeatable way of doing something."),
    "rule": ("Rule", "Rules", "A rule that only counts once the people involved agree to it."),
    "claim": ("Claim", "Claims", "A statement of fact taken from a source."),
    "argument": ("Argument", "Arguments", "A conclusion together with the premises it rests on."),
    "definition": ("Definition", "Definitions", "What a term means in this project."),
    "estimate": ("Estimate", "Estimates", "A size or effort figure for a requirement."),
    "space": ("Space", "Spaces", "A body of work that knowledge belongs to."),
}

# (kind, state) -> (label, tone, explanation). Tones: good, active, warn, bad, neutral.
STATES = {
    ("decision", "accepted"): ("Decided", "good", "The decision was made and is in force."),
    ("decision", "working_default"): ("Working default", "warn", "Guides work for now, but the owner has not explicitly chosen it."),
    ("decision", "proposed"): ("Proposed", "warn", "Suggested, but not yet decided."),
    ("decision", "superseded"): ("Replaced", "neutral", "A later decision replaced this one."),
    ("decision", "reversed"): ("Reversed", "bad", "The decision was taken back."),
    ("question", "open"): ("Open", "warn", "Not answered yet."),
    ("question", "answered"): ("Answered", "good", "An answer has been recorded."),
    ("question", "dropped"): ("Dropped", "neutral", "No longer worth answering."),
    ("risk", "open"): ("Open", "bad", "Could still happen; nothing is reducing it yet."),
    ("risk", "mitigating"): ("Being reduced", "warn", "Work is under way to make it less likely or less serious."),
    ("risk", "mitigated"): ("Reduced", "good", "Steps have been taken to reduce it."),
    ("risk", "accepted"): ("Accepted as is", "neutral", "Known and consciously accepted."),
    ("risk", "closed"): ("Closed", "neutral", "No longer a risk."),
    ("issue", "open"): ("Open", "bad", "Still a problem."),
    ("issue", "resolved"): ("Resolved", "good", "Fixed or dealt with."),
    ("dependency", "candidate"): ("Being considered", "warn", "Might be relied on; not in use yet."),
    ("dependency", "active"): ("In use", "active", "Currently relied on."),
    ("dependency", "retired"): ("No longer used", "neutral", "Was relied on, but not any more."),
    ("lesson", "captured"): ("Noted", "warn", "Written down, not yet shown to change how work is done."),
    ("lesson", "applied"): ("Put into practice", "good", "Has changed how work is done."),
    ("roadmap_item", "candidate"): ("Idea", "neutral", "Suggested, not yet planned."),
    ("roadmap_item", "planned"): ("Planned", "active", "Scheduled, not started."),
    ("roadmap_item", "in_progress"): ("In progress", "warn", "Being worked on now."),
    ("roadmap_item", "done"): ("Done", "good", "Finished."),
    ("roadmap_item", "dropped"): ("Dropped", "neutral", "Will not be done."),
    ("component", "planned"): ("Planned", "neutral", "Not built yet."),
    ("component", "building"): ("Being built", "warn", "Work under way."),
    ("component", "built"): ("Built", "good", "Exists and works."),
    ("component", "retired"): ("Retired", "neutral", "No longer used."),
    ("conflict", "open"): ("Unresolved", "bad", "The disagreement still stands."),
    ("conflict", "resolved"): ("Resolved", "good", "The disagreement was settled."),
    ("conflict", "accepted_tension"): ("Tension accepted", "neutral", "Both sides are kept on purpose."),
    ("space", "active"): ("Active", "active", "In use."),
    ("space", "archived"): ("Archived", "neutral", "Kept for reference only."),
    ("convention", "active"): ("In force", "good", "Followed now."),
    ("convention", "retired"): ("Retired", "neutral", "No longer followed."),
    ("process", "recorded"): ("Recorded", "neutral", "Written down."),
    ("process", "skill_candidate"): ("Could be automated", "warn", "A candidate to become a reusable skill."),
    ("process", "skill_built"): ("Automated", "good", "Turned into a reusable skill."),
    ("process", "retired"): ("Retired", "neutral", "No longer used."),
    ("assumption", "unverified"): ("Not yet checked", "warn", "Taken as true, but nobody has confirmed it."),
    ("assumption", "verified"): ("Confirmed", "good", "Checked and found to hold."),
    ("assumption", "disproved"): ("Proved wrong", "bad", "Checked and found not to hold."),
    ("requirement", "proposed"): ("Proposed", "warn", "Suggested, not yet agreed."),
    ("requirement", "accepted"): ("Agreed", "active", "Agreed as something the Brain must do."),
    ("requirement", "met"): ("Met", "good", "The Brain does this now."),
    ("requirement", "dropped"): ("Dropped", "neutral", "No longer required."),
}

STATE_ORDER = {
    "decision": ["accepted", "working_default", "proposed", "superseded", "reversed"],
    "question": ["open", "answered", "dropped"],
    "risk": ["open", "mitigating", "mitigated", "accepted", "closed"],
    "issue": ["open", "resolved"],
    "roadmap_item": ["in_progress", "planned", "candidate", "done", "dropped"],
}

# Review status: has a person checked this record?
REVIEW = {
    "draft": ("Not yet checked", "neutral", "Captured automatically from a source. Nobody has reviewed this record yet, so treat it as a careful note, not a confirmed fact."),
    "needs_review": ("Waiting for review", "warn", "The Brain found something it could not settle on its own and has asked the owner a question."),
    "accepted": ("Checked by the owner", "good", "The owner reviewed this record and confirmed it."),
    "rejected": ("Rejected by the owner", "bad", "The owner reviewed this record and rejected it."),
    "superseded": ("Replaced", "neutral", "A newer record replaced this one."),
}

AUTHORITY = {
    "user_stated": ("Decided by the owner", "The owner said this in their own words. The record itself may still be unchecked."),
    "working_default": ("Working default", "A documented recommendation that guides work for now. The owner has not explicitly chosen it."),
    "agent_proposed": ("Proposed by an assistant", "Suggested by an AI assistant; not decided by the owner."),
}

ATTRIBUTION_PLAIN = {
    "source_states": ("Stated in a source", "A source says this directly."),
    "inferred": ("Inferred", "Worked out by combining what several sources say; no single source says it outright."),
    "proposed": ("A proposal", "A new idea or application, not something a source states."),
}

RATIONALE_PLAIN = {
    "documented": ("Reason recorded", "The reason was written down at the time."),
    "reconstructed": ("Reason pieced together later", "The reason was not written down at the time; it was reconstructed afterwards."),
    "missing": ("No reason recorded", "Nobody recorded why. The Brain leaves the gap visible instead of guessing."),
}

ORIGINS = {
    "conversation": ("Conversation", "neutral", "A recorded working conversation."),
    "project_document": ("Project document", "neutral", "A document from the project folder."),
    "assistant_generated": ("Written by an AI assistant", "warn", "Produced by an AI assistant. It cannot confirm itself; read it as a report, not a primary source."),
    "user_supplied": ("Supplied by the owner", "active", "A file the owner added."),
    "synthetic_fixture": ("Invented test material", "bad", "Made up for testing. It is not real and must never be read as fact."),
}

RELATIONS = {
    "supports": "Supports", "contradicts": "Contradicts", "depends_on": "Depends on", "assumes": "Assumes",
    "uses_definition": "Uses the definition", "qualifies": "Qualifies", "refines": "Refines", "supersedes": "Replaces",
    "related": "Related to", "implements": "Implements", "delivers": "Delivers", "verifies": "Verifies",
    "mitigates": "Reduces the risk of", "threatens": "Threatens", "resolves": "Resolves", "blocks": "Blocks",
    "part_of": "Part of", "affects": "Affects", "raises": "Raises", "derived_from": "Comes from",
}

LEVEL = {"low": "Low", "medium": "Medium", "high": "High"}

# General terms explained in the glossary (key -> (term, explanation)).
TERMS = {
    "brain": ("The Brain", "A personal knowledge system. It keeps decisions, open questions, risks and plans together with the exact words they came from, so anyone can check them."),
    "entry": ("Entry (record)", "One item of knowledge: a decision, a risk, a question and so on. Technically called a record."),
    "source": ("Source", "A conversation, document or file the Brain has read. Sources are sealed: their text cannot be changed after they are added."),
    "passage": ("Passage", "A numbered piece of a source, such as a paragraph or a turn in a conversation. Evidence points to passages, so you can read the exact words."),
    "evidence": ("Evidence", "The exact words in a source that an entry rests on. Click a quote's source to see it in context, highlighted."),
    "citation": ("Citation", "A small link in an article to the passage or entry that supports the sentence."),
    "state": ("Where it stands", "Where the thing itself is: a risk is open, a question answered, a roadmap item done. Separate from whether anyone has checked the record."),
    "review": ("Checked by the owner?", "Whether a person has reviewed the record. Most entries are captured automatically and are not yet checked; that is shown on every entry."),
    "authority": ("Who decided", "For decisions: whether the owner decided it in their own words, or it is a working default nobody has explicitly chosen."),
    "attribution": ("Where it comes from", "Whether a source states the entry directly, it was inferred from several sources, or it is a new proposal."),
    "rationale": ("Reason", "Why something was decided or believed. When no reason was recorded, the entry says so."),
    "stale": ("Stale approval", "An approval given before something it relied on changed. Treat the entry as unchecked until it is reviewed again."),
    "working_default": ("Working default", "A recommendation that guides work for now, without the owner's explicit choice."),
    "extraction": ("Extracted text", "The text the Brain read out of a file. It is not the original; coverage says whether anything could not be read."),
    "revision": ("Snapshot (revision)", "The Brain keeps a full history. Each page shows the snapshot it was built from; a newer snapshot may exist."),
    "artefact": ("Generated file", "A spreadsheet or PDF produced from entries. It is a view of the entries, not an authority in its own right."),
    "milestone": ("Milestone", "A stage of the roadmap, numbered M0 to M8."),
}

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def nice_date(s: str | None) -> str:
    if not s:
        return ""
    try:
        d = date.fromisoformat(str(s)[:10])
    except ValueError:
        return str(s)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def chip(label: str, tone: str, tip: str = "", cls: str = "") -> str:
    icon = {"good": "✓", "active": "●", "warn": "◐", "bad": "!", "neutral": "○"}.get(tone, "○")
    t = f' title="{esc(tip)}"' if tip else ""
    return f'<span class="chip tone-{tone} {cls}"{t}><span class="ico" aria-hidden="true">{icon}</span>{esc(label)}</span>'


def disp_state(r: dict) -> str | None:
    """The state as shown: an accepted decision that is only a working default is shown as such."""
    st = r.get("state")
    if r.get("kind") == "decision" and st == "accepted" and r.get("authority") == "working_default":
        return "working_default"
    return st


def state_info(r: dict):
    st = disp_state(r)
    if not st:
        return None
    return STATES.get((r["kind"], st), (st.replace("_", " ").capitalize(), "neutral", ""))


def state_chip(r: dict) -> str:
    info = state_info(r)
    return chip(info[0], info[1], info[2], "state") if info else ""


def review_chip(r: dict) -> str:
    label, tone, tip = REVIEW.get(r["status"], (r["status"], "neutral", ""))
    return chip(label, tone, tip, "review")


def kind_name(kind: str, plural: bool = False) -> str:
    k = KINDS.get(kind)
    if not k:
        name = kind.replace("_", " ").capitalize()
        return name + "s" if plural else name
    return k[1] if plural else k[0]


def title_of(r: dict) -> str:
    if r.get("kind") in ("definition", "estimate"):
        return schema.record_label(r)
    t = r.get("title") or r.get("statement") or r.get("inference") or r["id"]
    if r.get("kind") == "requirement":
        t = r.get("statement") or t
    return t


def short(s: str, n: int = 220) -> str:
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


LOGO = ('<svg class="logo" viewBox="0 0 32 32" aria-hidden="true" focusable="false"><circle cx="16" cy="16" r="14" fill="none" stroke="currentColor" stroke-width="2"/>'
        '<circle cx="11" cy="12" r="2.6" fill="currentColor"/><circle cx="21" cy="11" r="2.2" fill="currentColor"/><circle cx="20" cy="21" r="2.6" fill="currentColor"/>'
        '<circle cx="10.5" cy="20.5" r="1.8" fill="currentColor"/><path d="M11 12 21 11 20 21 10.5 20.5 11 12M11 12 20 21" fill="none" stroke="currentColor" stroke-width="1.2" opacity=".7"/></svg>')

NAV = [
    ("index", "Home"), ("decisions", "Decisions"), ("questions", "Questions"), ("risks", "Risks"),
    ("roadmap", "Roadmap"), ("library", "Everything else"), ("sources", "Sources"), ("glossary", "Glossary"),
]

THEME_INIT = "<script>try{var t=localStorage.getItem('brain-theme');if(t)document.documentElement.setAttribute('data-theme',t)}catch(e){}document.documentElement.className+=' js'</script>"


def page(title: str, body: str, rev: str, depth: int, active: str = "", scripts: tuple = ()) -> str:
    up = "../" * depth
    nav = "".join(
        f'<a href="{up}{key}.html"' + (' aria-current="page"' if key == active else "") + f">{esc(label)}</a>" for key, label in NAV
    )
    extra = "".join(f'<script src="{up}{s}"></script>' for s in scripts)
    return f"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><title>{esc(title)} | The Brain</title>{THEME_INIT}<link rel="stylesheet" href="{up}style.css"></head><body>
<a class="skip" href="#main">Skip to the content</a>
<header class="site"><div class="bar"><a class="brand" href="{up}index.html">{LOGO}<span>The Brain</span></a>
<form class="search" action="{up}search.html" role="search"><label class="vh" for="site-q">Search the Brain</label><input id="site-q" name="q" type="search" placeholder="Search decisions, risks, questions" autocomplete="off"></form>
<button class="theme" type="button" aria-label="Switch between light and dark mode"><span aria-hidden="true">◐</span><span class="theme-label">Theme</span></button></div>
<nav class="main-nav" aria-label="Main">{nav}</nav></header>
<main id="main" tabindex="-1">{body}</main>
<footer class="site-foot"><p>A read-only snapshot of the Brain: nothing on this site can change it. Built from {term("revision", "snapshot", up)} <code>{esc(rev[:12])}</code>. Unsure about a word? See the <a href="{up}glossary.html">glossary</a>.</p></footer>
{extra}<script src="{up}site.js"></script></body></html>"""


def term(key: str, text: str, up: str) -> str:
    t = TERMS[key]
    return f'<a class="term" href="{up}glossary.html#g-{key}" data-tip="{esc(t[1])}">{esc(text)}</a>'


class SiteBuilder:
    def __init__(self, brain: Brain, out: Path, previews: bool = True):
        self.brain = brain
        self.out = Path(out)
        self.previews = previews

    def href(self, ref: str, depth: int) -> str:
        up = "../" * depth
        m = schema.PASSAGE_RE.match(ref)
        if m:
            return f"{up}sources/{m.group(1)}.html#p{m.group(2)}"
        if ref.startswith("art-"):
            return f"{up}articles/{ref}.html"
        return f"{up}records/{ref}.html"

    # ----------------------------------------------------------------------------------
    def build(self) -> dict:
        snap = self.brain.snapshot()
        self.rev = snap.rev
        if self.out.exists():
            shutil.rmtree(self.out)
        for d in ("sources", "records", "articles", "originals"):
            (self.out / d).mkdir(parents=True)
        for asset in ("style.css", "site.js"):
            shutil.copyfile(ASSETS / asset, self.out / asset)

        sources = {s["id"]: s for s in (snap.read_json(p) for p in snap.glob("sources/", "/source.json"))}
        passages = {sid: _safe_passages(snap, sid) for sid in sources}
        recs = self.brain.records(snap)
        stale = self.brain.stale_approvals(snap)
        arts = [parse_article(snap.read(p).decode()) for p in snap.glob("articles/", ".md")]
        changes = [snap.read_json(p) for p in snap.glob("changes/", ".json")]
        feedback = [snap.read_json(p) for p in snap.glob("feedback/", ".json")]
        self.sources, self.recs, self.stale, self.arts = sources, recs, stale, {a["id"]: a for a in arts}
        self.texts = {p["id"]: p["text"] for ps in passages.values() for p in ps}
        synth_src = {sid for sid, s in sources.items() if s["origin"]["kind"] == "synthetic_fixture"}

        def ev_sources(r):
            evs = list(r.get("evidence", [])) + list((r.get("agreement") or {}).get("evidence", []))
            return {m.group(1) for ev in evs if (m := schema.PASSAGE_RE.match(ev.get("passage", "")))}

        self.synthetic = {rid for rid, r in recs.items() if ev_sources(r) & synth_src}

        # backlinks: passage or record -> citing items
        back: dict[str, list[str]] = {}
        for r in recs.values():
            for ev in r.get("evidence", []):
                back.setdefault(ev["passage"], []).append(r["id"])
            for t in schema.record_refs(r):
                back.setdefault(t, []).append(r["id"])
        for a in arts:
            for ref in set(schema.CITE_RE.findall(a["body"])):
                back.setdefault(ref, []).append(a["id"])
        self.back = back

        self.build_sources(snap, sources, passages)

        for rid, r in recs.items():
            body = self.record_body(r)
            (self.out / "records" / f"{rid}.html").write_text(page(title_of(r)[:80], body, self.rev, 1, self.section_of(r["kind"])))

        for a in arts:
            status = REVIEW.get(a["status"], (a["status"], "neutral", ""))
            body = f"""<nav class="crumbs" aria-label="Breadcrumb"><a href="../index.html">Home</a> <span aria-hidden="true">›</span> Article</nav>
<p class="kicker">Article</p><h1>{esc(a['title'])}</h1><div class="chips">{chip(status[0], status[1], status[2])}</div>
<p class="lede-note">Small links in the text point to the exact passage or entry each sentence rests on. Hover over one to preview it.</p>
<article class="prose">{self.markdown(a['body'], 1)}</article>{self.backlinks(a['id'], 1)}
<details class="tech"><summary>Technical details</summary><dl><dt>Article ID</dt><dd><code>{esc(a['id'])}</code></dd><dt>Status code</dt><dd><code>{esc(a['status'])}</code></dd><dt>Article revision</dt><dd>{esc(a.get('revision',''))}</dd></dl></details>"""
            (self.out / "articles" / f"{a['id']}.html").write_text(page(a["title"], body, self.rev, 1))

        artefacts_html = self.artefacts_html(snap)
        self.write("index", "Home", self.home(recs, stale, arts, artefacts_html), "index")
        self.write("decisions", "Decisions", self.register_page("decision"), "decisions")
        self.write("questions", "Questions", self.register_page("question"), "questions")
        self.write("risks", "Risks", self.register_page("risk"), "risks")
        self.write("roadmap", "Roadmap", self.roadmap_page(), "roadmap")
        self.write("library", "Everything else", self.library_page(), "library")
        self.write("sources", "Sources", self.sources_page(), "sources")
        self.write("glossary", "Glossary", self.glossary_page(), "glossary")
        self.write("activity", "Activity", self.activity_page(changes, feedback), "")
        self.write("search", "Search", self.search_page(), "", scripts=("search-index.js",))
        self.write_search_index()
        return {"out": str(self.out), "revision": self.rev, "sources": len(sources), "records": len(recs), "articles": len(arts)}

    def write(self, name: str, title: str, body: str, active: str, scripts: tuple = ()) -> None:
        (self.out / f"{name}.html").write_text(page(title, body, self.rev, 0, active, scripts))

    @staticmethod
    def section_of(kind: str) -> str:
        return {"decision": "decisions", "question": "questions", "risk": "risks", "roadmap_item": "roadmap"}.get(kind, "library")

    def backlinks(self, key: str, depth: int, label: str = "Referred to by") -> str:
        items = sorted(set(self.back.get(key, [])))
        if not items:
            return ""
        links = "".join(f'<li><a href="{self.href(i, depth)}">{esc(short(self.ref_title(i), 110))}</a> <span class="meta">{esc(self.ref_kind(i))}</span></li>' for i in items)
        return f'<div class="backlinks"><span class="bl-label">{esc(label)}</span><ul>{links}</ul></div>'

    def ref_title(self, ref: str) -> str:
        if ref in self.recs:
            return title_of(self.recs[ref])
        if ref in self.arts:
            return self.arts[ref]["title"]
        m = schema.PASSAGE_RE.match(ref)
        if m and m.group(1) in self.sources:
            return f"{self.sources[m.group(1)]['title']}, passage {m.group(2)}"
        return ref

    def ref_kind(self, ref: str) -> str:
        if ref in self.recs:
            return kind_name(self.recs[ref]["kind"])
        if ref.startswith("art-"):
            return "Article"
        return "Passage" if schema.PASSAGE_RE.match(ref) else ""

    # ----------------------------------------------------------------------------------
    # Sources
    def build_sources(self, snap, sources: dict, passages: dict) -> None:
        from . import preview as preview_mod

        (self.out / "previews").mkdir()
        for sid, src in sources.items():
            orig_name = f"{sid}{Path(src['filename']).suffix}"
            orig_bytes = _safe_original(snap, src)
            if orig_bytes is not None:
                (self.out / "originals" / orig_name).write_bytes(orig_bytes)
            prev = preview_mod.ensure(self.brain, sid) if self.previews else {"state": "not_applicable"}
            if prev["state"] == "ok":
                shutil.copyfile(preview_mod.previews_dir(self.brain) / sid / "preview.pdf", self.out / "previews" / f"{sid}.pdf")
                preview_html = (f'<p><a href="../previews/{esc(sid)}.pdf">Open the PDF preview</a>. <em>{esc(prev["label"])}</em> '
                                f'Converter: {esc(prev["converter"])}.</p>')
            elif prev["state"] in ("failed", "unavailable"):
                preview_html = f'<p><strong>Preview unavailable:</strong> {esc(prev["reason"])} The original can still be downloaded.</p>'
            else:
                preview_html = ""
            rows = []
            for p in passages[sid]:
                cls = "psg heading" if p["kind"] == "heading" else "psg"
                loc = f", table {p['table']} row {p['row']} column {p['col']}" if p["kind"] == "table_cell" else ""
                rows.append(
                    f'<div class="{cls}" id="p{p["ordinal"]}"><a class="pid" href="#p{p["ordinal"]}" title="{esc(p["id"])}{esc(loc)}">'
                    f'<span class="vh">Passage </span>{p["ordinal"]}{esc(loc)}</a><div class="ptext">{esc(p["text"])}</div>'
                    f"{self.backlinks(p['id'], 1, 'Used as evidence by')}</div>"
                )
            ex = src["extraction"]
            okind = src["origin"]["kind"]
            olabel, otone, otip = ORIGINS.get(okind, (okind.replace("_", " ").capitalize(), "neutral", ""))
            coverage = ex["coverage"]
            cov_plain = "All of the text could be read." if coverage == "complete" else f"Coverage: {coverage}. Some content may be missing from the text below."
            warn = ""
            if okind == "synthetic_fixture":
                warn = '<div class="callout tone-bad" role="note"><strong>Invented test material.</strong> This source was made up for testing. Nothing in it is real.</div>'
            elif okind == "assistant_generated":
                warn = '<div class="callout tone-warn" role="note"><strong>Written by an AI assistant.</strong> Read it as a report to be checked, not as a primary source.</div>'
            limits = "".join(f"<li>{esc(l)}</li>" for l in ex["limits"])
            body = f"""<nav class="crumbs" aria-label="Breadcrumb"><a href="../sources.html">Sources</a> <span aria-hidden="true">›</span> {esc(short(src['title'], 60))}</nav>
<p class="kicker">Source</p><h1>{esc(src['title'])}</h1>
<div class="chips">{chip(olabel, otone, otip)}{chip(f"{ex['passage_count']} passages", "neutral")}{chip("Complete text" if coverage == "complete" else "Partial text", "good" if coverage == "complete" else "warn", cov_plain)}</div>
{warn}
<div class="callout"><p><strong>This is extracted text, not the original document.</strong> It is the text the Brain read out of the file, split into numbered {term("passage", "passages", "../")}. {esc(cov_plain)}</p>
{f'<p>Known limits of the extraction:</p><ul>{limits}</ul>' if limits else ''}
<p><a class="btn" href="../originals/{esc(orig_name)}" download="{esc(src['filename'])}">Download the original ({esc(src['filename'])})</a></p>{preview_html}</div>
<details class="tech"><summary>Technical details</summary><dl><dt>Source ID</dt><dd><code>{esc(sid)}</code></dd><dt>Origin code</dt><dd><code>{esc(okind)}</code></dd>
<dt>Extraction method</dt><dd>{esc(ex['method'])}, coverage <code>{esc(coverage)}</code></dd><dt>SHA-256</dt><dd><code class="wrap">{esc(src['sha256'])}</code></dd><dt>Size</dt><dd>{src['bytes']} bytes</dd></dl></details>
<h2>The text</h2><p class="meta">Passages used as evidence show which entries rely on them. A highlighted passage is the one a link pointed to.</p>
<div class="passages">{''.join(rows)}</div>"""
            (self.out / "sources" / f"{sid}.html").write_text(page(src["title"], body, self.rev, 1, "sources"))

    def sources_page(self) -> str:
        groups: dict[str, list] = {}
        for sid, s in self.sources.items():
            groups.setdefault(s["origin"]["kind"], []).append((sid, s))
        order = ["project_document", "user_supplied", "conversation", "assistant_generated", "synthetic_fixture"]
        parts = ['<p class="kicker">Library</p><h1>Sources</h1>',
                 f'<p class="lede">The conversations, documents and files the Brain has read: {len(self.sources)} in all. Every piece of evidence on this site points back to a numbered passage in one of them.</p>',
                 self.filter_box("sources")]
        for okind in order + sorted(set(groups) - set(order)):
            items = groups.get(okind)
            if not items:
                continue
            label, tone, tip = ORIGINS.get(okind, (okind.replace("_", " ").capitalize(), "neutral", ""))
            lis = "".join(
                f'<li class="rec srow"><a href="sources/{esc(sid)}.html">{esc(s["title"])}</a> <span class="meta">{s["extraction"]["passage_count"]} passages'
                + ("" if s["extraction"]["coverage"] == "complete" else f', {esc(s["extraction"]["coverage"])} text') + "</span></li>"
                for sid, s in sorted(items, key=lambda x: x[1]["title"].lower()))
            parts.append(f'<section class="group" data-group><h2>{esc(label)} <span class="count">{len(items)}</span></h2><p class="meta">{esc(tip)}</p><ul class="plain">{lis}</ul></section>')
        return "\n".join(parts)

    # ----------------------------------------------------------------------------------
    # Records
    def record_body(self, r: dict) -> str:
        rid = r["id"]
        kind = r["kind"]
        sec = self.section_of(kind)
        sec_label = dict(NAV)[sec]
        up = "../"
        parts = [f'<nav class="crumbs" aria-label="Breadcrumb"><a href="../{sec}.html">{esc(sec_label)}</a> <span aria-hidden="true">›</span> {esc(kind_name(kind))}</nav>']
        kicker = kind_name(kind) + (f" · {r['external_id']}" if r.get("external_id") else "")
        parts.append(f'<p class="kicker">{esc(kicker)}</p><h1>{esc(title_of(r))}</h1>')
        parts.append(f'<div class="chips">{state_chip(r)}{review_chip(r)}{self.synth_chip(r)}</div>')
        if rid in self.synthetic:
            parts.append('<div class="callout tone-bad" role="note"><strong>Built from invented test material.</strong> At least one piece of evidence below comes from a source that was made up for testing. Do not read this entry as a real fact.</div>')

        if rid in self.stale:
            parts.append(f'<div class="callout tone-bad" role="alert"><strong>Approval is stale:</strong> {esc("; ".join(self.stale[rid]))}. Treat as unreviewed until reviewed again.</div>')
        if r.get("review_question"):
            parts.append(f'<div class="callout tone-warn"><strong>Question for the owner:</strong> {esc(r["review_question"])}</div>')
        pc = r.get("pending_change")
        if pc:
            rows_html = "".join(f"<li><strong>{esc(f)}</strong>: {esc(json.dumps(r.get(f), ensure_ascii=False))} &rarr; {esc(json.dumps(pc['proposed'].get(f), ensure_ascii=False))}</li>" for f in pc["changed_fields"])
            parts.append(f'<div class="callout tone-warn"><strong>A change is proposed and waiting for the owner</strong> (proposed by {esc(pc["proposed_by"])}). What you see below stays in force until the owner accepts it.<ul>{rows_html}</ul><p>{esc(pc["review_question"])}</p></div>')

        # Where it stands panel
        facts = []
        info = state_info(r)
        if info:
            facts.append((term("state", "Where it stands", up), f"{state_chip(r)} <span class='expl'>{esc(info[2])}</span>"))
        rv = REVIEW.get(r["status"], (r["status"], "neutral", ""))
        facts.append((term("review", "Checked by the owner?", up), f"{review_chip(r)} <span class='expl'>{esc(rv[2])}</span>"))
        if r.get("authority"):
            a = AUTHORITY.get(r["authority"], (r["authority"], ""))
            facts.append((term("authority", "Who decided", up), f"<strong>{esc(a[0])}</strong> <span class='expl'>{esc(a[1])}</span>"))
        if r.get("decided_on"):
            facts.append(("Decided on", esc(nice_date(r["decided_on"]))))
        if r.get("raised_on"):
            facts.append(("Raised on", esc(nice_date(r["raised_on"]))))
        at = ATTRIBUTION_PLAIN.get(r["attribution"], (r["attribution"], schema.ATTRIBUTION.get(r["attribution"], "")))
        facts.append((term("attribution", "Where it comes from", up), f"<strong>{esc(at[0])}</strong> <span class='expl'>{esc(at[1])}</span>"))
        if r.get("likelihood") or r.get("impact"):
            facts.append(("How serious", self.risk_levels(r)))
        if r.get("milestone"):
            facts.append((term("milestone", "Milestone", up), esc(r["milestone"])))
        parts.append('<section class="panel" aria-label="Where it stands"><dl class="facts">' + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in facts) + "</dl></section>")

        # Why
        rat = r["rationale"]
        rp = RATIONALE_PLAIN.get(rat["status"], (rat["status"], ""))
        if rat["status"] == "missing":
            parts.append(f'<h2>Why</h2><div class="callout tone-neutral missing"><strong>Not recorded (explicitly missing).</strong> {esc(rp[1])}</div>')
        else:
            note = "" if rat["status"] == "documented" else f'<p class="meta">{esc(rp[0])}: {esc(rp[1])}</p>'
            parts.append(f'<h2>Why</h2><p class="why-text">{esc(rat.get("text", ""))}</p>{note}')
        if r.get("mitigation"):
            parts.append(f'<h2>How it is being handled</h2><p>{esc(r["mitigation"])}</p>')

        # Details that some kinds carry
        rows = []
        if kind == "definition":
            rows += [("Term", r.get("term")), ("Meaning", r.get("meaning"))]
        if kind == "argument":
            rows.append(("Inference", r["inference"]))
        if kind == "requirement":
            rows.append(("In scope?", {"in_scope": "In scope", "out_of_scope": "Out of scope", "to_be_decided": "To be decided"}.get(r["scope_status"], r["scope_status"])))
        if kind == "estimate":
            rows += [("Value", f"{r['value']} {r['unit'].replace('_', '-')}s"), ("Phase", r["phase"]), ("Scenario", r["scenario"]), ("Type", r["estimate_type"])]
        if kind == "rule":
            rows.append(("Applies to", r["applicability"]))
        if r.get("collection"):
            rows.append(("Collection", r["collection"]))
        if r.get("module"):
            rows.append(("Module", r["module"]))
        if r.get("capabilities"):
            rows.append(("Capabilities", "; ".join(r["capabilities"])))
        if r.get("space_type"):
            rows.append(("Space type", r["space_type"]))
        for key, label in (("inputs", "Inputs"), ("method", "Method"), ("outputs", "Outputs"), ("friction", "Friction")):
            v = r.get(key)
            if v:
                rows.append((label, "; ".join(v) if isinstance(v, list) else v))
        rows.append(("Applies to (scope)", r["scope"]))
        detail = "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in rows)
        if r.get("between"):
            detail += "<dt>Between</dt><dd>" + ", ".join(self.ref_link(t, 1) for t in r["between"]) + "</dd>"
        parts.append(f'<h2>Details</h2><dl class="kv">{detail}</dl>')

        if kind == "argument":
            parts.append("<h2>The argument</h2><p><strong>Because of:</strong></p><ul>" + "".join(f"<li>{self.ref_link(p, 1)}</li>" for p in r["premises"])
                         + f'</ul><p><strong>It concludes:</strong> {self.ref_link(r["conclusion"], 1)}</p>')
        for field, label in (("qualifications", "Things to bear in mind"), ("objections", "Objections")):
            if r.get(field):
                parts.append(f"<h2>{label}</h2><ul class='notes'>" + "".join(f"<li>{esc(q)}</li>" for q in r[field]) + "</ul>")
        if kind == "estimate":
            parts.append(f'<p><strong>For requirement:</strong> {self.ref_link(r["requirement"], 1)}</p>')
        if kind == "rule":
            agr = r["agreement"]
            label = "Agreed" if agr["status"] == "agreed" else "Candidate only (not agreed; not a rule yet)"
            parts.append(f'<h2>Agreement: {esc(label)}</h2>')
            if agr.get("participants"):
                parts.append(f"<p><strong>Participants:</strong> {esc(', '.join(agr['participants']))}</p>")
            if agr.get("authority"):
                parts.append(f"<p><strong>Decision authority:</strong> {esc(agr['authority'])}</p>")
            parts.append(self.evidence_html(agr.get("evidence", [])))

        if r.get("evidence"):
            parts.append(f'<h2>{term("evidence", "Evidence", up)}: the exact words this rests on</h2>')
            parts.append(self.evidence_html(r["evidence"]))
        elif kind not in ("rule",):
            parts.append('<h2>Evidence</h2><div class="callout tone-neutral missing"><strong>No quoted evidence.</strong> This entry does not point to any passage in a source.</div>')

        if r.get("relations"):
            groups: dict[str, list] = {}
            for rel in r["relations"]:
                groups.setdefault(rel["type"], []).append(rel["target"])
            lis = "".join(f'<li><span class="rel">{esc(RELATIONS.get(t, t))}</span><ul>' + "".join(f"<li>{self.ref_link(x, 1)}</li>" for x in xs) + "</ul></li>" for t, xs in groups.items())
            parts.append(f'<h2>Connected entries</h2><ul class="relations">{lis}</ul>')
        if r.get("reviews"):
            parts.append("<h2>Review history</h2><ul>" + "".join(f'<li>{esc(REVIEW.get(v["status"], (v["status"],))[0])} by {esc(v["by"])} on {esc(nice_date(v["at"]))}: {esc(v["note"])}</li>' for v in r["reviews"]) + "</ul>")
        parts.append(self.backlinks(rid, 1))

        tech = [("Entry ID", f"<code>{esc(rid)}</code>"), ("Kind code", f"<code>{esc(kind)}</code>"), ("Review status code", f"<code>{esc(r['status'])}</code>")]
        if r.get("state"):
            tech.append(("State code", f"<code>{esc(r['state'])}</code>"))
        tech.append(("Attribution code", f"<code>{esc(r['attribution'])}</code> ({esc(schema.ATTRIBUTION.get(r['attribution'], ''))})"))
        if r.get("authority"):
            tech.append(("Authority code", f"<code>{esc(r['authority'])}</code>"))
        tech.append(("Rationale status", f"<code>{esc(rat['status'])}</code>"))
        if r.get("space"):
            tech.append(("Space", self.ref_link(r["space"], 1)))
        tech.append(("Record revision", esc(r.get("revision"))))
        for k, label in (("created", "Created"), ("updated", "Updated"), ("last_op", "Last change")):
            if r.get(k):
                tech.append((label, f"<code>{esc(r[k])}</code>"))
        cmd = ""
        if r["status"] == "needs_review" or pc:
            cmd = f'<p>For the owner, to review this entry:</p><pre><code>python3 -m brain review {esc(rid)} accept|reject --note "..."</code></pre>'
        parts.append('<details class="tech"><summary>Technical details</summary><dl>' + "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in tech) + f"</dl>{cmd}</details>")
        return "\n".join(parts)

    def synth_chip(self, r: dict) -> str:
        if r["id"] not in self.synthetic:
            return ""
        return chip("Invented test material", "bad", ORIGINS["synthetic_fixture"][2])

    def risk_levels(self, r: dict) -> str:
        tone = {"high": "bad", "medium": "warn", "low": "neutral"}
        out = []
        for key, label in (("likelihood", "Likelihood"), ("impact", "Impact")):
            if r.get(key):
                out.append(chip(f"{label}: {LEVEL.get(r[key], r[key])}", tone.get(r[key], "neutral")))
        return "".join(out)

    def ref_link(self, ref: str, depth: int) -> str:
        label = self.ref_title(ref)
        k = self.ref_kind(ref)
        meta = ""
        if ref in self.recs:
            info = state_info(self.recs[ref])
            meta = f' <span class="meta">{esc(k)}{(" · " + esc(info[0])) if info else ""}</span>'
        elif k:
            meta = f' <span class="meta">{esc(k)}</span>'
        return f'<a href="{self.href(ref, depth)}">{esc(short(label, 140))}</a>{meta}'

    def evidence_html(self, evidence: list) -> str:
        # Group identical quotes (the same words captured in two versions of a session).
        groups: list[tuple[str, list[dict]]] = []
        index: dict[str, int] = {}
        for ev in evidence:
            quote = ev.get("quote") or self.texts.get(ev["passage"], "")
            key = " ".join(quote.split()).lower()
            if key in index:
                groups[index[key]][1].append(ev)
            else:
                index[key] = len(groups)
                groups.append((quote, [ev]))
        out = []
        for quote, evs in groups:
            first = evs[0]
            src_line = self.passage_line(first["passage"])
            also = ""
            if len(evs) > 1:
                also = '<p class="also">Also found in: ' + ", ".join(self.passage_line(e["passage"], compact=True) for e in evs[1:]) + "</p>"
            notes = "".join(f'<p class="ev-note">{esc(e["note"])}</p>' for e in evs if e.get("note"))
            q = f"<blockquote><p>{esc(quote)}</p></blockquote>" if quote else '<p class="meta">The quoted passage is not available in this snapshot.</p>'
            out.append(f'<figure class="evidence">{q}<figcaption>{src_line}</figcaption>{also}{notes}</figure>')
        return "".join(out)

    def passage_line(self, ref: str, compact: bool = False) -> str:
        m = schema.PASSAGE_RE.match(ref)
        if not m:
            return f'<a href="{self.href(ref, 1)}">{esc(ref)}</a>'
        sid, n = m.group(1), m.group(2)
        src = self.sources.get(sid)
        title = src["title"] if src else sid
        link = f'<a href="{self.href(ref, 1)}" title="{esc(ref)}">{esc(short(title, 80))}, passage {esc(n)}</a>'
        if compact or not src:
            return link
        okind = src["origin"]["kind"]
        label, tone, tip = ORIGINS.get(okind, (okind, "neutral", ""))
        return f"From {link} {chip(label, tone, tip)}"

    # ----------------------------------------------------------------------------------
    # Listing pages
    def card(self, r: dict, depth: int = 0) -> str:
        up = "../" * depth
        rat = r["rationale"]
        if rat["status"] == "missing":
            why = '<p class="why missing">No reason recorded</p>'
        else:
            why = f'<p class="why"><span class="why-l">Why:</span> {esc(short(rat.get("text", ""), 200))}</p>'
        facts = []
        if r.get("external_id"):
            facts.append(f'<span class="xid">{esc(r["external_id"])}</span>')
        if r.get("decided_on"):
            facts.append(f"Decided {esc(nice_date(r['decided_on']))}")
        if r.get("raised_on"):
            facts.append(f"Raised {esc(nice_date(r['raised_on']))}")
        if r.get("authority"):
            facts.append(esc(AUTHORITY.get(r["authority"], (r["authority"],))[0]))
        n = len(r.get("evidence", []))
        facts.append(f"{n} quote{'s' if n != 1 else ''} as evidence" if n else "No quoted evidence")
        extra = ""
        if r["kind"] == "risk":
            extra = f'<div class="chips small">{self.risk_levels(r)}</div>'
        return (f'<article class="card rec"><div class="chips">{state_chip(r)}{review_chip(r)}{self.synth_chip(r)}</div>'
                f'<h3><a href="{up}records/{esc(r["id"])}.html">{esc(short(title_of(r), 260))}</a></h3>{extra}{why}'
                f'<p class="facts">{" · ".join(facts)}</p></article>')

    def filter_box(self, what: str) -> str:
        return (f'<div class="filter js-only"><label for="filter">Filter these {esc(what)}</label>'
                f'<input id="filter" type="search" data-filter placeholder="Type a word to narrow the list" autocomplete="off">'
                f'<p class="meta" data-filter-status aria-live="polite"></p></div>')

    def state_summary(self, items: list, kind: str, links: bool = True) -> str:
        counts: dict[str, int] = {}
        for r in items:
            if disp_state(r):
                counts[disp_state(r)] = counts.get(disp_state(r), 0) + 1
        order = STATE_ORDER.get(kind, sorted(counts))
        out = []
        for st in order + sorted(set(counts) - set(order)):
            if st in counts:
                lab, tone, tip = STATES.get((kind, st), (st, "neutral", ""))
                tag = f'a href="#st-{esc(st)}"' if links else "div"
                out.append(f'<{tag} class="stat tone-{tone}"><span class="n">{counts[st]}</span><span class="l">{esc(lab)}</span></{tag.split()[0]}>')
        return f'<div class="stats">{"".join(out)}</div>' if out else ""

    def unchecked_note(self, items: list) -> str:
        n = sum(1 for r in items if r["status"] == "draft")
        if not n:
            return ""
        return (f'<p class="callout tone-neutral honesty"><strong>{n} of {len(items)}</strong> are {term("review", "not yet checked", "")} by the owner. '
                "They were captured automatically from the sources and are shown as they were captured.</p>")

    def register_page(self, kind: str) -> str:
        items = [r for r in self.recs.values() if r["kind"] == kind]
        singular, plural, blurb = KINDS[kind]
        intros = {
            "decision": "What was decided, who decided it, and why. Each decision links to the exact words it came from.",
            "question": "What is still open, and what has been answered. Open questions are the things the project has not settled yet.",
            "risk": "What could go wrong, how likely it is, how serious it would be, and what is being done about it.",
        }
        parts = [f'<p class="kicker">Register</p><h1>{esc(plural)}</h1><p class="lede">{esc(intros.get(kind, blurb))}</p>',
                 self.state_summary(items, kind), self.unchecked_note(items), self.filter_box(plural.lower())]
        groups: dict[str, list] = {}
        for r in items:
            groups.setdefault(disp_state(r) or "", []).append(r)
        order = STATE_ORDER.get(kind, [])
        for st in order + sorted(set(groups) - set(order)):
            rs = groups.get(st)
            if not rs:
                continue
            if kind == "risk":
                score = {"high": 3, "medium": 2, "low": 1}
                rs.sort(key=lambda r: (-(score.get(r.get("likelihood"), 0) * score.get(r.get("impact"), 0)), title_of(r)))
            elif kind == "decision":
                rs.sort(key=lambda r: (r.get("decided_on") or "", r["id"]), reverse=True)
            else:
                rs.sort(key=lambda r: (r.get("raised_on") or "", r["id"]), reverse=True)
            lab, tone, tip = STATES.get((kind, st), (st or "No state", "neutral", ""))
            parts.append(f'<section class="group" data-group id="st-{esc(st)}"><h2>{chip(lab, tone)} <span class="count">{len(rs)}</span></h2>'
                         f'<p class="meta">{esc(tip)}</p><div class="cards">{"".join(self.card(r) for r in rs)}</div></section>')
        return "\n".join(parts)

    def milestones(self) -> list[tuple[str, dict | None, list]]:
        items = [r for r in self.recs.values() if r["kind"] == "roadmap_item"]
        ms_re = re.compile(r"^rmp-(m\d+)$")
        heads = {ms_re.match(r["id"]).group(1).upper(): r for r in items if ms_re.match(r["id"])}
        by: dict[str, list] = {}
        for r in items:
            if ms_re.match(r["id"]):
                continue
            by.setdefault(r.get("milestone") or "", []).append(r)
        keys = sorted(set(heads) | {k for k in by if k}, key=lambda k: int(re.sub(r"\D", "", k) or 99))
        out = [(k, heads.get(k), by.get(k, [])) for k in keys]
        if by.get(""):
            out.append(("", None, by[""]))
        return out

    def roadmap_page(self) -> str:
        items = [r for r in self.recs.values() if r["kind"] == "roadmap_item" and not re.match(r"^rmp-m\d+$", r["id"])]
        parts = ['<p class="kicker">Register</p><h1>Roadmap</h1>',
                 '<p class="lede">The plan, milestone by milestone, from M0 to M8. Each milestone shows how much of its work is done.</p>',
                 self.timeline(), self.state_summary(items, "roadmap_item", links=False), self.unchecked_note(items), self.filter_box("roadmap items")]
        order = STATE_ORDER["roadmap_item"]
        for key, head, rs in self.milestones():
            done = sum(1 for r in rs if r.get("state") == "done")
            rs = sorted(rs, key=lambda r: (order.index(r["state"]) if r.get("state") in order else 9, r["id"]))
            if head:
                htitle = title_of(head)
                name, _, rest = htitle.partition(":")
                name = re.sub(rf"^{key}\s+", "", name.strip())
                header = (f'<h2 id="ms-{esc(key.lower())}"><span class="ms-key">{esc(key)}</span> <a href="records/{esc(head["id"])}.html">{esc(name)}</a> {state_chip(head)}</h2>'
                          f'<p class="ms-desc">{esc(short(_cap(rest.strip() or htitle), 320))}</p>')
            elif key:
                header = f'<h2 id="ms-{esc(key.lower())}"><span class="ms-key">{esc(key)}</span></h2>'
            else:
                header = '<h2 id="ms-none">Not yet placed in a milestone</h2>'
            progress = ""
            if rs:
                pct = round(100 * done / len(rs))
                progress = (f'<div class="progress" role="img" aria-label="{done} of {len(rs)} items done"><span style="width:{pct}%"></span></div>'
                            f'<p class="meta">{done} of {len(rs)} items done</p>')
            cards = f'<div class="cards">{"".join(self.card(r) for r in rs)}</div>' if rs else '<p class="meta">No separate items recorded for this milestone.</p>'
            parts.append(f'<section class="group milestone" data-group>{header}{progress}{cards}</section>')
        return "\n".join(parts)

    def timeline(self, base: str = "") -> str:
        lis = []
        for key, head, _ in self.milestones():
            if not head or not key:
                continue
            info = state_info(head)
            name = re.sub(rf"^{key}\s+", "", title_of(head).partition(":")[0].strip())
            tone = info[1] if info else "neutral"
            lis.append(f'<li class="tone-{tone}"><a href="{base}#ms-{esc(key.lower())}"><span class="ms-key">{esc(key)}</span><span class="ms-name">{esc(short(name, 40))}</span>'
                       f'<span class="ms-state">{esc(info[0] if info else "")}</span></a></li>')
        return f'<ol class="timeline" aria-label="Milestones">{"".join(lis)}</ol>' if lis else ""

    LIBRARY_ORDER = ["issue", "assumption", "lesson", "requirement", "component", "dependency", "conflict", "convention",
                     "process", "rule", "claim", "argument", "definition", "estimate", "space"]

    def library_page(self) -> str:
        by: dict[str, list] = {}
        for r in self.recs.values():
            if r["kind"] not in ("decision", "question", "risk", "roadmap_item"):
                by.setdefault(r["kind"], []).append(r)
        kinds = [k for k in self.LIBRARY_ORDER if k in by] + sorted(set(by) - set(self.LIBRARY_ORDER))
        jump = "".join(f'<li><a href="#k-{k}">{esc(kind_name(k, True))}</a> <span class="count">{len(by[k])}</span></li>' for k in kinds)
        parts = ['<p class="kicker">Registers</p><h1>Everything else</h1>',
                 '<p class="lede">Issues, assumptions, lessons, requirements, the parts of the system and the rest of what the Brain knows about itself.</p>',
                 f'<nav class="jump" aria-label="Kinds of entry"><ul>{jump}</ul></nav>', self.filter_box("entries")]
        for k in kinds:
            rs = by[k]
            order = STATE_ORDER.get(k, [])
            rs.sort(key=lambda r: (order.index(r["state"]) if r.get("state") in order else 9, title_of(r).lower()))
            summary = ""
            counts: dict[str, int] = {}
            for r in rs:
                if r.get("state"):
                    counts[r["state"]] = counts.get(r["state"], 0) + 1
            if counts:
                summary = "".join(chip(f"{n} {STATES.get((k, st), (st,))[0].lower()}", STATES.get((k, st), (st, 'neutral'))[1]) for st, n in sorted(counts.items(), key=lambda x: -x[1]))
            parts.append(f'<section class="group" data-group id="k-{k}"><details open><summary><h2>{esc(kind_name(k, True))} <span class="count">{len(rs)}</span></h2></summary>'
                         f'<p class="meta">{esc(KINDS.get(k, ("", "", ""))[2])}</p><div class="chips">{summary}</div>'
                         f'<div class="cards">{"".join(self.card(r) for r in rs)}</div></details></section>')
        return "\n".join(parts)

    # ----------------------------------------------------------------------------------
    def home(self, recs: dict, stale: dict, arts: list, artefacts_html: str) -> str:
        allr = list(recs.values())
        total = len(allr)
        n = lambda pred: sum(1 for r in allr if pred(r))  # noqa: E731
        checked = n(lambda r: r["status"] in ("accepted", "rejected"))
        waiting = n(lambda r: r["status"] == "needs_review")
        unchecked = n(lambda r: r["status"] == "draft")
        replaced = n(lambda r: r["status"] == "superseded")
        no_reason = n(lambda r: r["rationale"]["status"] == "missing")
        defaults = n(lambda r: r.get("authority") == "working_default")
        unverified = n(lambda r: r["kind"] == "assumption" and r.get("state") == "unverified")
        open_conf = [r for r in allr if r["kind"] == "conflict" and r.get("state") == "open"]

        def pct(x):
            return f"{(100 * x / total):.2f}" if total else "0"

        def kc(kind, state=None):
            return n(lambda r: r["kind"] == kind and not (kind == "roadmap_item" and re.match(r"^rmp-m\d+$", r["id"])) and (state is None or disp_state(r) == state))

        synth = len(self.synthetic)
        synth_srcs = sum(1 for s in self.sources.values() if s["origin"]["kind"] == "synthetic_fixture")

        tiles = [
            ("decisions", "Decisions", kc("decision"), f"{kc('decision', 'accepted')} decided by the owner, {kc('decision', 'working_default')} working defaults, {kc('decision', 'superseded')} replaced", "What was decided, by whom, and why."),
            ("questions", "Open questions", kc("question", "open"), f"of {kc('question')} questions; {kc('question', 'answered')} answered", "What the project has not settled yet."),
            ("risks", "Open risks", kc("risk", "open"), f"{kc('risk', 'mitigating')} more being reduced, of {kc('risk')} in all", "What could go wrong."),
            ("roadmap", "Roadmap items done", kc("roadmap_item", "done"), f"of {kc('roadmap_item')}; {kc('roadmap_item', 'in_progress')} in progress", "The plan, milestone by milestone."),
        ]
        tiles_html = "".join(f'<a class="tile" href="{k}.html"><span class="tile-n">{v}</span><span class="tile-t">{esc(t)}</span><span class="tile-s">{esc(s)}</span><span class="tile-d">{esc(d)}</span></a>' for k, t, v, s, d in tiles)

        bar = (f'<div class="bar-stack" role="img" aria-label="{checked} checked, {waiting} waiting for review, {unchecked} not yet checked, {replaced} replaced">'
               f'<span class="seg tone-good" style="width:{pct(checked)}%"></span><span class="seg tone-warn" style="width:{pct(waiting)}%"></span>'
               f'<span class="seg tone-neutral" style="width:{pct(unchecked)}%"></span><span class="seg tone-muted" style="width:{pct(replaced)}%"></span></div>'
               f'<ul class="legend"><li>{chip(f"{checked} checked by the owner", "good")}</li><li>{chip(f"{waiting} waiting for review", "warn")}</li>'
               f'<li>{chip(f"{unchecked} not yet checked", "neutral")}</li>' + (f'<li>{chip(f"{replaced} replaced", "neutral")}</li>' if replaced else "") + "</ul>")

        gaps = [
            (no_reason, f"entries have {term('rationale', 'no recorded reason', '')}"),
            (defaults, f"decisions are only {term('working_default', 'working defaults', '')}, not the owner's explicit choice"),
            (unverified, "assumptions have not been checked yet"),
            (len(open_conf), "conflicts between sources are still unresolved"),
            (len(stale), f"{term('stale', 'approvals have gone stale', '')}"),
            (synth, "entries rest on invented test material"),
        ]
        gaps_html = "".join(f"<li><strong>{v}</strong> {t}</li>" for v, t in gaps)

        attention = []
        review = [r for r in allr if r["status"] == "needs_review" or r.get("pending_change")]
        attention.append(f"<h3>Waiting for the owner's review ({len(review)})</h3>")
        if review:
            attention.append('<ul class="plain">' + "".join(
                f'<li><a href="records/{esc(r["id"])}.html">{esc(short(title_of(r), 160))}</a><p class="meta">Question: {esc((r.get("pending_change") or {}).get("review_question") or r.get("review_question", ""))}</p></li>' for r in review) + "</ul>")
        else:
            attention.append('<p class="meta">Nothing is waiting for review.</p>')
        if stale:
            attention.append(f"<h3>Stale approvals ({len(stale)})</h3><ul class=\"plain\">" + "".join(
                f'<li><a href="records/{esc(rid)}.html">{esc(short(self.ref_title(rid), 160))}</a><p class="meta">{esc("; ".join(rs))}</p></li>' for rid, rs in stale.items()) + "</ul>")
        if open_conf:
            attention.append(f"<h3>Unresolved conflicts ({len(open_conf)})</h3><ul class=\"plain\">" + "".join(
                f'<li><a href="records/{esc(r["id"])}.html">{esc(short(title_of(r), 160))}</a></li>' for r in open_conf) + "</ul>")

        recent = sorted((r for r in allr if r["kind"] == "decision" and r.get("decided_on")), key=lambda r: (r["decided_on"], r["id"]), reverse=True)[:6]
        recent_html = "".join(self.card(r) for r in recent)

        current = [(k, h) for k, h, _ in self.milestones() if h and h.get("state") == "in_progress"]
        now = ""
        if current:
            k, h = current[0]
            name = re.sub(rf"^{k}\s+", "", title_of(h).partition(":")[0].strip())
            now = f'<p class="now">Now working on <a href="roadmap.html#ms-{esc(k.lower())}"><strong>{esc(k)}: {esc(name)}</strong></a>.</p>'

        art_list = "".join(f'<li><a href="articles/{esc(a["id"])}.html">{esc(a["title"])}</a> {chip(*REVIEW.get(a["status"], (a["status"], "neutral", ""))[:2])}</li>' for a in arts)

        return f"""<section class="hero"><p class="kicker">Welcome</p><h1>The Brain</h1>
<p class="lede">A personal knowledge system that remembers <strong>what was decided, why, and where each fact came from</strong>.</p>
<p>Almost everything here was captured from real conversations and documents about building the Brain itself.{f' The exception: {synth} entries come from {synth_srcs} sources of invented test material, and are labelled as such wherever they appear.' if synth else ''} Each entry links to the {term("evidence", "exact words", "")} it rests on, so you never have to take it on trust. It also says plainly how sure it is.</p>
{now}</section>
<section aria-labelledby="h-explore"><h2 id="h-explore">Start here</h2><div class="tiles">{tiles_html}</div>
<p class="more">Also: <a href="library.html">issues, lessons, assumptions and everything else</a> · <a href="sources.html">the {len(self.sources)} sources</a> · <a href="glossary.html">glossary</a> · <a href="activity.html">recent activity</a></p></section>
<div class="two"><section class="panel sure" aria-labelledby="h-sure"><h2 id="h-sure">How sure are we?</h2>
<p>The Brain holds <strong>{total} entries</strong>. Most were captured automatically and <strong>{unchecked} have not yet been checked by the owner</strong>. They are useful notes with their evidence attached, not confirmed facts.</p>
{bar}<h3>Known gaps, shown on purpose</h3><ul class="gaps">{gaps_html}</ul></section>
<section class="panel" aria-labelledby="h-att"><h2 id="h-att">Needs attention</h2>{''.join(attention)}</section></div>
<section aria-labelledby="h-roadmap"><h2 id="h-roadmap">Where the project is</h2>{self.timeline("roadmap.html")}</section>
<section aria-labelledby="h-recent"><h2 id="h-recent">Most recent decisions</h2><div class="cards">{recent_html}</div><p class="more"><a href="decisions.html">All {kc('decision')} decisions</a></p></section>
<section aria-labelledby="h-read"><h2 id="h-read">How to read an entry</h2><div class="explain">
<div class="card"><h3>Where it stands</h3><p>Every entry shows its state in words and with a symbol: {chip("Decided", "good")} {chip("Open", "bad")} {chip("In progress", "warn")}.</p></div>
<div class="card"><h3>Has anyone checked it?</h3><p>A second label says whether the owner reviewed the record: {chip("Not yet checked", "neutral")} {chip("Checked by the owner", "good")}. A decision can be decided and still be an unchecked note of that decision.</p></div>
<div class="card"><h3>The evidence</h3><p>Quotes show the exact words from a source, with where they came from. Sources written by an AI assistant or invented for testing are labelled as such.</p></div>
</div></section>
<section aria-labelledby="h-more"><h2 id="h-more">Articles and generated files</h2><ul class="plain">{art_list}</ul>{artefacts_html}</section>"""

    def artefacts_html(self, snap) -> str:
        defs = [snap.read_json(pth) for pth in snap.glob("artefacts/", ".json")]
        if not defs:
            return ""
        from .artefacts import default_exports

        (self.out / "artefacts").mkdir(exist_ok=True)
        items = []
        for d in defs:
            exp = default_exports() / d["id"]
            man = json.loads((exp / "manifest.json").read_text()) if (exp / "manifest.json").exists() else None
            last = (man or {}).get("last_valid")
            links = ""
            tech = ""
            if last:
                for ext in ("xlsx", "pdf"):
                    f = exp / f"{d['id']}.{ext}"
                    if f.exists():
                        shutil.copyfile(f, self.out / "artefacts" / f.name)
                        links += f' <a class="btn small" href="artefacts/{esc(f.name)}">{ext.upper()}</a>'
                behind = last["revision"] != self.rev
                state = (chip("Older than the current snapshot", "warn", "Built from an earlier snapshot; entries may have changed since.") if behind
                         else chip("Up to date", "good"))
                tech = (f"Rendered from revision <code>{esc(last['revision'][:12])}</code>; checks: {esc(', '.join(f'{k} {v}' for k, v in last['checks'].items()))}."
                        + (f" To refresh: <code>brain render {esc(d['id'])}</code>." if behind else ""))
            else:
                state = chip("Not produced yet", "neutral")
                tech = f"To produce it: <code>brain render {esc(d['id'])}</code>."
            if man and man.get("pending"):
                state += chip("Last attempt failed", "bad")
                tech += f' <strong>Last render failed</strong> for revision <code>{esc(man["pending"]["revision"][:12])}</code>: {esc(man["pending"]["error"][:200])}'
            items.append(f'<li class="card"><strong>{esc(d["title"])}</strong>{links}<div class="chips">{state}</div>'
                         f'<p class="meta">{term("artefact", "Generated from entries", "")}, not an authority in its own right.</p>'
                         f'<details class="tech"><summary>Technical details</summary><p>{tech}</p></details></li>')
        return f'<h3>Generated files ({len(defs)})</h3><ul class="plain">{"".join(items)}</ul>'

    def activity_page(self, changes: list, feedback: list) -> str:
        changes = sorted(changes, key=lambda c: c.get("recorded", ""), reverse=True)
        rows = "".join(
            f'<li><p>{esc(c.get("summary", "") or "(no summary)")}</p><p class="meta">{esc(nice_date(c.get("recorded", "")))} · by {esc(c.get("actor", {}).get("kind", "unknown"))}</p>'
            f'<details class="tech"><summary>Technical details</summary><p>Change <code>{esc(c["op_id"])}</code>, recorded <code>{esc(c.get("recorded", ""))}</code>, '
            f'authority {esc(c["authority"]["writer_id"])}/{c["authority"]["generation"]}</p></details></li>' for c in changes[:40])
        fb = ("".join(f'<li>{esc(f["text"])} <span class="meta">{esc(f["state"])}; about {", ".join(map(esc, f["targets"]))}</span></li>' for f in feedback)
              if feedback else '<li class="meta">No feedback has been recorded.</li>')
        return f"""<p class="kicker">History</p><h1>Recent activity</h1>
<p class="lede">The Brain never edits in place: every change is recorded with who made it and when. These are the {min(40, len(changes))} most recent of {len(changes)} changes.</p>
<ul class="plain activity">{rows}</ul><h2>Feedback ({len(feedback)})</h2><ul class="plain">{fb}</ul>"""

    def glossary_page(self) -> str:
        parts = ['<p class="kicker">Help</p><h1>Glossary</h1>',
                 '<p class="lede">The words this site uses, in plain language. The codes in brackets are what the Brain stores; you will only see them under "Technical details".</p>',
                 '<nav class="jump" aria-label="Glossary sections"><ul><li><a href="#gl-basics">Basics</a></li><li><a href="#gl-review">Checked by the owner?</a></li>'
                 '<li><a href="#gl-authority">Who decided</a></li><li><a href="#gl-origin">Where things come from</a></li><li><a href="#gl-kinds">Kinds of entry</a></li>'
                 '<li><a href="#gl-states">Where it stands</a></li><li><a href="#gl-project">Project vocabulary</a></li></ul></nav>']
        parts.append('<h2 id="gl-basics">Basics</h2><dl class="glossary">' + "".join(f'<dt id="g-{k}">{esc(t)}</dt><dd>{esc(d)}</dd>' for k, (t, d) in TERMS.items()) + "</dl>")
        parts.append('<h2 id="gl-review">Checked by the owner?</h2><dl class="glossary">' + "".join(f"<dt>{chip(l, t)} <code>{esc(k)}</code></dt><dd>{esc(d)}</dd>" for k, (l, t, d) in REVIEW.items()) + "</dl>")
        parts.append('<h2 id="gl-authority">Who decided</h2><dl class="glossary">' + "".join(f"<dt>{esc(l)} <code>{esc(k)}</code></dt><dd>{esc(d)}</dd>" for k, (l, d) in AUTHORITY.items()) + "</dl>")
        parts.append('<h2 id="gl-origin">Where things come from</h2><h3>Entries</h3><dl class="glossary">' + "".join(f"<dt>{esc(l)} <code>{esc(k)}</code></dt><dd>{esc(d)}</dd>" for k, (l, d) in ATTRIBUTION_PLAIN.items()) + "</dl>"
                     + '<h3>Reasons</h3><dl class="glossary">' + "".join(f"<dt>{esc(l)} <code>{esc(k)}</code></dt><dd>{esc(d)}</dd>" for k, (l, d) in RATIONALE_PLAIN.items()) + "</dl>"
                     + '<h3>Sources</h3><dl class="glossary">' + "".join(f"<dt>{chip(l, t)} <code>{esc(k)}</code></dt><dd>{esc(d)}</dd>" for k, (l, t, d) in ORIGINS.items()) + "</dl>")
        parts.append('<h2 id="gl-kinds">Kinds of entry</h2><dl class="glossary">' + "".join(f'<dt>{esc(s)} <code>{esc(k)}</code></dt><dd>{esc(d)}</dd>' for k, (s, p, d) in KINDS.items()) + "</dl>")
        st = []
        for k in KINDS:
            rows = [(s, v) for (kk, s), v in STATES.items() if kk == k]
            if rows:
                st.append(f"<h3>{esc(KINDS[k][1])}</h3><dl class='glossary'>" + "".join(f"<dt>{chip(v[0], v[1])} <code>{esc(s)}</code></dt><dd>{esc(v[2])}</dd>" for s, v in rows) + "</dl>")
        parts.append('<h2 id="gl-states">Where it stands</h2>' + "".join(st))
        defs = sorted((r for r in self.recs.values() if r["kind"] == "definition"), key=lambda r: str(r.get("term", "")).lower())
        parts.append('<h2 id="gl-project">Project vocabulary</h2><p class="meta">Terms defined inside the Brain itself. Like other entries, most are not yet checked by the owner.</p><dl class="glossary">'
                     + "".join(f'<dt><a href="records/{esc(r["id"])}.html">{esc(r.get("term", r["id"]))}</a> {review_chip(r)}</dt><dd>{esc(r.get("meaning", ""))}</dd>' for r in defs) + "</dl>")
        return "\n".join(parts)

    def search_page(self) -> str:
        return """<p class="kicker">Search</p><h1>Search the Brain</h1>
<form class="bigsearch" action="search.html" role="search"><label for="q">What are you looking for?</label><input id="q" name="q" type="search" placeholder="For example: approvals, roadmap, embeddings" autocomplete="off"></form>
<p class="meta" id="search-status" aria-live="polite">Searches the titles and text of every entry, article and source title. Passages inside sources are not searched here.</p>
<ol class="results" id="search-results"></ol>
<noscript><p>Search needs JavaScript. You can still browse <a href="decisions.html">decisions</a>, <a href="questions.html">questions</a>, <a href="risks.html">risks</a> and <a href="library.html">everything else</a>.</p></noscript>"""

    def write_search_index(self) -> None:
        idx = []
        for r in self.recs.values():
            info = state_info(r)
            text = " ".join([r.get("statement", "") or "", r.get("meaning", "") or "", (r["rationale"].get("text") or ""), " ".join(r.get("qualifications", [])), r.get("external_id", "") or ""])
            idx.append({"t": short(title_of(r), 200), "k": kind_name(r["kind"]), "s": info[0] if info else "", "tone": info[1] if info else "",
                        "c": REVIEW.get(r["status"], (r["status"],))[0] + (" · Invented test material" if r["id"] in self.synthetic else ""), "u": f"records/{r['id']}.html", "x": short(text, 900), "id": r["id"]})
        for a in self.arts.values():
            idx.append({"t": a["title"], "k": "Article", "s": "", "tone": "", "c": "", "u": f"articles/{a['id']}.html", "x": "", "id": a["id"]})
        for sid, s in self.sources.items():
            idx.append({"t": s["title"], "k": "Source", "s": ORIGINS.get(s["origin"]["kind"], (s["origin"]["kind"],))[0], "tone": "", "c": "",
                        "u": f"sources/{sid}.html", "x": "", "id": sid})
        (self.out / "search-index.js").write_text("window.BRAIN_INDEX=" + json.dumps(idx, ensure_ascii=False, separators=(",", ":")) + ";\n")

    # ----------------------------------------------------------------------------------
    def markdown(self, text: str, depth: int) -> str:
        out, para, items, list_tag = [], [], [], None

        def inline(s: str) -> str:
            s = esc(s)
            n = [0]

            def cite(m):
                ref = m.group(1)
                n[0] += 1
                label = ref if not schema.PASSAGE_RE.match(ref) else ref.split(":")[1]
                tip = getattr(self, "texts", {}).get(ref) if schema.PASSAGE_RE.match(ref) else None
                where = self.ref_title(ref) if hasattr(self, "recs") else ref
                title = f"{where}: {short(tip, 200)}" if tip else where
                return f'<sup class="cite"><a href="{self.href(ref, depth)}" title="{esc(title)}">[{esc(label)}]</a></sup>'

            s = schema.CITE_RE.sub(cite, s)
            s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
            s = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<em>\1</em>", s)
            s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
            s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', s)
            return s

        def flush():
            nonlocal para, items, list_tag
            if para:
                out.append(f"<p>{inline(' '.join(para))}</p>")
                para = []
            if items:
                out.append(f"<{list_tag}>" + "".join(f"<li>{inline(i)}</li>" for i in items) + f"</{list_tag}>")
                items, list_tag = [], None

        for line in text.splitlines():
            if m := re.match(r"(#{1,6})\s+(.*)", line):
                flush()
                lvl = min(len(m.group(1)) + 1, 6)
                out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
            elif m := re.match(r"\s*[-*]\s+(.*)", line):
                if para or list_tag == "ol":
                    flush()
                list_tag = "ul"
                items.append(m.group(1))
            elif m := re.match(r"\s*\d+\.\s+(.*)", line):
                if para or list_tag == "ul":
                    flush()
                list_tag = "ol"
                items.append(m.group(1))
            elif not line.strip():
                flush()
            elif items:
                items[-1] += " " + line.strip()
            else:
                para.append(line.strip())
        flush()
        return "\n".join(out)


def check_links(out: Path) -> list[str]:
    """Verify every internal link and #pN anchor in the generated site resolves."""
    out = Path(out)
    anchors: dict[Path, set[str]] = {}
    problems = []
    pages = list(out.rglob("*.html"))
    for p in pages:
        anchors[p.resolve()] = set(re.findall(r'id="([^"]+)"', p.read_text()))
    for p in pages:
        for href in re.findall(r'href="([^"]+)"', p.read_text()):
            if href.startswith(("http://", "https://", "#")):
                if href.startswith("#") and href[1:] not in anchors[p.resolve()]:
                    problems.append(f"{p.relative_to(out)}: missing anchor {href}")
                continue
            target, _, frag = html.unescape(href).partition("#")
            t = (p.parent / target).resolve()
            if not t.exists():
                problems.append(f"{p.relative_to(out)}: missing {target}")
            elif frag and frag not in anchors.get(t, set()):
                problems.append(f"{p.relative_to(out)}: missing anchor {target}#{frag}")
    return problems


def build(brain: Brain, out: Path, previews: bool = True) -> dict:
    res = SiteBuilder(brain, out, previews).build()
    res["link_problems"] = check_links(out)
    return res


__all__ = ["build", "check_links", "json"]


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _safe_passages(snap, sid: str) -> list[dict]:
    try:
        return read_passages(snap, sid)
    except SealError:
        return []


def _safe_original(snap, src: dict) -> bytes | None:
    try:
        return read_original(snap, src)
    except SealError:
        return None
