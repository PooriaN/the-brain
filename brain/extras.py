"""Detection of optional packages (Docling, embedding libraries) without installing anything.

The Brain itself is stdlib only and runs on the system Python (3.15 at the time of
writing). Docling and the embedding libraries publish wheels for older Pythons, so the
recommended setup is a separate virtual environment whose interpreter the Brain calls as
a subprocess. Point BRAIN_EXTRAS_PYTHON at that interpreter.

Recommended install (not run by the Brain; needs the user's download approval):

    uv venv --python 3.13 .venv-extras
    uv pip install --python .venv-extras/bin/python docling fastembed
    export BRAIN_EXTRAS_PYTHON="$PWD/.venv-extras/bin/python"

A package importable in the current interpreter is used in process instead.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
from pathlib import Path

WORKER = Path(__file__).resolve().parent / "extras_worker.py"
ENV_VAR = "BRAIN_EXTRAS_PYTHON"


class NotInstalled(RuntimeError):
    """An optional package needed for this step is not installed."""

    code = "not_installed"


DEFAULT_EXTRAS = Path(__file__).resolve().parent.parent / ".venv-extras" / "bin" / "python"


def extras_python() -> str | None:
    """The extras interpreter: $BRAIN_EXTRAS_PYTHON, else the project's .venv-extras."""
    if ENV_VAR in os.environ:  # set but empty means "no extras" (tests use this)
        p = os.environ[ENV_VAR]
        return p if p and Path(p).exists() else None
    return str(DEFAULT_EXTRAS) if DEFAULT_EXTRAS.exists() else None


def in_process(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


_probe_cache: dict[tuple[str, str], bool] = {}


def in_extras(module: str) -> bool:
    py = extras_python()
    if not py:
        return False
    key = (py, module)
    if key not in _probe_cache:
        try:
            res = run_worker({"cmd": "probe", "module": module}, timeout=60)
            _probe_cache[key] = bool(res.get("available"))
        except (NotInstalled, RuntimeError, OSError, subprocess.SubprocessError, ValueError):
            _probe_cache[key] = False
    return _probe_cache[key]


def where(module: str) -> str | None:
    """'process', 'extras' or None."""
    if in_process(module):
        return "process"
    if in_extras(module):
        return "extras"
    return None


def not_installed_message(package: str, purpose: str) -> str:
    return (
        f"{package} is not installed, so {purpose} is unavailable. "
        f"Install it in a separate environment and set {ENV_VAR} to its interpreter "
        "(see brain/extras.py for the recommended uv command). Nothing was downloaded."
    )


def run_worker(request: dict, timeout: float = 600) -> dict:
    """Run extras_worker.py under the extras interpreter with a JSON request on stdin."""
    py = extras_python()
    if not py:
        raise NotInstalled(f"{ENV_VAR} is not set to an existing interpreter")
    proc = subprocess.run([py, "-I", str(WORKER)], input=json.dumps(request).encode(), capture_output=True, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(f"extras worker failed: {proc.stderr.decode(errors='replace')[-800:]}")
    res = json.loads(proc.stdout)
    if res.get("error"):
        raise RuntimeError(f"extras worker: {res['error']}")
    return res
