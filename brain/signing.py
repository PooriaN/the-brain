"""Signed approvals for a team (D-051).

Every accept or reject is a statement signed with the reviewer's own SSH key through
`ssh-keygen -Y sign`. Keys are passphrase-protected and never loaded into an agent, so
signing needs the person at a terminal: an agent with shell access cannot approve.

Members live in the store (members.json): their public keys, kind (human or agent) and
roles. Only human owners and approvers can approve; agents can never count. A space can
require more than one approval. Revoked keys stay listed with their revocation time, so
approvals made before it remain checkable.

Statement (canonical JSON, signed under the namespace below):
  {record, status, content_hash, nonce, member, at, note}
It binds the exact content being approved; a nonce stops replays.
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path

NAMESPACE = "the-brain-approval@v1"
MEMBERS = "members.json"
ROLES = {"owner", "approver", "contributor"}
APPROVER_ROLES = {"owner", "approver"}
KEYGEN = "/usr/bin/ssh-keygen"


class SignatureError(Exception):
    pass


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def statement(record: str, status: str, content_hash: str, member: str, at: str, note: str = "", nonce: str | None = None) -> dict:
    return {"record": record, "status": status, "content_hash": content_hash, "nonce": nonce or secrets.token_hex(12),
            "member": member, "at": at, "note": note, "namespace": NAMESPACE}


def sign(key_path: str | os.PathLike, data: bytes) -> str:
    """Sign with ssh-keygen. With a passphrase-protected key it prompts on the terminal."""
    key = Path(key_path).expanduser()
    if not key.exists():
        raise SignatureError(f"signing key {key} not found")
    with tempfile.TemporaryDirectory() as t:
        msg = Path(t) / "statement"
        msg.write_bytes(data)
        r = subprocess.run([KEYGEN, "-Y", "sign", "-q", "-f", str(key), "-n", NAMESPACE, str(msg)], check=False,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        sig = Path(str(msg) + ".sig")
        if r.returncode != 0 or not sig.exists():
            raise SignatureError(f"signing failed: {r.stderr.decode(errors='replace').strip()}")
        return sig.read_text()


def verify(pubkey: str, principal: str, data: bytes, signature: str) -> bool:
    with tempfile.TemporaryDirectory() as t:
        allowed = Path(t) / "allowed_signers"
        allowed.write_text(f'{principal} namespaces="{NAMESPACE}" {pubkey.strip()}\n')
        sig = Path(t) / "sig"
        sig.write_text(signature)
        r = subprocess.run([KEYGEN, "-Y", "verify", "-f", str(allowed), "-I", principal, "-n", NAMESPACE, "-s", str(sig)],
                           input=data, capture_output=True, check=False)
        return r.returncode == 0


def key_is_protected(key_path: str | os.PathLike) -> bool:
    """True if the private key needs a passphrase (an empty one fails)."""
    r = subprocess.run([KEYGEN, "-y", "-P", "", "-f", str(Path(key_path).expanduser())], capture_output=True, check=False)
    return r.returncode != 0


def public_key(key_path: str | os.PathLike) -> str:
    pub = Path(str(Path(key_path).expanduser()) + ".pub")
    if not pub.exists():
        raise SignatureError(f"public key {pub} not found")
    parts = pub.read_text().split()
    return " ".join(parts[:2])


# ----- membership ------------------------------------------------------------


def load(snap) -> dict | None:
    return snap.read_json(MEMBERS) if snap.has(MEMBERS) else None


def member(members: dict, member_id: str) -> dict | None:
    return next((m for m in members.get("members", []) if m["id"] == member_id), None)


def valid_keys(m: dict, at: str | None = None) -> list[str]:
    """Keys usable for a signature made at `at` (ISO time): added before, not revoked before."""
    out = []
    for k in m.get("keys", []):
        if at and k.get("added") and k["added"] > at:
            continue
        if k.get("revoked") and (at is None or k["revoked"] <= at):
            continue
        out.append(k["pubkey"])
    return out


def required_approvals(members: dict, space: str | None) -> int:
    pol = members.get("policy", {})
    spaces = pol.get("spaces", {})
    return int((spaces.get(space) or {}).get("min_approvals") or pol.get("default_min_approvals", 1))


def check_signed(members: dict, signed: dict, now: str) -> tuple[dict, list[str]]:
    """Verify a signed statement against the member list. Returns (statement, errors)."""
    errs: list[str] = []
    st = signed.get("statement") or {}
    sig = signed.get("signature") or ""
    if st.get("namespace") != NAMESPACE:
        errs.append("statement namespace is wrong")
    m = member(members, st.get("member", ""))
    if not m:
        return st, errs + [f"unknown member {st.get('member')!r}"]
    if m.get("kind") != "human":
        errs.append(f"{m['id']} is an agent identity: agents can propose but never approve (D-051)")
    if not APPROVER_ROLES & set(m.get("roles", [])):
        errs.append(f"{m['id']} has no approver role")
    if st.get("at", "") > now:
        errs.append("statement is dated in the future")
    data = canonical(st)
    if not any(verify(k, m["id"], data, sig) for k in valid_keys(m, st.get("at"))):
        errs.append(f"signature does not verify for {m['id']} (wrong key, revoked key or altered statement)")
    return st, errs
