# Security policy

## Reporting a vulnerability

Please report security problems privately through GitHub's private vulnerability reporting: open the repository's **Security** tab and choose **Report a vulnerability**. Do not open a public issue.

Include what you found, how to reproduce it, and what an attacker could do with it. You should receive an acknowledgement within a week. This is a research project maintained in spare time, so fixes may take longer; we will keep you informed.

## Scope

Of most interest:

- the intake guard (`brain/guard.py`): secrets that are not redacted, or work material that is not held;
- sealed evidence (`brain/sealed.py`) and the benchmark's encrypted held-out set (`brain/bench/crypto.py`);
- signed approvals (`brain/signing.py`, `brain/approval.py`): any way for an agent, or anyone without the key, to accept a record;
- the governed writer (`brain/service.py`, `brain/store.py`): writes that bypass validation, or out-of-band edits that go undetected;
- the MCP server (`brain/mcp_server.py`): tools that write or approve when they should not.

Out of scope: problems that need an attacker who already controls your user account, and vulnerabilities in optional third-party software (report those upstream).

## Your own data

The Brain runs locally. Your store, keys and transcripts never belong in a repository: the provided `.gitignore` excludes them. Encryption keys for sealed sources and the benchmark are kept in the macOS login Keychain; signed approvals use your own SSH keys.
