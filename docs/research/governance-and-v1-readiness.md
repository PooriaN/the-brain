# Governance and local v1 readiness

Assessment dated 2026-09-29. Research and design challenge only. No code, runtime, credentials, installation, external write, or deployment was performed. This assessment incorporates the latest accepted answers supplied in the research brief; the decision register and roadmap still contained earlier open wording when inspected.

## Readiness decision

**Enough product choices are settled to design and build a bounded local M1.** Further general discovery is not a technical prerequisite. The remaining procedural gate is the working agreement's explicit confirmation of shared understanding and implementation start. Accepted design answers do not silently override that gate.

The latest answers establish approved promotion of reusable rules, including scoped authority for agreed team decisions in transcripts; labelled missing or reconstructed rationale; authorized retrieval beyond the starting subset; controlled writer handoff with offline drafts; canonical JSON/Markdown with generated document outputs; and automatic recovery with reviewed releases. These choices remove major architectural ambiguity. They should replace the stale open entries before implementation planning relies on the register.

M1 can use the existing local DOCX, project research, and clearly illustrative fixtures. It can accept semantic proposals from the current conversational agent without adding a model provider. Keep all authoritative state, validation, source viewing, review, and retrieval local. External client setup, cloud replication, social connectors, automatic model workers, and organizational rollout remain later capabilities with explicit seams.

## What deterministic enforcement can establish

**Proposed contract:** a custom MCP server should expose a shared application service, not merely a registry-reading tool followed by unrestricted writes. The same service must govern CLI imports, HTTP/UI actions, background workers, migrations, replication intake, and any local adapter. Authorization and validation occur at the mutation boundary.

Deterministic checks can establish authenticated actor and role, action permission, valid schema, permitted state transition, source-reference existence, expected revision, deduplication, required approval, and writer authority. They can require fields for evidence and rationale and distinguish missing values from invented ones. They cannot establish that a passage entails a claim, that every relevant exception was found, or that a person's statement expresses binding team agreement.

For transcript decisions, extraction creates candidates with speaker, scope, wording, and evidence. A configured authority policy can allow recording a decision explicitly made by an authorized person without asking them to decide twice. The semantic judgment that a passage constitutes such a decision still needs calibrated evaluation and escalation when ambiguous. Approved reusable rules must retain their applicability and approval revision.

## Atomic checks and a single publication boundary

A stale registry check followed by a write is unsafe: another writer may change the record, evidence, policy, or approval between them. Each proposal should identify its base record revisions, policy version, evidence revisions, stable operation ID, and exact proposed content. Approval binds to this content, not a mutable proposal name.

Validate the relevant preconditions and publish in one serialized operation or transactional boundary. Reject conflicting revisions, then recompute the proposal or require renewed review where material. HTTP `If-Match` is a documented mechanism for preventing lost updates on a resource; it does not itself supply a transaction across multiple knowledge records. [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html#name-if-match).

**Proposed file-based design:** immutable revision bundles with a manifest and checksums, plus one atomically advanced committed-head reference, can preserve canonical JSON/Markdown. Readers only expose complete committed bundles. A journal records interrupted attempts and recovery. The exact filesystem durability and locking implementation must be proved with crash tests; renaming several independent files is not a multi-file transaction.

Declare authority by record type so JSON and Markdown do not independently redefine the same accepted fact. Generated Word, spreadsheet, HTML, and Project exports carry their source commit. Editing an export produces an import/proposal, not a silent canonical overwrite. Rebuildable indexes never become the authority.

For later handoff, reserve an authority generation or fencing token in the commit contract. An old writer must not publish after authority changes. M1 can test this state machine locally without provisioning cloud infrastructure. Offline edits remain drafts against known revisions until the active authority accepts them.

## Direct writes and honest guarantees

MCP cannot prevent a user or agent with equivalent filesystem permissions from editing canonical files directly. Enforce the strongest practical boundary: give ordinary clients read access and proposal submission, keep publication credentials in the service, and route generated-file edits through import. Detect out-of-band hash changes and quarantine inconsistent state before serving it.

On a single-user laptop, permissions shared with the host owner remain a trust boundary. State the guarantee as “all supported application writes pass the commit gate,” not “no process can bypass governance.” A host administrator can bypass an application boundary. Tests should prove rejection of known bypass routes and detection of unsupported edits, not claim impossible universal prevention.

Likewise, reliable automatic registration requires receipts, durable pending items, idempotent submission, and reconciliation against observable sessions and sources. An integration cannot capture a decision in a conversation it never receives. Record capture coverage and unresolved items. “No missed decisions” is not supportable when external-chat visibility is incomplete.

## Lightweight review

Show one compact change card: what changes, why, the supporting passage, consequential uncertainty, and affected knowledge. Expand technical checks and revision history on demand. Permit approve, correct, reject, or defer, with grouped review for related changes. Automatic routine capture should not flood the user with trivial approvals. Material changes to evidence or proposal content invalidate the relevant approval.

Recovery and release remain distinct. Safe job retries, reconciliation, and index rebuilds can follow standing rules; a candidate behavioral fix produces a tested release proposal. The system must not weaken its own policy or acceptance criteria to obtain a passing result.

## Concrete M1 acceptance tests

1. Preserve the supplied source's byte hash and identifiable extraction revision.
2. Record a claim with a resolvable passage, qualifications, and explicitly missing rationale.
3. Submit the same operation twice and observe one accepted change.
4. Race two proposals from the same base and reject the stale conflicting commit.
5. Change evidence or policy after approval and prevent stale publication.
6. Interrupt each commit stage; restart into either the prior complete state or the new complete state.
7. Exercise MCP, UI, CLI, and worker entrypoints against the same denied mutation.
8. Modify a canonical file out of band and detect the discrepancy without silently accepting it.
9. Approve a scoped rule, retain transcript attribution, and reject unauthorized promotion.
10. Generate documents from the accepted commit, correct the source, and invalidate affected derivatives.
11. Retrieve across authorized subsets while respecting a source-restricted task.
12. Resume offline drafts under a newer authority generation without overwriting accepted records.

Numeric performance targets can follow measured M1 workloads. The build still needs ordinary engineering choices and explicit local acceptance criteria, but cloud provider, social access, and a complete ontology are not blockers.

## Agent Reach as inspiration

The current public README describes ordered platform backends, health checks, and routing, with agents invoking upstream tools directly. This is useful inspiration for adapter capability discovery and explicit fallback status. It is not a demonstrated transactional governance layer. Authentication and reading behavior vary by backend. [Agent Reach README](https://raw.githubusercontent.com/Panniantong/Agent-Reach/main/docs/README_en.md).

Historical local memory records a Fygment-managed `DO_NOT_INSTALL` verdict for an earlier reviewed package. That is a dated trust decision, not a fresh assessment of today's repository, and it must not be silently overridden. The existing bounded X reader remains a separate adapter candidate. No Agent Reach command, installer, diagnostic, cookie access, or update was run here; borrowing design ideas does not require executing the package.
