# Systems landscape for The Brain

Research date: 2026-09-28. Status: discovery evidence and proposals, not an architecture decision.

## Conclusion

The most useful comparison is between responsibilities, not product popularity. Karpathy describes maintained synthesis; OB1 offers portable capture and memory access; Cognee offers graph-backed knowledge processing; Onyx provides organisational retrieval and connector access controls; Letta provides persistent agent context. Their current implementations increasingly overlap. A binary choice between a wiki and vector search would miss that convergence.

For The Brain, the unresolved architectural question is what remains authoritative when raw evidence, generated synthesis, accepted decisions, and agent instructions disagree. No inspected source establishes a complete, evaluated solution for the user's intended combination of synthesis, execution support, and one organisational knowledge base.

## Method and limits

Inspected 12 primary sources below, including OB1 core server code. Other capabilities are documented by their maintainers, not independently exercised. No installations, forks, deployments, benchmark runs, or private-data imports were performed. Product documentation and default branches can change after this date. A feature absent from these pages is marked unverified, not absent from the product.

Official search extracts were used to locate sources, then current pages were opened where possible. Cognee's ACL page was available through an official indexed extract but failed direct opening; its claims warrant a fresh code-level check before reuse. Firecrawl was checked but its account request failed; web tools supplied the research. Discovery documents in this workspace supplied the user's goals, not external factual evidence.

## Comparative fit

| System or pattern | Durable knowledge unit and access | Relevant strength | Boundary to prove for The Brain |
| --- | --- | --- | --- |
| Karpathy LLM Wiki | Preserved sources plus interlinked Markdown synthesis; index and log | Knowledge accumulates through ingest, query, and lint [S1](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) | The pattern does not specify organisational authorization or measurable correctness |
| Open Brain / OB1 | Database thoughts exposed through MCP, with modular extensions | Multiple clients can use one store; governance sidecars distinguish evidence and instruction [S2](https://github.com/NateBJones-Projects/OB1), [S4](https://github.com/NateBJones-Projects/OB1/tree/main/schemas/agent-memory) | Core shared-key access must not be mistaken for user-level isolation |
| Cognee | Datasets processed into graphs, passages, and summaries | Multiple retrieval modes plus dataset lifecycle and permissions APIs [S5](https://docs.cognee.ai/api-reference/introduction), [S6](https://docs.cognee.ai/core-concepts/permissions-system/acl) | Test whether shared derived knowledge remains correct after correction or revocation |
| Onyx | Index of connected documents and access metadata | An organisational search baseline with explicit source permission options [S7](https://docs.onyx.app/admins/connectors/overview), [S9](https://docs.onyx.app/overview/core_features/internal_search) | Maintained synthesis and accepted decisions require separate evaluation |
| Letta | Agent-owned Git memory and organisation-owned shared repositories | Durable working context, history, and controlled context loading [S10](https://docs.letta.com/concepts/memfs), [S11](https://docs.letta.com/concepts/shared-memory) | Shared agent memory is not automatically an authoritative evidence base |

## Findings by system

### Karpathy: a synthesis pattern, not a finished platform

The original idea file specifies immutable raw sources, an LLM-maintained wiki, and conventions governing its maintenance. Ingestion updates linked pages; valuable answers can be filed back; lint checks contradictions, stale claims, missing links, and gaps. Git and Markdown make history and inspection straightforward. Karpathy reports useful index navigation around 100 sources and hundreds of pages, without a formal benchmark. [S1](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f)

Proposal: retain source/synthesis separation. Require every accepted synthesis to point to evidence versions. Evaluate correction propagation and unsupported answer write-back before treating the wiki as trusted execution context. The organizational extension needs explicit ownership and authorization beyond file collaboration.

### OB1: inspect the current modules, not only the original tutorial

The repository now lists persistent wiki pages, provenance chains, imports, dashboards, and governed agent memory. These are modular contributions, not evidence that all capabilities are enabled in the base installation. [S2](https://github.com/NateBJones-Projects/OB1)

The inspected core server generates an embedding and metadata for captured thoughts, exposes search/list/capture tools, and connects through MCP. It uses one access key with a service-role database client. Content upsert and embedding update are separate operations. This is evidence of the basic mechanism, not a runtime test or complete security audit. Cross-client availability does not establish cross-user isolation or atomic ingestion. [S3](https://github.com/NateBJones-Projects/OB1/blob/main/server/index.ts)

The Agent Memory extension documents provenance, confidence, scope, source references, review status, recall traces, and audit events. Agent-written memories begin as evidence-only and pending review; instruction use requires confirmation or trusted import. [S4](https://github.com/NateBJones-Projects/OB1/tree/main/schemas/agent-memory)

Proposal: use its capture contract and evidence/instruction distinction as references. Before adopting modules, trace actual deletion, permission enforcement, backup/restore, and failure recovery across the chosen composition. Do not infer these guarantees from the presence of similarly named extensions.

### Cognee: processing and retrieval substrate

The current API describes separate add, graph-construction, and search operations; combined remember/recall/improve routes; graph, passage, summary, lexical, and temporal retrieval modes; dataset deletion; raw-data access; and a Markdown export endpoint. Local and managed deployment paths are documented. Endpoint availability does not demonstrate a lossless export, successful correction of derived claims, or an accepted-decision workflow. [S5](https://docs.cognee.ai/api-reference/introduction)

The ACL documentation describes permissions attached to datasets and principals, combining grants from users, roles, and tenants. Its explanation consistently describes a union of grants, despite one passage suggesting more-specific overrides. Treat that inconsistency as a verification question; do not design around assumed deny precedence. [S6](https://docs.cognee.ai/core-concepts/permissions-system/acl)

Proposal: consider Cognee as a candidate retrieval/processing component if relationship-sensitive questions justify it. Test cross-dataset discovery, provenance retention, deletion of shared entities, permission changes, and export reconstruction. No performance or quality ranking is established by this review.

### Onyx: concrete lessons for organisational knowledge access

Connectors regularly synchronize sources. Document access can be private, public, or permission-synced; source permission sync is limited to listed connectors and Enterprise Edition. A public connector can expose privately sourced documents to all Onyx users. The documented defaults distinguish 30-minute refresh from 30-day removal pruning. Pausing a connector leaves already-indexed data accessible. These details matter more than a generic claim of freshness. [S7](https://docs.onyx.app/admins/connectors/overview)

Current permission documentation separates management permissions from document visibility. Group grants accumulate; group managers have scoped management; source access remains a separate control. Custom group permissions are Enterprise features, and the described model applies to v4.7 onward. [S8](https://docs.onyx.app/admins/permissions/understanding_permissions)

Search and chat both use connected organisational knowledge. The source describes retrieval, not a demonstrated process for continuously publishing source-grounded canonical synthesis. [S9](https://docs.onyx.app/overview/core_features/internal_search)

Proposal: use Onyx as an organizational retrieval baseline and study its connector/access separation. The Brain should define distinct freshness, deletion, and revocation service objectives. Portable export of all knowledge, provenance, permissions, and history remains unverified here.

### Letta: current Git memory differs from legacy memory-block descriptions

Current docs describe MemFS as agent-owned Git memory projected into a working checkout. Markdown under `system/` remains in context; other files are read as needed. MemFS has no semantic index by default. Commits record memory changes, and synchronization makes them available elsewhere. Background memory workers can use worktrees. [S10](https://docs.letta.com/concepts/memfs)

Organisation-owned shared repositories support knowledge and working files across attached agents. Changes become shared through commit/push/pull. Current guidance recommends repositories over legacy shared blocks and requires cloud-hosted agents for this shared-memory facility. Do not present old block-level concurrency behavior as the current repository model. [S11](https://docs.letta.com/concepts/shared-memory)

The Agent File repository documents an export format for prompts, messages, blocks, tools, and settings, but explicitly excludes archival passages and lists source-file support as future work. Its compatibility claims require target-runtime mapping. It should not be assumed to export all current MemFS/shared-repository state. [S12](https://github.com/letta-ai/agent-file/blob/main/README.md)

Proposal: borrow explicit separation between always-needed context and deeper references. Before selecting Letta as infrastructure, verify current identity/access policies, correction propagation into agent context, shared-history deletion, and a complete export/restore round trip.

## Proposed architecture principles to test

These are research recommendations, not adopted requirements or ADRs.

1. Keep one logical knowledge base with explicit scope and ownership. A unified experience does not require a single undifferentiated table or universal visibility.
2. Give raw evidence, extracted assertions, synthesis, accepted decisions, and agent instructions distinct identities and authority. An AI-generated answer should not become independent supporting evidence merely because it was saved.
3. Make indexes, embeddings, and generated views rebuildable from preserved evidence and recorded transformations. Export must include stable identities and relationships, not only text.
4. Separate read authorization from write authority. Agents may need broad retrieval within an authorized scope while consequential knowledge publication still needs accountable ownership.
5. Track dependencies so a changed source identifies affected synthesis and execution context. Mark affected knowledge stale until revalidated rather than silently keeping it authoritative.
6. Model correction, supersession, deletion, and access revocation separately. Historical audit retention and irreversible erasure have different semantics.
7. Assemble a bounded context package for each task, containing relevant sources, decisions, assumptions, conflicts, and missing information. Do not rely on loading the entire brain into every agent.
8. Record task outcomes and corrections as feedback. Compounding is demonstrated when subsequent work improves, not by counting captured notes or graph edges.

## Evaluation before selection

Use one representative professional workflow and the same source corpus for all candidates. Include enough historical and contradictory material to expose lifecycle failures. Proposed cases:

| Case | Observable result |
| --- | --- |
| Reuse a prior project lesson in a new project | Relevant lesson found with its original scope; unsupported generalization exposed |
| New contract contradicts an old meeting note | Current answer uses the appropriate authority and preserves the historical distinction |
| Correct a source after it produced several summaries | Affected summaries identified; stale versions cannot silently drive execution |
| Revoke one contributor's access | Search, synthesis, cached context, and citations respect the new authorization |
| Remove a source that supports a shared claim | Other evidence remains; dependent unsupported claims become unavailable or explicitly uncertain |
| Concurrent agents amend a decision | No silent lost update; visible resolution and accountable history |
| Restore on another runtime | Sources, identities, links, status, scope, and history survive the round trip |
| Ask an unanswerable question | System exposes missing evidence instead of writing a confident new memory |

Measure citation support, correct authority selection, missed relevant knowledge, stale-answer rate, leakage, update lag, latency, ingestion/query cost, and human review effort. No inspected maintainer claim substitutes for these project-specific results.

## Open decisions for the interview

- Which concrete workflow supplies the first acceptance corpus and expected outputs?
- What may be updated automatically, and who can establish an accepted decision?
- What makes a lesson reusable across projects rather than only true locally?
- Does organisational knowledge remain editable in source applications, in The Brain, or both? How is conflicting ownership resolved?
- How quickly must corrections, source deletion, and access revocation affect existing answers and agent context?
- Is portable data sufficient, or must the same capabilities run offline and on another runtime?
- Which information may never be combined or surfaced together, even within one organisational knowledge base?

## Source register

All inspected on 2026-09-28. These are primary maintainer sources; none is independent validation.

| ID | Source | Evidence boundary |
| --- | --- | --- |
| S1 | [Karpathy LLM Wiki gist](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) | Original conceptual pattern, not implementation or benchmark |
| S2 | [OB1 repository](https://github.com/NateBJones-Projects/OB1) | Current inventory of modular capabilities |
| S3 | [OB1 core server](https://github.com/NateBJones-Projects/OB1/blob/main/server/index.ts) | Direct code inspection of base MCP server only |
| S4 | [OB1 Agent Memory schema](https://github.com/NateBJones-Projects/OB1/tree/main/schemas/agent-memory) | Documented governance behavior, not enforcement audit |
| S5 | [Cognee API reference](https://docs.cognee.ai/api-reference/introduction) | Documented API and retrieval/lifecycle surfaces |
| S6 | [Cognee ACL](https://docs.cognee.ai/core-concepts/permissions-system/acl) | Official indexed extract; direct open failed; precedence wording needs verification |
| S7 | [Onyx connector administration](https://docs.onyx.app/admins/connectors/overview) | Access modes, synchronization and pruning defaults |
| S8 | [Onyx permissions](https://docs.onyx.app/admins/permissions/understanding_permissions) | v4.7+ management/access distinction and edition limits |
| S9 | [Onyx RAG and Search](https://docs.onyx.app/overview/core_features/internal_search) | Retrieval experience; no synthesis lifecycle evaluation |
| S10 | [Letta MemFS](https://docs.letta.com/concepts/memfs) | Current Git-based memory model |
| S11 | [Letta shared memory](https://docs.letta.com/concepts/shared-memory) | Current shared repository behavior and cloud requirement |
| S12 | [Letta Agent File](https://github.com/letta-ai/agent-file/blob/main/README.md) | Export format with explicit exclusions; current full-state fidelity unverified |
