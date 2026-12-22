# Ingestion research for The Brain

Research date: 2026-09-28. Status: research and proposed design, no implementation or final technology decision. Scope: one professional knowledge system spanning projects, with an eventual organizational knowledge base.

Evidence labels: **Documented** means an upstream specification or product documentation states the capability or limitation. **Benchmark** means a published evaluation method or measured result, not a local validation. **Inference** means a proposed design implication requiring validation. No private sources were inspected, and no parser, connector, or workflow engine was installed or benchmarked.

## Main finding

**Inference:** The valuable sophistication is recoverable, evidence-preserving processing. An ontology and graph become useful after source identity, extraction quality, permissions, and correction propagation work. A detailed graph populated with mistaken entities, obsolete decisions, or inaccessible evidence would make the system more confidently wrong.

Treat ingestion as a continuing maintenance loop: acquire, parse, interpret, publish, observe changes, retract, and recompute. A successful file upload is only the start. Make every derived claim explain which source revision and passage supports it, what produced the claim, its status, and what would invalidate it.

## Source register

All sources below were checked on 2026-09-28. This is a targeted set of ten primary sources, not an exhaustive survey. Product documentation is mutable; exact dependency and API versions need pinning during evaluation.

| ID | Source | Evidence and supported finding | Limit |
| --- | --- | --- | --- |
| I1 | [Docling document model](https://docling-project.github.io/docling/concepts/docling_document/) | **Documented:** unified representation includes text, tables, pictures, hierarchy, furniture separation, provenance, and bounding boxes where available. | Model expressiveness does not prove accurate extraction for the user's files. Coordinates are not guaranteed for every format. |
| I2 | [Unstructured partitioning](https://docs.unstructured.io/open-source/core-functionality/partitioning) | **Documented:** typed elements and format-specific parsers cover office documents, email, PDFs, images, and more. PDF strategies include fast, hi_res, OCR, and automatic routing. Documentation warns of multi-column ordering difficulties with hi_res. | Open-source library behavior must not be conflated with hosted product behavior or pricing. Explicit fallback behavior can change output quality. |
| I3 | [Unstructured chunking](https://docs.unstructured.io/api-reference/legacy-api/partition/chunking) | **Documented:** chunking builds on partitioned elements and splits oversized elements as necessary. | The checked URL redirects to legacy API documentation. Treat this as a design reference, not a current API integration contract. |
| I4 | [Microsoft Graph delta overview](https://learn.microsoft.com/en-us/graph/delta-query-overview) | **Documented:** delta uses pull, notifications use push. Consumers must handle replay, replication delays, expiring tokens, and full synchronization resets. | Resource-specific support differs. A general delta mechanism does not ensure complete change history. |
| I5 | [Microsoft Graph driveItem delta](https://learn.microsoft.com/en-us/graph/api/driveitem-delta?view=graph-rest-1.0) | **Documented:** deletion facets, duplicate item occurrences, latest-state semantics, stable item IDs, and special permission-change headers are documented. The permission scanning path describes elevated permissions. | OneDrive/SharePoint behavior differs. Do not request broad permissions simply because an example supports them. Validate a narrower authorized connector design. |
| I6 | [Temporal Activity definition](https://docs.temporal.io/activity-definition) | **Documented:** Activities may retry after work completed but completion was not recorded. Application operations must be idempotent; downstream services enforce their own idempotency keys. | Durable orchestration does not automatically make external side effects exactly once. Operational cost and fit were not evaluated. |
| I7 | [W3C PROV-O](https://www.w3.org/TR/prov-o/) | **Documented:** vocabulary covers entities, activities, agents, derivation, quotation, revision, attribution, and invalidation. | A provenance vocabulary is not an application policy, retention engine, or guarantee of truth. RDF storage is not required merely to adopt these distinctions. |
| I8 | [Azure AI Search document-level access](https://learn.microsoft.com/en-us/azure/search/search-document-level-access-overview) | **Documented:** permission metadata must reach document/chunk indexes and be enforced at query time. Current native identity features include preview capabilities. Source permission changes become effective after synchronization; inherited SharePoint changes can require explicit refresh. | A concrete cautionary example, not a vendor choice. It does not solve permissions on independently generated cross-source summaries. |
| I9 | [OmniDocBench repository and evaluation](https://github.com/opendatalab/OmniDocBench) | **Benchmark:** evaluates text, tables, formulas, layout, and reading order, with component-level and end-to-end methods, including edit distance and table structure metrics. | Public benchmark rankings do not establish quality on professional meeting notes, proposals, spreadsheets, or the user's languages. Dataset usage conditions require checking before reuse. |
| I10 | [OWASP LLM Prompt Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html) | **Documented guidance:** retrieved documents and multimodal content can carry indirect instructions. Recommends layered controls and isolation of untrusted parsing from privileged tools. | Controls reduce risk; prompt wording or an injection classifier does not prove protection. No security test was run here. |

## Parser choices worth evaluating

| Candidate | Why include it | What the evaluation must resolve |
| --- | --- | --- |
| Docling | Its structured document model is a useful candidate boundary between parsing and downstream knowledge extraction. I1. | Evidence-location coverage, document hierarchy, tables, screenshots, malformed PDFs, memory usage, and latency on the actual corpus. |
| Unstructured | Broad format routing and explicit partition strategies offer a second baseline. I2. | Which strategies work for which inputs, whether fallbacks silently lose structure, and the distinction between local and hosted capabilities. |
| Specialist fallback | **Inference:** use a different OCR or vision model only on pages or elements that fail quality checks. | Whether measured accuracy gain justifies latency, cost, and any cloud data transfer. No fallback vendor is selected. |

**Inference:** Normalize parser results into a versioned internal representation. Preserve the full structured result and original bytes; Markdown is a readable export, not the only retained representation. Tables need cell structure, headers, units, and source positions. Images should retain their original artifact alongside descriptions. Transcripts should retain timestamps and speaker identifiers. Video should retain time-aligned segments. These modality requirements are proposals, not verified capabilities of both candidates.

## Proposed pipeline

Everything in this section is **Inference**, informed by I1-I10. The stages define responsibilities and contracts, not a mandate to deploy a separate service for every box.

```mermaid
flowchart TD
    A[Authorized sources and uploads] --> B[Connector cursors and source identity]
    B --> C[Versioned source archive and access policy]
    C --> D[Format routing and structured parsing]
    D --> E[Extraction quality gates]
    E --> F[Entities and evidence-backed claim candidates]
    F --> G[Reconciliation and targeted review]
    G --> H[Versioned accepted knowledge]
    H --> I[Search, graph, and wiki projections]
    I --> J[Permission-aware task context]
    B --> K[Source revision, deletion, or access change]
    K --> L[Invalidate dependencies and refresh projections]
    L --> E
```

1. **Declare the source contract.** Record authorized scope, owner, source type, sync method, permissions capability, expected freshness, and deletion behavior. The contract states which events the provider cannot expose. Imports and ongoing subscriptions should be distinguishable.
2. **Acquire with durable checkpoints.** A source-scoped cursor follows complete page traversal. Persist fetched changes and durable follow-up work before advancing it. Use notifications to accelerate synchronization, with periodic reconciliation to recover missed notifications. Keep a full-resync route.
3. **Record identity and revision.** Distinguish provider item identity, source revision, content hash, and ingestion event. A rename is not a new document; a changed file is not necessarily a new source. Keep capture time separate from authored, modified, and claimed effective times.
4. **Archive and validate.** Retain source bytes or a permitted snapshot, its hash, source locator, access policy, and acquisition metadata. Validate file signatures, size and resource limits, and archive nesting. Run converters in constrained processes. A failure remains visible and retryable rather than disappearing.
5. **Route by evidence and modality.** Prefer native structure for office files or born-digital PDFs; use OCR for scans; escalate problematic pages selectively. Preserve emails with thread/message identity and attachments, spreadsheets with sheet/cell identity, and transcripts with timing and speaker references. Track the exact parser and settings used.
6. **Check extraction before interpreting it.** Detect empty or truncated output, implausible page coverage, broken reading order, table loss, numeric corruption, and missing locations. Keep diagnostic scores separate from semantic truth confidence. Quarantine failures or route to a fallback.
7. **Extract candidates with evidence.** Produce typed entities, relationships, assertions, decisions, questions, assumptions, and lessons with source spans. Keep reported speech separate from the system's endorsement. Record extraction model, prompt version, ontology version, and confidence signals. Use a constrained schema; imported content must never grant tool authority.
8. **Reconcile against existing knowledge.** Match entities with stable identifiers where possible; use aliases and contextual evidence otherwise. Track candidate identity matches rather than silently merging ambiguous people or companies. Link duplicate evidence without counting copied text as independent corroboration. Keep contradictory assertions side by side until resolved.
9. **Apply the selected review policy.** Automatically archive, categorize, and draft. Escalate consequential contradictions, ambiguous decisions, destructive merges, and uncertain changes to accepted knowledge. Batch related review items with short explanations and evidence. Explicit user decisions are recorded without asking for the same decision twice.
10. **Publish recoverable projections.** Build lexical/vector indexes, graph views, and wiki pages from recorded sources and accepted knowledge. Each projection declares its input revision and build version. Query services must reject withdrawn or inaccessible revisions even while asynchronous indexes catch up.
11. **Maintain and measure.** Source changes trigger dependency checks, targeted recomputation, and observable status transitions. Make backlog, freshness lag, parser failures, review volume, processing cost, and stale derivatives visible.

## Essential invariants and tradeoffs

These are **Inference**, proposed for later architectural decisions.

- **Content deduplication must not erase ownership.** Identical bytes can arrive from two authorized locations with different access policies and lifecycles. Share physical storage only where allowed; retain separate source records and evidence relationships. Near-duplicate matching should suggest relationships rather than delete originals automatically.
- **Retries must not multiply knowledge.** A stable logical operation key includes source identity, revision, stage, and processing version. Unique constraints or equivalent atomic checks prevent duplicate writes. Reprocessing with a new ontology is a new derived revision, not an accidental duplicate. Do not assume provider revision tokens are numerically sortable.
- **The graph should contain attributed assertions.** “Company A uses platform B” needs who asserted it, its scope, evidence, and time. A bare edge loses the difference between a proposal, a rumor, a past deployment, and a confirmed current state.
- **An ontology is versioned software.** Keep a small, stable core for source, entity, claim, decision, activity, evidence, and time; allow domain extensions. Model-suggested types enter a proposal queue with examples, not automatic global schema mutation. Test migrations and preserve how older extractions were interpreted.
- **Automatic publication can be gradual.** Raw sources and validated excerpts can become searchable before inferred claims are accepted. Answers must visibly distinguish source statements, accepted decisions, and provisional synthesis.
- **Revocation must outrun recomputation.** Mark withdrawn/access-restricted evidence unavailable at the serving boundary immediately when detected. Then remove or rebuild chunks, graph materializations, summaries, caches, and exports under system control. An already exported document needs a separate lifecycle policy.
- **Derivatives need dependency records.** A source correction invalidates dependent assertions and summaries. A claim with other valid independent evidence may survive after recomputation. Do not indiscriminately delete every graph node connected to a source.
- **Sharing a synthesis is a separate permission question.** A conservative initial rule allows a cross-source artifact only to users authorized for every contributing source. More permissive evidence-aware regeneration is possible, but requires proving that restricted facts cannot influence the visible result.
- **Durability has an adoption cost.** A database-backed job ledger may suffice for an early personal system if it supports atomic work registration, retries, leases, checkpoints, and reconciliation. Temporal is worth evaluating when workflows span many stages, human waits, complex recovery, or multiple workers. Neither choice removes the need for idempotent writes.
- **Sophistication should be selective.** Maintain a fast path for straightforward material and deeper extraction for valuable or difficult sources. Running every model on every page increases cost and often creates more conflicting candidate knowledge to curate.

## Evaluation before selecting the stack

**Inference:** Assemble a permission-cleared representative corpus and a challenge subset. Include complex tables, multilingual text, scans, changing documents, transcripts with uncertain speakers, repeated quotations, entity name collisions, conflicting dates, and access changes. I9 provides useful metric categories, not the final acceptance criteria.

| Layer | Proposed evidence of success |
| --- | --- |
| Parsing | Page coverage, reading order, table cell/header preservation, numeric/unit accuracy, citation-location accuracy, and latency/cost by document class. |
| Knowledge extraction | Entity precision/recall, incorrect merge rate, claim support, distinction between discussion and decision, contradiction detection, and handling of temporal scope. |
| Maintenance | Crash mid-stage, duplicate delivery, out-of-order revision, invalid cursor, missing webhook, revoked access, deleted source, and changed ontology recover without corrupting accepted knowledge. |
| Retrieval and synthesis | Real questions spanning projects yield supported, current answers; citations resolve; restricted evidence does not influence visible answers. |
| Human effort | Review items per ingestion batch, proportion actionable, time to resolve, and corrections needed after acceptance. |

Choose thresholds based on the user's real workflows and consequences. No benchmark result, service-level objective, operating budget, or winning parser has been established by this research.

## Questions that determine architecture

1. Which initial source families dominate: files and meeting transcripts, messages and email, research links, or current project systems? Choose two or three first so their evidence and sync contracts can be made reliable.
2. Should the Brain retain historical source revisions after a source is deleted, or should source deletion remove retained content and dependent knowledge? Archival value and removal expectations differ.
3. How fresh must meeting decisions, source permissions, and research updates be? These are different freshness requirements.
4. Which inference errors are consequential enough to require review: entity merges, decision detection, contradiction resolution, or changes to organization-wide principles?
5. May confidential professional content be processed by cloud OCR and model providers, and under which existing organizational constraints?
6. What concrete cross-project deliverable will test the first slice, and what prior knowledge should it discover that the current project setup misses?

Suggested next research step: define that first task and source mix, then compare parser outputs and maintenance behavior on a small real corpus. This is a recommendation, not an implementation commitment.
