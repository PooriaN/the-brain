"""Controlled LibreOffice conversions.

Runs headless with a dedicated profile (so it neither depends on nor disturbs a
LibreOffice the user has open), a timeout, and formula recalculation forced on load so
spreadsheet values are recomputed independently of the cached values we wrote.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

RECALC_XCU = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="OOXMLRecalcMode" oor:op="fuse"><value>0</value></prop></item>
<item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="ODFRecalcMode" oor:op="fuse"><value>0</value></prop></item>
</oor:items>
"""


class ConversionFailed(Exception):
    code = "conversion_failed"


def soffice() -> str | None:
    return shutil.which("soffice") or ("/Applications/LibreOffice.app/Contents/MacOS/soffice" if Path("/Applications/LibreOffice.app/Contents/MacOS/soffice").exists() else None)


def version() -> str | None:
    exe = soffice()
    if not exe:
        return None
    try:
        return subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
    except (subprocess.SubprocessError, OSError):
        return None


def _profile(cache: Path) -> Path:
    prof = Path(cache) / "libreoffice-profile"
    user = prof / "user"
    user.mkdir(parents=True, exist_ok=True)
    xcu = user / "registrymodifications.xcu"
    if not xcu.exists():
        xcu.write_text(RECALC_XCU)
    return prof


def convert(src: Path, target: str, cache: Path, dest: Path, timeout: int = 180) -> list[Path]:
    """Convert src with `--convert-to target` into dest. Returns produced files (several for per-sheet CSV)."""
    exe = soffice()
    if not exe:
        raise ConversionFailed("LibreOffice (soffice) is not installed")
    prof = _profile(cache)
    with tempfile.TemporaryDirectory() as out:
        cmd = [exe, f"-env:UserInstallation=file://{prof}", "--headless", "--norestore", "--nolockcheck", "--convert-to", target, "--outdir", out, str(src)]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env={**os.environ, "HOME": os.environ.get("HOME", "/tmp")})
        except subprocess.TimeoutExpired as e:
            raise ConversionFailed(f"LibreOffice timed out after {timeout}s") from e
        produced = sorted(Path(out).iterdir())
        if proc.returncode != 0 or not produced:
            raise ConversionFailed(f"LibreOffice produced no output (exit {proc.returncode}): {proc.stderr.strip()[:300]}")
        Path(dest).mkdir(parents=True, exist_ok=True)
        result = []
        for p in produced:
            dst = Path(dest) / p.name
            shutil.move(str(p), dst)
            result.append(dst)
        return result


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
