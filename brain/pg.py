"""The Brain's own Postgres server: driver, connection settings and server control (D-053).

Postgres with pgvector is the derived search and query engine. Git stays canonical;
everything in Postgres is rebuilt from the store and can be thrown away.

Driver. The Brain runs on the system Python and stays stdlib only. The Postgres driver
is pg8000 (pure Python), installed in a separate project environment built with the
same interpreter, and added to the import path only when the engine is used:

    /opt/homebrew/bin/python3 -m venv .venv-pg
    .venv-pg/bin/python -m pip install pg8000

BRAIN_PG_SITE points at another site-packages folder if the driver lives elsewhere.
If the driver is missing or the server is down, the Brain falls back to the SQLite
index and says so (see engine.py).

Settings, all optional (one config point: environment variables):

- BRAIN_ENGINE: auto (default: Postgres when reachable, else SQLite), postgres or sqlite.
- BRAIN_PG: connection URL, default postgresql://brain@localhost:5433/brain. When the
  host is localhost and the socket ~/.brain-postgres/.s.PGSQL.<port> exists, the Unix
  socket is used.
- BRAIN_PG_BIN: Postgres binaries, default /opt/homebrew/opt/postgresql@18/bin.
- BRAIN_PG_DATA: data directory, default ~/.brain-postgres/data (the log is server.log
  beside it). `brain pg start|stop` act on this directory only, never on another server.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from .service import PROJECT_ROOT
from .store import StoreError

DEFAULT_URL = "postgresql://brain@localhost:5433/brain"
DEFAULT_BIN = "/opt/homebrew/opt/postgresql@18/bin"
DEFAULT_HOME = Path.home() / ".brain-postgres"


class Unavailable(StoreError):
    code = "engine_unavailable"


# ----- driver -----------------------------------------------------------------
def _site_candidates() -> list[Path]:
    if os.environ.get("BRAIN_PG_SITE"):
        return [Path(os.environ["BRAIN_PG_SITE"])]
    ver = f"python{sys.version_info.major}.{sys.version_info.minor}"
    roots = [PROJECT_ROOT / ".venv-pg"]
    # A git worktree under .claude/worktrees/ shares the main checkout's environment.
    parts = PROJECT_ROOT.parts
    if ".claude" in parts and "worktrees" in parts:
        roots.append(Path(*parts[: parts.index(".claude")]) / ".venv-pg")
    return [r / "lib" / ver / "site-packages" for r in roots]


def driver():
    """pg8000.native, or raise Unavailable with a message saying how to install it."""
    try:
        import pg8000.native as pn  # noqa: F401

        return pn
    except ImportError:
        pass
    for site in _site_candidates():
        if (site / "pg8000").is_dir():
            if str(site) not in sys.path:
                sys.path.append(str(site))
            import pg8000.native as pn

            return pn
    raise Unavailable("the Postgres driver pg8000 is not installed (create .venv-pg as described in brain/pg.py)")


# ----- settings ---------------------------------------------------------------
def settings() -> dict:
    url = urlparse(os.environ.get("BRAIN_PG", DEFAULT_URL))
    q = parse_qs(url.query)
    port = url.port or 5433
    host = q.get("host", [url.hostname or "localhost"])[0]
    out = {"user": unquote(url.username or "brain"), "database": (url.path or "/brain").lstrip("/") or "brain", "port": port}
    if url.password:
        out["password"] = unquote(url.password)
    sock = None
    if host.startswith("/"):
        sock = str(Path(host) / f".s.PGSQL.{port}")
    elif host in ("localhost", "127.0.0.1") and (DEFAULT_HOME / f".s.PGSQL.{port}").exists():
        sock = str(DEFAULT_HOME / f".s.PGSQL.{port}")
    if sock:
        out["unix_sock"] = sock
    else:
        out["host"] = host
    return out


def describe(s: dict | None = None) -> str:
    s = s or settings()
    where = s.get("unix_sock") or f"{s.get('host')}:{s['port']}"
    return f"{s['user']}@{where}/{s['database']}"


def connect(database: str | None = None, timeout: float = 2.0):
    """A new connection, or raise Unavailable."""
    pn = driver()
    s = settings()
    if database:
        s["database"] = database
    try:
        con = pn.Connection(timeout=timeout, **s)
    except Exception as e:  # driver raises InterfaceError, OSError, DatabaseError
        raise Unavailable(f"cannot reach Postgres at {describe(s)}: {e}") from None
    # The timeout guards connecting only; a long sync, rebuild or VACUUM must not be cut off.
    sock = getattr(con, "_usock", None)
    if sock is not None:
        sock.settimeout(None)
    return con


_shared: dict[str, object] = {}


def shared_connection():
    """One connection per process (the MCP server is long running). Reconnects if dropped."""
    key = describe()
    con = _shared.get(key)
    if con is not None:
        try:
            con.run("select 1")
            return con
        except Exception:
            _shared.pop(key, None)
    con = connect()
    _shared[key] = con
    return con


# ----- server control -------------------------------------------------------------
def _bin(name: str) -> str:
    return str(Path(os.environ.get("BRAIN_PG_BIN", DEFAULT_BIN)) / name)


def data_dir() -> Path:
    return Path(os.environ.get("BRAIN_PG_DATA", DEFAULT_HOME / "data")).expanduser()


def _ctl(*args: str) -> dict:
    env = {**os.environ, "LC_ALL": "en_US.UTF-8"}
    log = data_dir().parent / "server.log"
    r = subprocess.run([_bin("pg_ctl"), "-D", str(data_dir()), "-l", str(log), *args], capture_output=True, text=True, env=env)
    return {"returncode": r.returncode, "output": (r.stdout + r.stderr).strip()}


def server_running() -> bool:
    if not data_dir().exists():
        return False
    return _ctl("status")["returncode"] == 0


def start() -> dict:
    if not data_dir().exists():
        return {"started": False, "error": f"no data directory at {data_dir()}"}
    if server_running():
        return {"started": False, "already_running": True, "data_dir": str(data_dir())}
    r = _ctl("-w", "start")
    return {"started": r["returncode"] == 0, "data_dir": str(data_dir()), "output": r["output"]}


def stop() -> dict:
    if not server_running():
        return {"stopped": False, "already_stopped": True, "data_dir": str(data_dir())}
    r = _ctl("-m", "fast", "-w", "stop")
    _shared.clear()
    return {"stopped": r["returncode"] == 0, "data_dir": str(data_dir()), "output": r["output"]}


def ping() -> dict:
    """Reachability and versions, without raising."""
    t = time.perf_counter()
    try:
        con = connect(timeout=1.0)
    except Unavailable as e:
        return {"reachable": False, "detail": str(e), "dsn": _safe_describe()}
    try:
        ver = con.run("show server_version")[0][0]
        vec = con.run("select extversion from pg_extension where extname = 'vector'")
        return {"reachable": True, "dsn": describe(), "server_version": ver, "pgvector": vec[0][0] if vec else None,
                "connect_ms": round((time.perf_counter() - t) * 1000, 1)}
    finally:
        con.close()


def _safe_describe() -> str:
    try:
        return describe()
    except Exception:
        return os.environ.get("BRAIN_PG", DEFAULT_URL)
