"""Git-backed canonical store.

The store is its own local Git repository. Only the governed writer publishes to it.
Publication builds a commit off to the side (temporary index, commit-tree) and then
advances the branch with a compare-and-swap ref update, so readers either see the
previous complete revision or the new one. Readers read committed objects at a pinned
revision, never the working tree. The working tree is a human-facing projection that is
re-synchronised after each publish; a dirty tree without a pending-sync marker is an
out-of-band edit and blocks further writes.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import subprocess
import time
from pathlib import Path

IDENTITY = {
    "GIT_AUTHOR_NAME": "brain-service",
    "GIT_AUTHOR_EMAIL": "brain-service@localhost",
    "GIT_COMMITTER_NAME": "brain-service",
    "GIT_COMMITTER_EMAIL": "brain-service@localhost",
}

# OS and editor files that may appear in the store's working tree (Finder, Obsidian).
LOCAL_IGNORES = [".DS_Store", "._*", ".obsidian/", ".trash/", "Thumbs.db"]

# Test hook: a process can be killed at a named publish stage to prove crash behaviour.
CRASH_ENV = "BRAIN_CRASH_AT"


class StoreError(Exception):
    code = "store_error"


class StaleRevision(StoreError):
    code = "stale_revision"


class OutOfBandEdit(StoreError):
    code = "out_of_band_edit"


class NotInitialised(StoreError):
    code = "not_initialised"


TRUSTED_REF = "refs/brain/trusted"
QUARANTINE_PREFIX = "refs/quarantine/"


def _crash_point(stage: str) -> None:
    if os.environ.get(CRASH_ENV) == stage:
        os._exit(91)


class Store:
    def __init__(self, root: str | os.PathLike):
        self.root = Path(root).resolve()
        self.git_dir = self.root / ".git"

    # ----- git plumbing -------------------------------------------------
    def git(self, *args: str, input: bytes | None = None, env: dict | None = None, check: bool = True) -> bytes:
        full_env = {**os.environ, **IDENTITY, **(env or {})}
        full_env.pop(CRASH_ENV, None)
        proc = subprocess.run(
            ["git", "-C", str(self.root), *args],
            input=input,
            capture_output=True,
            env=full_env,
        )
        if check and proc.returncode != 0:
            raise StoreError(f"git {' '.join(args)} failed: {proc.stderr.decode(errors='replace').strip()}")
        return proc.stdout

    @property
    def exists(self) -> bool:
        return (self.git_dir / "HEAD").exists() and (self.root / "brain.json").exists()

    def init(self, writer_id: str = "laptop-local") -> str:
        if self.exists:
            return self.head()
        self.root.mkdir(parents=True, exist_ok=True)
        self.git("init", "-q", "-b", "main")
        meta = {
            "schema_version": 1,
            "store_id": f"brain-{int(time.time())}",
            "created": now_iso(),
            "authority": {"writer_id": writer_id, "generation": 1},
            "note": "Canonical Brain store. Write only through the brain service; direct edits are detected and block writes.",
        }
        (self.root / "brain.json").write_text(json.dumps(meta, indent=2) + "\n")
        self.git("add", "brain.json")
        self.git("commit", "-q", "-m", "Initialise Brain store\n\nBrain-Op: init")
        self.git("update-ref", TRUSTED_REF, self.head())
        return self.head()

    def branch_ref(self) -> str:
        return self.git("symbolic-ref", "HEAD").decode().strip()

    def head(self) -> str:
        if not (self.git_dir / "HEAD").exists():
            raise NotInitialised(f"No Brain store at {self.root}. Run `brain init`.")
        return self.git("rev-parse", "HEAD").decode().strip()

    # ----- locking and recovery ------------------------------------------
    @contextlib.contextmanager
    def lock(self, exclusive: bool = True):
        self.git_dir.mkdir(exist_ok=True)
        with open(self.git_dir / "brain.lock", "a+") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
            try:
                yield
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)

    @property
    def _marker(self) -> Path:
        return self.git_dir / "brain-sync-pending"

    def recover(self) -> dict:
        """Finish or roll back an interrupted publish. Caller holds the exclusive lock."""
        # Only a lock holder creates temporary indexes, so any left now are from a dead writer.
        for tmp in self.git_dir.glob("brain-index-*"):
            tmp.unlink()
        if not self._marker.exists():
            return {"recovered": False}
        target = self._marker.read_text().strip()
        head = self.head()
        # The tree was verified clean before the marker was written and is only touched
        # after the ref moves, so resetting it to HEAD is always safe here.
        self.git("reset", "-q", "--hard", "HEAD")
        self._marker.unlink()
        return {"recovered": True, "head": head, "interrupted_commit": target, "published": head == target}

    def _ensure_excludes(self) -> None:
        """Ignore editor and OS clutter so it is not mistaken for an out-of-band edit.

        Edits to tracked canonical files are still detected.
        """
        path = self.git_dir / "info" / "exclude"
        path.parent.mkdir(parents=True, exist_ok=True)
        text = path.read_text() if path.exists() else ""
        missing = [pat for pat in LOCAL_IGNORES if pat not in text.splitlines()]
        if missing:
            path.write_text(text.rstrip("\n") + ("\n" if text else "") + "\n".join(missing) + "\n")

    def dirty_paths(self) -> list[str]:
        self._ensure_excludes()
        out = self.git("status", "--porcelain", "--untracked-files=all").decode()
        return [line[3:] for line in out.splitlines() if line.strip()]

    # ----- trusted history ------------------------------------------------
    def trusted(self) -> str | None:
        out = self.git("rev-parse", "-q", "--verify", TRUSTED_REF, check=False).decode().strip()
        return out or None

    def _is_service_commit(self, rev: str) -> bool:
        info = self.git("log", "-1", "--format=%an%n%cn%n%B", rev).decode()
        an, cn, body = info.split("\n", 2)
        return an == cn == IDENTITY["GIT_AUTHOR_NAME"] and "Brain-Op: " in body

    def _ensure_trusted(self) -> None:
        """Adopt an existing store created before the trusted ref existed.

        Only adopts when every commit carries the service identity and an operation
        trailer; otherwise the store stays untrusted and writes are blocked.
        Detection guards against accidents and ordinary tools, not a deliberate forger.
        """
        if self.trusted():
            return
        revs = self.git("rev-list", "HEAD").decode().split()
        if revs and all(self._is_service_commit(r) for r in revs):
            self.git("update-ref", TRUSTED_REF, revs[0])

    def foreign_commits(self) -> list[str]:
        """Commits on the branch that the service did not publish."""
        self._ensure_trusted()
        trusted = self.trusted()
        head = self.head()
        if trusted is None:
            return self.git("rev-list", "HEAD").decode().split()
        if trusted == head:
            return []
        is_ancestor = subprocess.run(["git", "-C", str(self.root), "merge-base", "--is-ancestor", trusted, head]).returncode == 0
        if not is_ancestor:
            return ["branch-rewound:" + head]
        return self.git("rev-list", f"{trusted}..{head}").decode().split()

    def verify(self) -> dict:
        with self.lock(True):
            rec = self.recover()
            dirty = self.dirty_paths()
            foreign = self.foreign_commits()
        return {
            "head": self.head(),
            "trusted": self.trusted(),
            "clean": not dirty and not foreign,
            "out_of_band_paths": dirty,
            "out_of_band_commits": foreign,
            "recovery": rec,
        }

    def quarantine(self, dest: Path) -> dict:
        """Move out-of-band edits and commits aside without destroying them, then restore
        the last trusted revision. Saved as refs/quarantine/<stamp>-* and copied to dest."""
        stamp = time.strftime("%Y%m%dT%H%M%S")
        with self.lock(True):
            self.recover()
            dirty = self.dirty_paths()
            foreign = self.foreign_commits()
            if not dirty and not foreign:
                return {"quarantined": False, "message": "Nothing to quarantine; the store is clean."}
            out_dir = Path(dest) / stamp
            out_dir.mkdir(parents=True, exist_ok=True)
            report = {"quarantined": True, "stamp": stamp, "saved_to": str(out_dir), "refs": [], "paths": dirty, "commits": foreign}
            if dirty:
                index = self.git_dir / f"brain-index-q{os.getpid()}"
                env = {"GIT_INDEX_FILE": str(index)}
                try:
                    self.git("read-tree", "HEAD", env=env)
                    self.git("add", "-A", ".", env=env)
                    tree = self.git("write-tree", env=env).decode().strip()
                finally:
                    index.unlink(missing_ok=True)
                saved = self.git("commit-tree", tree, "-p", "HEAD", "-m", f"Quarantined working-tree edits {stamp}").decode().strip()
                ref = f"{QUARANTINE_PREFIX}{stamp}-worktree"
                self.git("update-ref", ref, saved)
                report["refs"].append(ref)
                (out_dir / "worktree.patch").write_bytes(self.git("diff", "--binary", "HEAD", saved))
            if foreign:
                head = self.head()
                ref = f"{QUARANTINE_PREFIX}{stamp}-commits"
                self.git("update-ref", ref, head)
                report["refs"].append(ref)
                trusted = self.trusted()
                if trusted:
                    (out_dir / "commits.patch").write_bytes(self.git("diff", "--binary", trusted, head))
                    self.git("update-ref", self.branch_ref(), trusted, head)
            self.git("reset", "-q", "--hard", "HEAD")
            self.git("clean", "-q", "-fd")
            (out_dir / "report.json").write_text(json.dumps(report, indent=2) + "\n")
            report["head"] = self.head()
            return report

    # ----- reading --------------------------------------------------------
    def snapshot(self, rev: str | None = None) -> "Snapshot":
        with self.lock(True):
            self.recover()
            rev = rev or self.head()
        return Snapshot(self, rev)

    # ----- publishing -----------------------------------------------------
    def publish(self, files: dict[str, bytes | None], message: str, expected_base: str) -> str:
        """Atomically publish file changes on top of expected_base. Returns the new revision."""
        with self.lock(True):
            self.recover()
            head = self.head()
            if head != expected_base:
                raise StaleRevision(f"Base revision {expected_base[:12]} is stale; current revision is {head[:12]}.")
            dirty = self.dirty_paths()
            foreign = self.foreign_commits()
            if dirty or foreign:
                what = dirty[:10] + [f"commit {c[:12]}" for c in foreign[:5]]
                raise OutOfBandEdit(
                    "The canonical store has changes made outside the Brain service: "
                    + ", ".join(what)
                    + ". Writes are blocked until they are reviewed (`brain verify`, then `brain quarantine`)."
                )
            index = self.git_dir / f"brain-index-{os.getpid()}"
            env = {"GIT_INDEX_FILE": str(index)}
            try:
                self.git("read-tree", head, env=env)
                for path, data in sorted(files.items()):
                    if data is None:
                        self.git("update-index", "--force-remove", "--", path, env=env)
                    else:
                        blob = self.git("hash-object", "-w", "--stdin", input=data).decode().strip()
                        self.git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
                tree = self.git("write-tree", env=env).decode().strip()
                _crash_point("after_objects")
                commit = self.git("commit-tree", tree, "-p", head, "-m", message).decode().strip()
                _crash_point("before_ref")
                self._marker.write_text(commit + "\n")
                _crash_point("after_marker")
                # One ref transaction: branch and trusted ref move together or not at all,
                # and each is a compare-and-swap against the revision read above.
                txn = f"start\nupdate {self.branch_ref()} {commit} {head}\nupdate {TRUSTED_REF} {commit} {head}\nprepare\ncommit\n"
                proc = subprocess.run(
                    ["git", "-C", str(self.root), "update-ref", "--stdin"],
                    input=txn.encode(),
                    capture_output=True,
                )
                if proc.returncode != 0:
                    self._marker.unlink(missing_ok=True)
                    raise StaleRevision("The branch moved during publication; resubmit against the current revision.")
                _crash_point("after_ref")
                self.git("reset", "-q", "--hard", commit)
                _crash_point("after_reset")
                self._marker.unlink()
                return commit
            finally:
                index.unlink(missing_ok=True)

    def find_op_revision(self, op_id: str) -> str | None:
        out = self.git("log", "--format=%H", "-F", f"--grep=Brain-Op: {op_id}", "-n", "1").decode().strip()
        return out or None


class Snapshot:
    """Read-only view of one committed revision."""

    def __init__(self, store: Store, rev: str):
        self.store = store
        self.rev = rev
        raw = store.git("ls-tree", "-r", "-z", "--name-only", rev).decode()
        self.paths = [p for p in raw.split("\0") if p]
        self._cache: dict[str, bytes] = {}

    def has(self, path: str) -> bool:
        return path in self._path_set

    @property
    def _path_set(self) -> set[str]:
        if not hasattr(self, "_ps"):
            self._ps = set(self.paths)
        return self._ps

    def read(self, path: str) -> bytes:
        if path not in self._cache:
            self._cache[path] = self.store.git("cat-file", "blob", f"{self.rev}:{path}")
        return self._cache[path]

    def read_json(self, path: str):
        return json.loads(self.read(path))

    def read_many(self, paths: list[str]) -> dict[str, bytes]:
        """Batch read through one cat-file process."""
        missing = [p for p in paths if p not in self._cache]
        if missing:
            req = "".join(f"{self.rev}:{p}\n" for p in missing).encode()
            out = self.store.git("cat-file", "--batch", input=req)
            pos = 0
            for p in missing:
                nl = out.index(b"\n", pos)
                header = out[pos:nl].decode().split()
                if header[-1] == "missing":
                    raise StoreError(f"missing object {p}")
                size = int(header[2])
                self._cache[p] = out[nl + 1 : nl + 1 + size]
                pos = nl + 1 + size + 1
        return {p: self._cache[p] for p in paths}

    def glob(self, prefix: str, suffix: str = "") -> list[str]:
        return [p for p in self.paths if p.startswith(prefix) and p.endswith(suffix)]


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")
