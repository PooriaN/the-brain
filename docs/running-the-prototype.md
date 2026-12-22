# Running the prototype

This is for people who want to inspect or test the code. The Brain is a research prototype, not yet meant for everyday use. For what it is and why, start at the [front page](../README.md).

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

## Run the tests

```sh
python3 -m unittest discover -s tests
```

The full suite takes about 25 minutes. Tests that need optional software (LibreOffice, PostgreSQL, Docling) skip themselves when it is missing. A few tests use a private sample document that is not published; they skip too.

## Use it from an AI assistant

Copy `.mcp.json.example` to `.mcp.json`, set `PYTHONPATH` to your checkout, and point your MCP client at `python3 -m brain.mcp_server`. The server exposes search, context, passages and governed submission. Agents can propose; only a human review can accept.

`.claude/settings.example.json` shows optional Claude Code hooks that queue each session transcript for intake. They are opt-in: copy the file to `.claude/settings.json` and edit the paths.

## Optional extras

- **Docling** (PDF, PPTX, HTML): create a separate environment, for example `uv venv --python 3.13 .venv-extras && uv pip install --python .venv-extras/bin/python docling fastembed`, then `export BRAIN_EXTRAS_PYTHON="$PWD/.venv-extras/bin/python"`.
- **PostgreSQL 18 with pgvector**: the derived search engine. `python3 -m venv .venv-pg && .venv-pg/bin/python -m pip install pg8000`; settings are the `BRAIN_PG*` variables documented in `brain/pg.py`. Without it the Brain uses SQLite and says so.
- **Benchmark**: needs the `claude` and `codex` command-line clients (`BRAIN_CLAUDE_BIN`, `BRAIN_CODEX_BIN` override their paths) and keeps its keys in the macOS login Keychain.

## How the code is organised

- `brain/`: the system. `service.py` is the governed writer, `store.py` the Git-backed canonical store, `schema.py` the record types, `mcp_server.py` the MCP server, `statements/` the statement layer, `bench/` the benchmark.
- `tests/`: unit and integration tests. `fixtures/`: synthetic material only.
