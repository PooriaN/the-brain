"""Encryption at rest for held-out material.

AES-256-CTR through `openssl enc` (key and IV passed with -K/-iv, plaintext piped
through stdin/stdout so it never touches disk), authenticated with HMAC-SHA256 over
magic + IV + ciphertext (encrypt-then-MAC). The 32-byte master key lives in the macOS
login Keychain; separate encryption and MAC keys are derived from it with HMAC.

File layout: MAGIC (8 bytes) | IV (16) | TAG (32) | CIPHERTEXT.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import shutil
import subprocess

MAGIC = b"BRBENCH1"
SERVICE = "the-brain-benchmark"
ACCOUNT = "heldout"


class CryptoError(Exception):
    pass


def openssl_path() -> str:
    for cand in ("/opt/homebrew/bin/openssl", shutil.which("openssl") or ""):
        if cand and os.path.exists(cand):
            return cand
    raise CryptoError("openssl not found")


def _subkeys(master: bytes) -> tuple[bytes, bytes]:
    if len(master) != 32:
        raise CryptoError("the master key must be 32 bytes")
    return hmac.new(master, b"enc", hashlib.sha256).digest(), hmac.new(master, b"mac", hashlib.sha256).digest()


def _ctr(data: bytes, key: bytes, iv: bytes, decrypt: bool) -> bytes:
    cmd = [openssl_path(), "enc", "-aes-256-ctr", "-nosalt", "-K", key.hex(), "-iv", iv.hex()]
    if decrypt:
        cmd.append("-d")
    proc = subprocess.run(cmd, input=data, capture_output=True)
    if proc.returncode != 0:
        raise CryptoError("openssl failed: " + proc.stderr.decode(errors="replace")[:200])
    return proc.stdout


def seal(plaintext: bytes, master: bytes) -> bytes:
    ek, mk = _subkeys(master)
    iv = secrets.token_bytes(16)  # fresh for every write; CTR must never reuse an IV under one key
    ct = _ctr(plaintext, ek, iv, decrypt=False)
    tag = hmac.new(mk, MAGIC + iv + ct, hashlib.sha256).digest()
    return MAGIC + iv + tag + ct


def unseal(blob: bytes, master: bytes) -> bytes:
    if not blob.startswith(MAGIC) or len(blob) < len(MAGIC) + 48:
        raise CryptoError("not a sealed benchmark file")
    ek, mk = _subkeys(master)
    iv = blob[8:24]
    tag = blob[24:56]
    ct = blob[56:]
    expect = hmac.new(mk, MAGIC + iv + ct, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expect):
        raise CryptoError("authentication failed: wrong key or the file was modified")
    return _ctr(ct, ek, iv, decrypt=True)


class KeychainKeyStore:
    """The master key as a generic password in the macOS login Keychain.

    The key is only ever handled inside this process and its `security` child
    processes; it is never printed.
    """

    def __init__(self, service: str = SERVICE, account: str = ACCOUNT):
        self.service, self.account = service, account

    def get(self) -> bytes | None:
        proc = subprocess.run(["security", "find-generic-password", "-s", self.service, "-a", self.account, "-w"], capture_output=True)
        if proc.returncode != 0:
            return None
        return bytes.fromhex(proc.stdout.decode().strip())

    def create(self) -> bytes:
        key = secrets.token_bytes(32)
        proc = subprocess.run(["security", "add-generic-password", "-U", "-s", self.service, "-a", self.account, "-w", key.hex()], capture_output=True)
        if proc.returncode != 0:
            raise CryptoError("could not store the key in the Keychain: " + proc.stderr.decode(errors="replace")[:200])
        if self.get() != key:
            raise CryptoError("the Keychain did not return the key that was stored")
        return key

    def delete(self) -> None:
        subprocess.run(["security", "delete-generic-password", "-s", self.service, "-a", self.account], capture_output=True)

    def get_or_create(self) -> bytes:
        return self.get() or self.create()


class MemoryKeyStore:
    """For tests: a key store that never touches the Keychain."""

    def __init__(self, key: bytes | None = None):
        self.key = key

    def get(self) -> bytes | None:
        return self.key

    def create(self) -> bytes:
        self.key = secrets.token_bytes(32)
        return self.key

    def delete(self) -> None:
        self.key = None

    def get_or_create(self) -> bytes:
        return self.get() or self.create()
