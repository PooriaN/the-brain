# The statement layer

Built under D-053 and D-055. Code in `brain/statements/`. Status: built and tested with a fake model, dry-run once on real material. Not yet benchmarked; its output stays derived and draft.

## What it is

- A statement is one thing a speaker said in one source: kind, one-sentence text, subjects, an optional property key and value, polarity, the passage, and a verbatim quote.
- Who said it and when come from the passage's turn heading and the source's capture metadata, never from the model.
- Quotes are graded with `brain/quotes.py`. Exact or normalised counts as verified. Fuzzy is kept and flagged. Anything weaker is dropped and counted.
- A statement attributed to the User must quote the user's own words, not a line they quoted (the D-048 rule). Only a `Turn N: User` heading counts as the user. Transcripts with speaker labels v1 are marked `turn_heading_v1`; their "User" turns can be briefs from another session.
- Relations: supersedes, contradicts, precedes, restates and qualifies.
  - Supersedes, contradicts, restates and precedes are computed in code from keys, time and polarity.
  - Qualifies, and contradictions between different properties, are decided by a model, with a stored reason.
  - Every relation is audited before it is written.

## Schema choice: a derived tier, not a record kind

A new record kind would put thousands of machine statements into `records/`, approval fingerprints, status counts, the vault and the search index. Statements are a derived tier instead. The change is additive:

- `Brain.submit_change` gains one operation, `put_statement_set`. Validation lives in `brain/statements/storage.py`.
- The store gains one folder, `statements/<source id>/`:
  - `<run>.json` holds one extraction run.
  - `<run>.sealed` plus `<run>.index.json` replace it for a sealed source.
  - `current.json` names the current run.
- A run key is a hash of the source, its passage extraction and the producer: extractor version, backend, model, prompt hash and derive settings. An earlier run is never rewritten.
- `schema.py` and the register kinds are unchanged.

What the writer enforces:

- Agents may write only `draft`.
- Speaker, turn and timestamp must equal what the passage heading says.
- Every quote is re-graded, and its hash must match.
- Relation ids must match their type and ends.

## Sealed sources

- A statement set from a sealed source is encrypted with that source's own key. Shredding the source makes its statements unreadable too.
- The plain index beside it holds only ids, kinds, passage ids and quote hashes.
- The change record in `changes/` keeps a stub (ids, counts, a hash), never the statements. This applies to every set, sealed or not.
- Saving a sealed set as a plain-text offline draft is refused.
- Relations across sources are never stored. They are recomputed at query time, so no reason text built from two sealed sources lands in a plain file.

## Model calls (D-054)

- `--backend claude-cli` (the default) runs `claude -p --output-format json` with no tools, no MCP servers and no session, in an empty folder.
- `--backend codex-cli` runs `codex exec` with a read-only sandbox, ephemeral and in an empty folder.
- Tests use `FakeBackend`. No API keys and no other processors.

## Use

- `python3 -m brain statements extract <source id> [--derive] [--dry-run] [--out file]`
- `python3 -m brain statements derive <source id> [--no-adjudicate] [--dry-run]`
- `python3 -m brain statements audit <source id> [--backend claude-cli]` writes nothing.
- `python3 -m brain statements show <source id> [--digest]` prints the set or the curation digest.
- `python3 -m brain statements show --current X | --replaced Y | --contradicts Z`
- MCP tools: `brain_statements_current`, `brain_statements_replaced` and `brain_statements_contradicts`.
- For a benchmark arm, `brain.statements.retrieve.ask(snapshot, kind, query)` returns the same answers.

## Attribution

Design, prompts and the derive and audit logic are ported from NVIDIA auto-ontology's conversation pipeline (Apache-2.0, commit 2c485bedaf3efd1b0f73eb12bb3472c9a720bae0). Each ported module says so in its docstring.

## Not done yet

- Subjects are reused across sources by name, not yet assigned from a closed list after the whole source is read (their `subjects.py`).
- No per-statement support check by a model (their `verify.py`). The audit re-grades quotes only.
- Statements are not yet in the search index or `brain_context`.
- Nothing runs automatically behind intake.
- No benchmark arm is wired in yet.
