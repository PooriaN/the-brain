"""A review digest of one statement set for the curation team, in Markdown lists.

It leads with what still holds, what was revised and what conflicts (the order
auto-ontology's note.py found readers need), then the audit's findings. It is printed
or written where the caller asks, never into the store, because a sealed source's
statements must not leave their sealed file.
"""

from __future__ import annotations

from collections import defaultdict

from . import model


def render(stset: dict) -> str:
    sts = {s["id"]: s for s in stset["statements"]}
    rels = stset.get("relations") or []
    replaced = {r["target"]: r for r in rels if r["type"] == "supersedes"}
    rep, aud = stset.get("report") or {}, stset.get("audit") or {}
    kinds: dict[str, int] = defaultdict(int)
    for s in sts.values():
        kinds[s["kind"]] += 1
    lines = [f"# Statement digest: {stset['source_id']}, run {stset['run']}", "",
             f"Status: {stset['status']} (derived, not reviewed). Producer: {stset['producer'].get('backend')} / {stset['producer'].get('model')}.", "",
             "## Counts", "",
             f"- {len(sts)} statements: " + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items())),
             f"- {sum(1 for s in sts.values() if s.get('verified'))} with a verified quote, {sum(1 for s in sts.values() if not s.get('verified'))} fuzzy only",
             f"- {len(rels)} relations: " + (", ".join(f"{n} {t}" for t, n in sorted((rep.get('relations') or {}).items())) or "none")]
    if rep.get("proposed") is not None:
        lines.append(f"- extraction: {rep.get('proposed')} proposed, {rep.get('dropped_unmatched_quote', 0)} dropped for an unmatched quote, "
                     f"{rep.get('dropped_quoted_not_own_words', 0)} for quoting someone else as the user, {rep.get('duplicates_merged', 0)} duplicates merged")
    by_subject: dict[str, list[dict]] = defaultdict(list)
    for s in sts.values():
        for sub in s["subjects"] or ["(no subject)"]:
            by_subject[sub].append(s)
    lines += ["", "## By subject"]
    for sub in sorted(by_subject, key=lambda k: -len(by_subject[k])):
        name = (stset.get("subjects") or {}).get(sub, {}).get("name", sub)
        lines += ["", f"### {name}", ""]
        for s in sorted(by_subject[sub], key=lambda x: x.get("order", 0)):
            tag = "replaced" if s["id"] in replaced else ("wanted or proposed" if s["kind"] in model.UNREALISED_KINDS else "holds")
            cite = ", ".join(e["passage"] for e in s["evidence"])
            lines.append(f"- [{tag}] {s['text']} ({s['kind']}, {s['speaker']}, {s.get('said_on') or 'undated'}; {cite}) `{s['id']}`")
    contra = [r for r in rels if r["type"] == "contradicts"]
    if contra:
        lines += ["", "## Conflicts to review", ""]
        for r in contra:
            a, b = sts.get(r["source"], {}), sts.get(r["target"], {})
            lines.append(f"- {a.get('text')} / {b.get('text')}: {r['reason']} ({r['basis']})")
    lines += ["", "## Audit", ""]
    lines.append(f"- revisions checked by a model: {aud.get('checked_by_model', 0)}, unchecked: {aud.get('unchecked', 0)}")
    for d in aud.get("dropped") or []:
        lines.append(f"- dropped {d['id']}: {d['why']}")
    for t in aud.get("turned_round") or []:
        lines.append(f"- turned round {t}")
    for u in aud.get("unsupported_statements") or []:
        lines.append(f"- unsupported {u['statement']} at {u['passage']}: {u['problem']}")
    st = aud.get("structure") or {}
    if st.get("rests_on_fuzzy_quote"):
        lines.append(f"- {len(st['rests_on_fuzzy_quote'])} relation(s) rest on a quote that matched only fuzzily")
    if len(lines) and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + "\n"
