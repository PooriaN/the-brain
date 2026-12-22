"""The statement layer (D-053, D-055): atomic, attributed statements derived from sources.

A statement is one thing a speaker said in one source, with the passage it came from,
a verbatim quote checked by brain/quotes.py, when it was said, what it is about
(subject keys) and, for a measurable reading, a property key and value. Relations
between statements (supersedes, contradicts, precedes, restates, qualifies) are
computed in code from keys, time and polarity wherever that is possible, and the rest
are adjudicated by a model with a stored reason. Every relation is audited before it
is written.

Statements are a derived tier, not register records: they live under statements/ in
the canonical store, are published only through Brain.submit_change (operation
put_statement_set), are always draft when an agent writes them, and are sealed with
the source's own key when the source is sealed.

Modules:
- model: the statement and relation contract, ids and validation.
- backend: model calls through the Claude Code CLI or the Codex CLI (D-054), or a fake.
- extract: windows over a source's passages, the extraction prompt, quote checks.
- consolidate: duplicate statements and property keys within one source.
- derive: relations computed in code (port of auto-ontology's derive.py).
- audit: structural checks and a model check of derived revisions.
- storage: the derived tier on disk, sealing, and the governed-writer operation.
- retrieve: what is current about X, what replaced Y, what contradicts Z.
- digest: a Markdown review digest for the curation team.
- pipeline: extract, derive and audit end to end.
- cli: `brain statements extract|derive|audit|show`.

Design and prompts port parts of NVIDIA auto-ontology's conversation pipeline
(Apache-2.0, commit 2c485bedaf3efd1b0f73eb12bb3472c9a720bae0). Ported passages are
marked where they occur.
"""
