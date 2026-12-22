"""Generated Obsidian vault: a graph view of the Brain (D-034).

One note per record, article and source. Typed links become wikilinks grouped by link
type, so Obsidian's graph shows the map and the note shows what each link means. The
vault is a projection: regenerating it replaces it, and edits made there are not read
back. Knowledge lives in the store.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from . import schema
from .service import Brain, parse_article

FOLDERS = {
    "decision": "Decisions", "question": "Questions", "risk": "Risks", "issue": "Issues", "dependency": "Dependencies",
    "lesson": "Lessons", "roadmap_item": "Roadmap", "component": "Components", "requirement": "Requirements",
    "assumption": "Assumptions", "conflict": "Conflicts", "definition": "Glossary", "space": "Spaces",
    "convention": "Conventions", "process": "Process map", "claim": "Claims", "argument": "Arguments", "estimate": "Estimates", "rule": "Rules",
}
README = "Generated from the Brain store. Do not edit here: changes are not saved back. Regenerate with `python3 -m brain export-vault`.\n"


def _yaml(v) -> str:
    return json.dumps(v, ensure_ascii=False)


def export(brain: Brain, out: Path) -> dict:
    snap = brain.snapshot()
    out = Path(out)
    if out.exists():
        if not (out / ".brain-vault").exists():
            raise ValueError(f"{out} exists and is not a generated Brain vault; refusing to overwrite it")
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / ".brain-vault").write_text(snap.rev + "\n")
    (out / "README.md").write_text("# The Brain vault\n\n" + README)
    recs = brain.records(snap)
    sources = {s["id"]: s for s in (snap.read_json(p) for p in snap.glob("sources/", "/source.json"))}
    incoming: dict[str, list[tuple[str, str]]] = {}
    for r in recs.values():
        for rel in r.get("relations", []):
            incoming.setdefault(rel["target"], []).append((rel["type"], r["id"]))
    links = 0
    for r in recs.values():
        folder = out / FOLDERS.get(r["kind"], "Other")
        folder.mkdir(exist_ok=True)
        fm = {k: r[k] for k in ("kind", "status", "state", "external_id", "attribution", "authority", "likelihood", "impact", "milestone", "space") if r.get(k)}
        lines = ["---"] + [f"{k}: {_yaml(v)}" for k, v in fm.items()] + [f"aliases: {_yaml([r['external_id']] if r.get('external_id') else [])}", "---", README, f"# {schema.record_label(r)}", ""]
        for key in ("scope", "mitigation", "applicability"):
            if r.get(key):
                lines.append(f"**{key.title()}:** {r[key]}")
        rat = r.get("rationale") or {}
        lines.append(f"**Rationale:** {rat.get('status')}" + (f": {rat['text']}" if rat.get("text") else ""))
        for q in r.get("qualifications", []):
            lines.append(f"- {q}")
        if r.get("capabilities"):
            lines += ["", "## Capabilities"] + [f"- {c}" for c in r["capabilities"]]
        if r.get("between"):
            lines += ["", "## Between"] + [f"- [[{t}]]" for t in r["between"]]
        by_type: dict[str, list[str]] = {}
        for rel in r.get("relations", []):
            by_type.setdefault(rel["type"], []).append(rel["target"])
        if r.get("space"):
            by_type.setdefault("part_of", []).append(r["space"])
        if by_type:
            lines += ["", "## Links"]
            for t, targets in sorted(by_type.items()):
                lines.append(f"- {t.replace('_', ' ')}: " + ", ".join(f"[[{x}]]" for x in sorted(set(targets))))
                links += len(set(targets))
        if incoming.get(r["id"]):
            lines += ["", "## Linked from"] + [f"- {t.replace('_', ' ')} from [[{src}]]" for t, src in sorted(incoming[r["id"]])]
        if r.get("evidence"):
            lines += ["", "## Evidence"]
            for ev in r["evidence"]:
                sid = ev["passage"].split(":")[0]
                lines.append(f"- [[{sid}]] `{ev['passage']}`" + (f": \"{ev['quote']}\"" if ev.get("quote") else ""))
        (folder / f"{r['id']}.md").write_text("\n".join(lines) + "\n")
    (out / "Sources").mkdir()
    for sid, s in sources.items():
        (out / "Sources" / f"{sid}.md").write_text(
            f"---\nkind: \"source\"\norigin: {_yaml(s['origin']['kind'])}\nsha256: {_yaml(s['sha256'])}\n---\n{README}\n# {s['title']}\n\n"
            f"{s['extraction']['passage_count']} passages, coverage {s['extraction']['coverage']}. Read passages in the HTML site or with `python3 -m brain passages {sid}`.\n"
        )
    (out / "Articles").mkdir()
    for p in snap.glob("articles/", ".md"):
        a = parse_article(snap.read(p).decode())
        body = schema.CITE_RE.sub(lambda m: f"[[{m.group(1).split(':')[0]}]]", a["body"])
        (out / "Articles" / f"{a['id']}.md").write_text(f"{README}\n# {a['title']}\n\n{body}\n")
    return {"out": str(out), "revision": snap.rev, "records": len(recs), "sources": len(sources), "links": links}
