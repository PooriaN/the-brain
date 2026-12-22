# Local authority, cloud continuation and safe resynchronisation

29 September 2026. Proposed architecture choices, not an adopted implementation. Scope: the user's idea of running The Brain locally, maintaining a live cloud copy, continuing through the cloud while the laptop is unavailable, and synchronising before local work resumes. Six primary sources inform this analysis. No replication system was installed.

## The proposal is feasible, with one decisive choice

The cloud copy would be an active replica capable of taking over, rather than only a backup. The laptop could be the preferred place to work without being the permanent sole authority. Authority would either move through a controlled handoff or be shared through an explicitly designed merge protocol.

The decisive question is whether the disconnected laptop must remain writable while the cloud also accepts changes. If not, a single authoritative writer can move between them. If yes, the system is multi-writer even when only one person uses it: background ingestion, two devices and delayed requests can all write concurrently.

This distinction concerns accepted knowledge and approvals. We can separately allow offline capture or drafting without treating it as immediately accepted shared state.

## Why “the laptop is offline” is insufficient

Imagine the laptop loses Wi-Fi but continues running. From the cloud's perspective, this can look like sleep, a crash or a delayed connection. The cloud cannot infer which happened from a missed heartbeat alone. Distributed-locking research explains why timeouts are imperfect failure detectors and why delayed work can resume after a lease expires. [Kleppmann, “How to do distributed locking,” sections “Making the lock safe with fencing” and “Using time to solve consensus.”](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html)

Suppose both copies contain an estimate of six weeks. While disconnected, the laptop records eight weeks after reviewing a new constraint. Meanwhile, a cloud conversation approves the six-week plan. Resynchronising files or selecting the later timestamp cannot establish whether that approval considered the constraint. Clock time does not answer the business question. Both records and their evidence must survive, with the approval's dependency on the earlier estimate visible.

The same issue applies to entity merges, source deletions, permissions and ontology changes. Two replicas can become byte-for-byte consistent while preserving the wrong business interpretation.

## Option one: controlled single-writer handoff

The laptop is the preferred writer while it holds valid authority. Changes flow continuously to the cloud. When authority transfers, the cloud starts a new writer epoch. Before the laptop resumes authoritative work, it checks the current epoch, catches up, verifies the state and receives authority explicitly.

A lease alone is insufficient. A monotonic fencing token lets a cooperating write target reject work from an earlier holder. This check must occur where canonical changes and relevant side effects are accepted. Merely storing a token independently in two disconnected databases does not enforce one writer. The proposed protocol must prevent the isolated former holder from committing canonical changes. [Kleppmann, fencing section.](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html)

A coordination service or witness can decide authority; a two-copy system should not let each side independently promote itself after losing contact. Explicit manual handoff is another possible operating policy. In either case, isolated canonical writes must stop when valid authority cannot be established. Offline notes can enter a clearly marked outbox for later reconciliation.

Safe return is more than “copy cloud files back”: stop stale workers, reconcile acknowledged positions, fetch missing originals, apply pending deletion and access changes, validate schema compatibility, then transfer authority. Any local changes absent from the cloud require recovery, not silent overwriting. This design is simpler semantically, but coordination availability limits authoritative offline work.

## Option two: independent offline writes with reconciliation

Both sides accept changes while disconnected. Each operation records a stable identity, actor, source revision and causal history. Reconnection exchanges operations and detects concurrent changes. Retrying a submission must not duplicate a source or decision.

CRDT research establishes mathematical conditions under which state-based or operation-based replicas converge asynchronously. It includes sequences, sets and other useful structures. Those convergence guarantees do not choose the correct commercial estimate or determine whether a changed claim remains approved. [Shapiro et al., “A comprehensive study of Convergent and Commutative Replicated Data Types,” Abstract and replication model.](https://pages.lip6.fr/Marc.Shapiro/papers/Comprehensive-CRDTs-RR7506-2011-01.pdf)

For The Brain, independent captures and annotations are relatively natural candidates for merging. Concurrent alternative assertions should remain separately attributed. Approval should reference an exact proposal revision; changing that proposal should trigger revalidation rather than moving approval to the new text. Candidate entity merges and conflicting ontology edits need domain-specific resolution. A last-writer-wins policy may suit a display preference, but should not silently decide these matters.

The local-first research agenda supports offline availability, ownership and collaboration, while identifying synchronization and history comprehension as substantial design work. Its prototypes are evidence for feasibility, not validation of this knowledge model. [Ink & Switch, “Local-first software,” sections “CRDTs as a foundational technology” and “Visualizing document history is important.”](https://www.inkandswitch.com/essay/local-first/)

## What “immediate replication” can mean

Near-immediate synchronization is a measurable target, not zero latency. The interface should distinguish locally saved, replicated to durable cloud storage, and fully enriched/searchable. An original recording may still be uploading after its metadata arrives.

**Recovery point objective, RPO**, describes acceptable loss of acknowledged work. Asynchronous replication can lose the latest unreplicated changes if the laptop fails permanently. **Recovery time objective, RTO**, describes acceptable interruption before useful service resumes. Promotion speed alone excludes missing media, stale indexes and policy checks.

Synchronous replication can wait for remote durability before acknowledging a protected write, at the cost of network latency and inability to complete that guarantee during disconnection. PostgreSQL documents these trade-offs and separately distinguishes remote receipt, durable flush and application of changes. Its replication machinery is an example, not our selected stack. Database replication also does not automatically copy external files or restart application jobs safely. [PostgreSQL 18, “26.2.5 Streaming Replication” and “26.2.8 Synchronous Replication.”](https://www.postgresql.org/docs/current/warm-standby.html)

## Replication, backup and deletion are separate contracts

A live replica can faithfully reproduce an accidental deletion or corrupt application update. Independent recoverable history is still needed, with tested restoration of sources, knowledge, identities, policies and relevant job state. Restoring an old backup must not silently re-enable revoked access or resurrect deliberately removed content.

For a local database, use database-aware capture. SQLite's Online Backup API creates a consistent database snapshot while permitting incremental copying; it is not a two-way authority-transfer or semantic-merge protocol. [SQLite, “Online Backup API.”](https://sqlite.org/backup.html)

SQLite WAL uses associated state and requires participating processes on the same host; its documentation excludes network-filesystem operation. That is a concrete reason not to confuse generic folder synchronization with safe live database replication. It does not prohibit a properly designed application replication layer. [SQLite, “Write-Ahead Logging,” disadvantages and concurrency.](https://sqlite.org/wal.html)

Access changes and deletion markers must travel with the knowledge. A returning replica should apply them before serving shared results. Offline content already downloaded cannot be remotely recalled reliably. Retention and tombstone policies must account for long-disconnected devices so an old copy cannot revive deleted records.

## Project folders as projections

Local project folders can contain selected notes, articles, sources and structured context from the unified brain. Treat them as projections, with a manifest recording canonical IDs, included revisions, export time, ownership, access scope and intended edit behavior. Deleting a projected file must not implicitly delete global knowledge.

User-authored additions need their own ownership and import path. Refreshing a projection should preserve them and report upstream changes. Partial exports are useful working sets, not full replicas or complete backups. The manifest makes their limits inspectable.

## Conditional recommendation

If the user wants cloud continuation while the laptop sleeps, with offline reading and capture sufficient, evaluate controlled single-writer operation with a durable local outbox and explicit handoff. If full offline knowledge editing must continue concurrently, evaluate multi-writer replication from the start and reserve coordination or review for consequential semantic changes.

Before choosing technology, decide the required offline actions, tolerated unreplicated work, acceptable recovery delay and treatment of the six-versus-eight-week scenario. Test disconnection while both copies remain alive, delayed writes, failed uploads, stale approvals, deleted sources and restored backups. Passing a normal sync demonstration would not establish safe failover.
