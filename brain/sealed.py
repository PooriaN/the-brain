"""Sealed evidence: per-source encryption keys, so evidence can be erased (D-048).

A sealed source keeps its original and its passages encrypted in the Git store, each
source with its own 256-bit key held outside the store (the macOS login Keychain by
default). Erasing a source means destroying its key ("crypto-shredding"): the history
keeps unreadable ciphertext, so the store stays append-only and tamper-evident while
the content is gone.

Format "brseal-1": MAGIC | iv(16) | AES-256-CTR ciphertext | HMAC-SHA256 tag(32).
The encryption and MAC keys are derived from the source key with HMAC. Encryption uses
the openssl command line (no extra Python packages); integrity is checked before any
decryption.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import shutil
import subprocess

MAGIC = b"BRSEAL1\n"
SCHEME = "brseal-1"
SERVICE = "the-brain-vault"


class SealError(Exception):
    pass


class Shredded(SealError):
    """The key is gone: the content can no longer be read by anyone."""


def _openssl() -> str:
    for c in ("/opt/homebrew/bin/openssl", "/usr/local/bin/openssl", shutil.which("openssl") or ""):
        if c and os.path.exists(c):
            return c
    raise SealError("openssl is not available")


def _ctr(key: bytes, iv: bytes, data: bytes) -> bytes:
    r = subprocess.run(
        [_openssl(), "enc", "-aes-256-ctr", "-nosalt", "-K", key.hex(), "-iv", iv.hex()],
        input=data, capture_output=True, check=False,
    )
    if r.returncode != 0:
        raise SealError(f"openssl failed: {r.stderr.decode(errors='replace').strip()}")
    return r.stdout


def _keys(key: bytes) -> tuple[bytes, bytes]:
    return hmac.new(key, b"enc", hashlib.sha256).digest(), hmac.new(key, b"mac", hashlib.sha256).digest()


def seal(key: bytes, plaintext: bytes) -> bytes:
    enc, mac = _keys(key)
    iv = secrets.token_bytes(16)
    body = MAGIC + iv + _ctr(enc, iv, plaintext)
    return body + hmac.new(mac, body, hashlib.sha256).digest()


def unseal(key: bytes, blob: bytes) -> bytes:
    if not blob.startswith(MAGIC) or len(blob) < len(MAGIC) + 48:
        raise SealError("not a sealed blob")
    enc, mac = _keys(key)
    body, tag = blob[:-32], blob[-32:]
    if not hmac.compare_digest(tag, hmac.new(mac, body, hashlib.sha256).digest()):
        raise SealError("integrity check failed: wrong key or tampered ciphertext")
    iv = body[len(MAGIC) : len(MAGIC) + 16]
    return _ctr(enc, iv, body[len(MAGIC) + 16 :])


# ----- key stores ---------------------------------------------------------


class MemoryKeys:
    """In-process key store for tests."""

    def __init__(self):
        self.keys: dict[str, bytes] = {}

    def put(self, name: str, key: bytes) -> None:
        self.keys[name] = key

    def get(self, name: str) -> bytes | None:
        return self.keys.get(name)

    def destroy(self, name: str) -> bool:
        return self.keys.pop(name, None) is not None


class KeychainKeys:
    """Keys in the macOS login Keychain, one generic password per source."""

    def __init__(self, service: str = SERVICE):
        self.service = service
        self._cache: dict[str, bytes] = {}

    def put(self, name: str, key: bytes) -> None:
        r = subprocess.run(
            ["/usr/bin/security", "add-generic-password", "-U", "-s", self.service, "-a", name, "-w", key.hex()],
            capture_output=True, check=False,
        )
        if r.returncode != 0:
            raise SealError(f"could not store the key in the Keychain: {r.stderr.decode(errors='replace').strip()}")
        self._cache[name] = key

    def get(self, name: str) -> bytes | None:
        if name in self._cache:
            return self._cache[name]
        r = subprocess.run(
            ["/usr/bin/security", "find-generic-password", "-s", self.service, "-a", name, "-w"], capture_output=True, check=False
        )
        if r.returncode != 0:
            return None
        key = bytes.fromhex(r.stdout.decode().strip())
        self._cache[name] = key
        return key

    def destroy(self, name: str) -> bool:
        self._cache.pop(name, None)
        r = subprocess.run(["/usr/bin/security", "delete-generic-password", "-s", self.service, "-a", name], capture_output=True, check=False)
        return r.returncode == 0


def default_keys():
    if os.environ.get("BRAIN_KEYSTORE") == "memory":
        return _MEMORY
    return KeychainKeys(os.environ.get("BRAIN_KEYCHAIN_SERVICE", SERVICE))


_MEMORY = MemoryKeys()


# ----- reading sources, sealed or not ---------------------------------------


def new_key() -> bytes:
    return secrets.token_bytes(32)


def is_sealed(meta: dict) -> bool:
    return bool(meta.get("sealed"))


def read_passages(snap, sid: str, keys=None) -> list[dict]:
    """Passages of a source; [] when the source was shredded (its key is gone)."""
    plain = f"sources/{sid}/passages.json"
    if snap.has(plain):
        return snap.read_json(plain)
    sealed_path = f"sources/{sid}/passages.sealed"
    if not snap.has(sealed_path):
        return []
    key = (keys or default_keys()).get(sid)
    if key is None:
        if snap.has(f"sources/{sid}/shredded.json"):
            return []
        raise SealError(f"the key for sealed source {sid} is not available (Keychain locked or missing)")
    return json.loads(unseal(key, snap.read(sealed_path)))


def read_original(snap, meta: dict, keys=None) -> bytes | None:
    """Original bytes, or None when shredded."""
    path = meta["original"]
    if not is_sealed(meta):
        return snap.read(path)
    key = (keys or default_keys()).get(meta["id"])
    if key is None:
        if snap.has(f"sources/{meta['id']}/shredded.json"):
            return None
        raise SealError(f"the key for sealed source {meta['id']} is not available (Keychain locked or missing)")
    return unseal(key, snap.read(path))


def readable(meta: dict, keys=None) -> bool:
    return not is_sealed(meta) or (keys or default_keys()).get(meta["id"]) is not None
