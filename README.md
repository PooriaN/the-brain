# The Brain

A local, evidence-first knowledge system for one person's professional work, designed to grow into one shared knowledge base for a team. Sources go in unchanged; what the system knows is kept as typed, linked records that cite exact passages; every change goes through one governed writer; and an AI assistant reads it all through an MCP server.

This is a research prototype, published so others can read the design, run the code and check the results. It is not a product and has no hosted service.

## Status

December 2026.

- **Built and tested (M1, local core):** source intake with byte-identical originals, passages that stay citable across versions, typed records (claims, decisions, assumptions, risks and more) with evidence and rationale, a governed writer with atomic, idempotent and crash-safe commits, review and signed team approvals, search and context retrieval, a static HTML site, an Obsidian vault export, generated spreadsheets that round-trip through review, and an MCP server.
- **Built, still being proven (M2 and M3):** a curation system with registers kept inside the store, session capture through an intake guard that redacts secrets, sealed evidence, a spreadsheet adapter, optional Docling conversion, local semantic search, an optional PostgreSQL and pgvector engine, and a statement layer ported in part from NVIDIA Auto Ontology.
- **Not built:** cloud deployment, multi-writer replication, the control panel, automatic source feeds. See [ROADMAP.md](ROADMAP.md).

## The honest benchmark result

The first full benchmark (20 December 2026, [results](docs/evaluation/benchmark/results-track3-2026-12-20.md), [method](docs/evaluation/benchmark/README.md)) put 100 held-out questions to the same model over a synthetic organisation of about 520 documents and 925,000 words, too large to read whole. Three arms, each scored blind by two judges:

- plain files with a good search tool: 8.61 out of 10 (Claude judge), 8.95 (Codex judge);
- **the Brain: 8.12 and 8.38**;
- the NVIDIA Auto Ontology pipeline: 7.75 and 8.18.

So the structured Brain did **not** beat plain files. It won clearly on conflicting sources and dependencies, and lost on changed assumptions and why-questions. The [first diagnosis](docs/evaluation/benchmark/diagnosis-track3-2026-12-20.md) points to the benchmark store's records being curated only from explicit markers, and to the Brain arm treating "my records do not say" as "nobody knows". That is a hypothesis, not a proven cause. A root cause analysis with ablations comes next, under a rule against tuning to the test.

The held-out questions, reference answers and the corpus seed stay encrypted outside this repository, so the result cannot be gamed. To reproduce it you generate a fresh set (`python3 -m brain.bench --help`).

## Quick start

Requirements: Git and Python 3.13 or newer (developed on 3.15, on macOS). The core is standard library only. Sealed sources and the benchmark keep their keys in the macOS login Keychain, so those features are macOS-only for now.

```sh
git clone <this repository> the-brain
cd the-brain
export BRAIN_STORE="$PWD/store"        # where your knowledge lives (gitignored)
python3 -m brain init
python3 -m brain add-source path/to/notes.md
python3 -m brain search "what did we decide"
python3 -m brain build-site            # writes ./site, open site/index.html
python3 -m brain --help                # every command
```

Run the tests:

```sh
python3 -m unittest discover -s tests
```

The full suite takes about 25 minutes. Tests that need optional software (LibreOffice, PostgreSQL, Docling) skip themselves when it is missing. A few tests use a private sample document that is not published; they skip too.

### Use it from an AI assistant

Copy `.mcp.json.example` to `.mcp.json`, set `PYTHONPATH` to your checkout, and point your MCP client at `python3 -m brain.mcp_server`. The server exposes search, context, passages and governed submission. Agents can propose; only a human review can accept.

`.claude/settings.example.json` shows optional Claude Code hooks that queue each session transcript for intake. They are opt-in: copy the file to `.claude/settings.json` and edit the paths.

### Optional extras

- **Docling** (PDF, PPTX, HTML): create a separate environment, for example `uv venv --python 3.13 .venv-extras && uv pip install --python .venv-extras/bin/python docling fastembed`, then `export BRAIN_EXTRAS_PYTHON="$PWD/.venv-extras/bin/python"`.
- **PostgreSQL 18 with pgvector**: the derived search engine. `python3 -m venv .venv-pg && .venv-pg/bin/python -m pip install pg8000`; settings are the `BRAIN_PG*` variables documented in `brain/pg.py`. Without it the Brain uses SQLite and says so.
- **Benchmark**: needs the `claude` and `codex` command-line clients (`BRAIN_CLAUDE_BIN`, `BRAIN_CODEX_BIN` override their paths) and keeps its keys in the macOS login Keychain.

## How it is organised

- `brain/`: the system. `service.py` is the governed writer, `store.py` the Git-backed canonical store, `schema.py` the record types, `mcp_server.py` the MCP server, `statements/` the statement layer, `bench/` the benchmark.
- `tests/`: unit and integration tests. `fixtures/`: synthetic material only.
- `docs/decisions.md`: the decision register, with dates and option letters.
- `docs/architecture-options.md`, `docs/requirements.md`, `docs/knowledge-contracts.md`, `docs/statements.md`, `docs/curation/register-framework.md`: the design.
- `docs/research/`: reviews of related systems and the blueprint research.
- `CONTEXT.md`: the glossary. `ROADMAP.md` and `BUILD_PLAN.md`: what comes next and what was built.

## Roadmap

- **M2, curation (now):** a root cause analysis of the benchmark, then a use-case alignment sprint that ranks concrete use cases and re-aims the benchmark at them.
- **M3, real material intake:** an ingestion pipeline, automatic source feeds, and a local control panel.
- **M4 and later:** meaning and reasoning (a compiled wiki), reviewed change and improvement, team spaces and deployment.

Details and dependencies are in [ROADMAP.md](ROADMAP.md).

## What is not in this repository, and why

This repository is a cleaned export of a private working repository, with a fresh history.

- **No knowledge store and nothing derived from it** (the store, the generated site, vault and exports). The author's store holds personal material.
- **No benchmark held-out set, keys or per-question transcripts**, so the benchmark stays honest.
- **No conversation transcripts, session logs, curation digests or review logs.** They record the author's own working sessions.
- **No screenshots or presentation deck.** They showed the private store.
- **No first usefulness test answer sets**, which quoted the private store.
- **No copies of third-party skills or workflows** whose licences were not confirmed.
- **The decision register keeps each decision's text, date and option letter, but not the author's quoted words.**
- **No personal tool configuration.** Example files replace it.

Links in the documents to these excluded files will not resolve.

## Licence

Apache License 2.0; see [LICENSE](LICENSE). Third-party material and its licences are listed in [NOTICE](NOTICE). Contributions are welcome under the same licence; see [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
