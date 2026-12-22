"""Build the benchmark Brain store from the corpus, through the real governed service.

Curation level ("explicit-marker curation"): the loader reads only the corpus files
(never the ground truth or the questions) and creates records only where a document
states something in an explicit, structured way that a diligent curator would capture
without interpretation:

- decision memos (Decision ID, Topic, Supersedes, Decision and Rationale sections)
- "Actions and decisions" bullets in meeting notes and steering minutes that begin
  with Decision:, Assumption updated:, Dependency added:, Dependency removed:,
  Renamed: or Confirmed:
- assumption log rows (one assumption record per programme and assumption, with a new
  superseding version whenever a later log shows a different value)
- the component register and component specifications (owner and "Depends on" lists)

Facts stated only in prose (a change announced in chat, a reason given in steering
minutes, two sources quietly disagreeing, an assumption revised in discussion without
a marker) are left as searchable passages. Every record cites the passage that states
it. CSV files are converted to Markdown with one block per row before adding, because
the Brain has no CSV extractor yet; the conversion is labelled in the source note.
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from ..service import Brain, _norm

ACTOR = {"kind": "agent", "name": "benchmark-loader"}
# Decisions in the synthetic corpus are made by its fictional authors, not the Brain's user,
# so they are working_default: D-048 reserves user_stated for the user's own words.
DATE_RE = re.compile(r"(\d{4}-\d{2}(?:-\d{2})?)")


def _slug(s: str, limit: int = 50) -> str:
    out = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return out[:limit].strip("-")


def _scope(prog: str | None) -> str:
    return f"Synthetic benchmark organisation, {prog} programme" if prog else "Synthetic benchmark organisation"


def corpus_files(corpus_dir: Path) -> list[tuple[str, Path]]:
    """All corpus documents in date order, with the date each one carries."""
    out = []
    for p in sorted(Path(corpus_dir).rglob("*")):
        if not p.is_file() or p.suffix not in (".md", ".csv"):
            continue
        date = None
        if p.suffix == ".md":
            m = re.search(r"^Date: (\d{4}-\d{2}-\d{2})$", p.read_text(), re.M)
            date = m.group(1) if m else None
        if not date:
            m = DATE_RE.findall(p.stem)
            date = (m[-1] + "-01")[:10] if m else "0000-00-00"
        out.append((date, p))
    out.sort(key=lambda t: (t[0], str(t[1])))
    return out


def csv_to_markdown(text: str, title: str, date: str) -> str:
    rows = [ln for ln in text.splitlines() if ln and not ln.startswith("#")]
    reader = list(csv.reader(io.StringIO("\n".join(rows))))
    header, body = reader[0], reader[1:]
    lines = [f"# {title}", "", "> SYNTHETIC BENCHMARK DATA. Invented; not a real organisation.", "", f"Date: {date}",
             "Type: spreadsheet (CSV converted to one block per row)", ""]
    for row in body:
        lines.append("- " + "; ".join(f"{h}: {v}" for h, v in zip(header, row)))
    return "\n".join(lines) + "\n"


def _csv_title(path: Path) -> str:
    stem = path.stem
    m = DATE_RE.search(stem)
    base = stem[: m.start()].strip("-") if m else stem
    return f"{base.replace('-', ' ').capitalize()}, {m.group(1) if m else ''}".strip(", ")


class Loader:
    def __init__(self, brain: Brain):
        self.brain = brain
        self.recs: dict[str, dict] = {}
        self.current_decision: dict[tuple, str] = {}
        self.asm_current: dict[tuple, str] = {}
        self.asm_versions: dict[tuple, int] = {}
        self.names: dict[str, str] = {}  # component name (any era) -> record id
        self.stats = {"sources": 0, "records": 0, "updates": 0, "passages": 0, "skipped_lines": 0}

    # ----- helpers -------------------------------------------------------
    def _passages(self, sid: str) -> list[dict]:
        return self.brain.read_passages(sid, 1, 10**6)["passages"]

    def _find(self, passages, line: str) -> dict | None:
        want = _norm(line)
        for p in passages:
            if want in _norm(p["text"]):
                return {"passage": p["id"], "quote": line}
        return None

    def _base(self, kind: str, rid: str, prog: str | None, ev: list[dict], **fields) -> dict:
        rec = {"id": rid, "kind": kind, "status": "draft", "attribution": "source_states", "scope": _scope(prog),
               "rationale": {"status": "missing"}, "qualifications": [], "evidence": [e for e in ev if e], "relations": []}
        rec.update(fields)
        return rec

    def _put(self, ops: list, rec: dict) -> None:
        new = rec["id"] not in self.recs
        self.recs[rec["id"]] = rec
        ops.append({"op": "put_record", "record": rec})
        self.stats["records" if new else "updates"] += 1

    def _supersede(self, ops, old_id: str, new_id: str) -> None:
        old = dict(self.recs[old_id])
        old["status"] = "superseded"
        if old["kind"] == "decision":
            old["state"] = "superseded"
        old["qualifications"] = old.get("qualifications", []) + [f"Superseded by {new_id}."]
        self._put(ops, old)

    def _component_id(self, name: str) -> str | None:
        return self.names.get(name.strip().rstrip(".").lower())

    # ----- per document --------------------------------------------------
    def load_file(self, date: str, path: Path, corpus_dir: Path) -> None:
        rel = str(path.relative_to(corpus_dir))
        raw = path.read_text()
        if path.suffix == ".csv":
            title = _csv_title(path)
            text = csv_to_markdown(raw, title, date)
            filename = rel.replace("/", "__") + ".md"
            note = "Synthetic benchmark corpus. CSV converted to Markdown, one block per row, because the Brain has no CSV extractor."
        else:
            text = raw
            m = re.match(r"# (.+)", raw)
            title = m.group(1).strip() if m else path.stem
            filename = rel.replace("/", "__")
            note = "Synthetic benchmark corpus."
        res = self.brain.add_source(data=text.encode(), filename=filename, title=title, origin_kind="synthetic_fixture",
                                    origin_uri=f"benchmark-corpus:{rel}", note=note, actor=ACTOR)
        sid = res["source_id"]
        self.stats["sources"] += 1
        passages = self._passages(sid)
        self.stats["passages"] += len(passages)
        ops: list = []
        dtype = (re.search(r"^Type: (.+)$", text, re.M) or [None, ""])[1]
        prog = (re.search(r"^Programme: (\w+)$", text, re.M) or [None, None])[1]
        if "component-register" in rel:
            self._register(text, passages, ops)
        elif "assumption-log" in rel:
            self._assumption_log(text, passages, ops, date)
        elif dtype == "decision memo":
            self._memo(text, passages, ops, prog)
        elif dtype.startswith("component specification"):
            self._spec(text, passages, ops, prog)
        if dtype in ("meeting notes", "steering committee minutes"):
            self._markers(text, passages, ops, prog, date)
        if ops:
            change = {"op_id": f"bench-load-{sid}", "base_revision": self.brain.snapshot().rev,
                      "summary": f"Benchmark loader: records from {title}"[:200],
                      "rationale": {"status": "documented", "text": "Explicit-marker curation of the benchmark corpus."}, "operations": ops}
            self.brain.submit_change(change, ACTOR)

    def _register(self, text, passages, ops):
        for line in text.splitlines():
            if not line.startswith("- component: "):
                continue
            f = dict(part.split(": ", 1) for part in line[2:].split("; "))
            name, prog, owner = f["component"], f["programme"], f["owner"]
            rid = self._component_id(name) or f"cmp-{_slug(name)}"
            self.names[name.lower()] = rid
            prev = self.recs.get(rid)
            rec = self._base("component", rid, prog, [self._find(passages, line[2:])], title=name, state="building",
                             statement=f"{name} is a component of the {prog} programme, owned by {owner}.", owner=owner, programme=prog)
            if prev:
                rec["relations"] = prev["relations"]
                rec["title"] = prev.get("title", name)
                rec["qualifications"] = prev.get("qualifications", [])
                if prev.get("owner") == owner:
                    continue
            self._put(ops, rec)

    def _assumption_log(self, text, passages, ops, date):
        for line in text.splitlines():
            if not line.startswith("- id: "):
                continue
            f = dict(part.split(": ", 1) for part in line[2:].split("; "))
            key = (f["programme"], f["assumption"])
            cur = self.asm_current.get(key)
            if cur and self.recs[cur].get("value") == f["value"]:
                continue
            self._new_assumption(ops, key, f["value"], f["unit"], self._find(passages, line[2:]), f"assumption log of {date}")

    def _new_assumption(self, ops, key, value, unit, ev, where):
        prog, label = key
        n = self.asm_versions.get(key, 0) + 1
        self.asm_versions[key] = n
        rid = f"asm-{_slug(prog + ' ' + label, 52)}-v{n}"
        rec = self._base("assumption", rid, prog, [ev], statement=f"{prog} assumes {value} {unit} for the {label} (as recorded in the {where}).",
                         value=value, unit=unit, state="unverified", title=f"{prog} {label}")
        old = self.asm_current.get(key)
        if old:
            rec["relations"] = [{"type": "supersedes", "target": old}]
        self._put(ops, rec)
        if old:
            self._supersede(ops, old, rid)
        self.asm_current[key] = rid

    def _section_line(self, text, heading):
        m = re.search(rf"^## {heading}\n\n(.+)$", text, re.M)
        return m.group(1).strip() if m else None

    def _memo(self, text, passages, ops, prog):
        fields = dict(re.findall(r"^(Decision ID|Topic|Supersedes): (.+)$", text, re.M))
        decision = self._section_line(text, "Decision")
        rationale = self._section_line(text, "Rationale")
        if not decision:
            return
        rid = f"dec-{_slug(fields['Decision ID'])}"
        rec = self._base("decision", rid, prog, [self._find(passages, decision), self._find(passages, rationale) if rationale else None],
                         statement=decision, state="accepted", authority="working_default", title=f"{fields['Decision ID']}: {prog} {fields['Topic']}",
                         topic=fields["Topic"], programme=prog)
        if rationale:
            rec["rationale"] = {"status": "documented", "text": rationale}
        key = (prog, fields["Topic"])
        old = self.current_decision.get(key)
        sup = fields.get("Supersedes", "none")
        if sup != "none" and f"dec-{_slug(sup)}" in self.recs:
            old = f"dec-{_slug(sup)}"
        if old:
            rec["relations"] = [{"type": "supersedes", "target": old}]
        self._put(ops, rec)
        if old:
            self._supersede(ops, old, rid)
        self.current_decision[key] = rid

    def _spec(self, text, passages, ops, prog):
        m = re.search(r"^Component: (.+?)(?: \(formerly (.+)\))?$", text, re.M)
        if not m:
            return
        rid = self._component_id(m.group(1)) or (self._component_id(m.group(2)) if m.group(2) else None)
        if not rid or rid not in self.recs:
            self.stats["skipped_lines"] += 1
            return
        sec = re.search(r"^## Depends on\n\n((?:- .+\n)+)", text, re.M)
        deps, ev = [], []
        for line in (sec.group(1).splitlines() if sec else []):
            name = line[2:].strip()
            if name == "None":
                continue
            target = self._component_id(name)
            if target:
                deps.append(target)
                ev.append(self._find(passages, line[2:]))
            else:
                self.stats["skipped_lines"] += 1
        rec = dict(self.recs[rid])
        rec["relations"] = [r for r in rec["relations"] if r["type"] != "depends_on"] + [{"type": "depends_on", "target": d} for d in deps]
        rec["evidence"] = rec["evidence"][:1] + [e for e in ev if e]
        self._put(ops, rec)

    def _markers(self, text, passages, ops, prog, date):
        sec = text.split("## Actions and decisions", 1)
        if len(sec) < 2:
            return
        for line in sec[1].splitlines():
            if not line.startswith("- "):
                continue
            body = line[2:].strip()
            ev = self._find(passages, body)
            if m := re.match(r"Decision: (\w+) moves its (.+?) from (.+) to (.+)\.$", body):
                p, topic, _old, _new = m.groups()
                rid = f"dec-{_slug(p + ' ' + topic, 40)}-{date}"
                rec = self._base("decision", rid, p, [ev], statement=body, state="accepted", authority="working_default",
                                 title=f"{p} {topic} ({date})", topic=topic, programme=p)
                old = self.current_decision.get((p, topic))
                if old:
                    rec["relations"] = [{"type": "supersedes", "target": old}]
                self._put(ops, rec)
                if old:
                    self._supersede(ops, old, rid)
                self.current_decision[(p, topic)] = rid
            elif m := re.match(r"Assumption updated: (.+) for (\w+) is now (.+?) \(was (.+)\)\.$", body):
                label, p, now, _was = m.groups()
                value, _, unit = now.partition(" ")
                self._new_assumption(ops, (p, label), value, unit, ev, f"meeting notes of {date}")
            elif m := re.match(r"Dependency (added|removed): (.+?) (?:depends on|no longer depends on) (.+)\.$", body):
                op, a, b = m.groups()
                a_id, b_id = self._component_id(a), self._component_id(b)
                if not (a_id and b_id and a_id in self.recs):
                    self.stats["skipped_lines"] += 1
                    continue
                rec = dict(self.recs[a_id])
                rels = [r for r in rec["relations"] if not (r["type"] == "depends_on" and r["target"] == b_id)]
                if op == "added":
                    rels.append({"type": "depends_on", "target": b_id})
                rec["relations"] = rels
                rec["evidence"] = rec["evidence"] + ([ev] if ev else [])
                self._put(ops, rec)
            elif m := re.match(r"Renamed: (.+) is now called (.+)\.$", body):
                old_name, new_name = m.groups()
                rid = self._component_id(old_name)
                if not rid:
                    self.stats["skipped_lines"] += 1
                    continue
                self.names[new_name.lower()] = rid
                rec = dict(self.recs[rid])
                rec["title"] = new_name
                rec["statement"] = rec["statement"].replace(old_name, new_name)
                rec["qualifications"] = rec.get("qualifications", []) + [f"Formerly called {old_name}; renamed on {date}."]
                rec["evidence"] = rec["evidence"] + ([ev] if ev else [])
                self._put(ops, rec)
            elif body.startswith("Confirmed: "):
                rid = f"clm-{_slug(body[len('Confirmed: '):], 40)}-{date}"
                self._put(ops, self._base("claim", rid, prog, [ev], statement=body[len("Confirmed: "):], title=body))


def load(brain: Brain, corpus_dir: Path, progress=None) -> dict:
    """Build a store from a corpus directory. The store must be initialised and empty."""
    corpus_dir = Path(corpus_dir)
    ld = Loader(brain)
    files = corpus_files(corpus_dir)
    for i, (date, path) in enumerate(files, 1):
        ld.load_file(date, path, corpus_dir)
        if progress and i % 50 == 0:
            progress(i, len(files))
    from ..index import Index

    Index(brain).ensure()
    return ld.stats
