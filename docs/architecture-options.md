# Conversation, knowledge workspace and deployment options

29 September 2026. Status: concrete recommendation for discussion. User-facing capabilities are confirmed requests; deployment, storage technology, model routing and implementation are not approved choices.

Latest direction: hybrid ingestion is now explicitly accepted. The user proposes a preferred-local, cloud-continuation replication design and has expanded scope to social videos. Cloud-only authority below remains an earlier recommendation, not an accepted choice. Consult the [decision register](decisions.md) and [replication research](research/local-cloud-replication.md).

Follow-up: [Ingestion, storage, context and continuous improvement](ingestion-storage-and-improvement.md) expands the options without tables. It makes conversational agents first-class semantic ingestion workers and incorporates the user's confirmed original-source viewer and whole-system learning requirements. The earlier target journey below is one possible allocation, not a requirement that all interpretation run in a separate backend model.

## Recommended product shape

Use Claude and ChatGPT for conversation and task initiation. Use an authenticated HTML workspace to read the knowledge, inspect sources, follow exact-passage citations, explore relationships and resolve review items. Both use the same Brain backend. Obsidian can remain an optional Markdown client and local knowledge copy.

Our recommended deployment is an authoritative cloud backend in one chosen Azure or GCP environment, with portable local exports and independent backups. This best fits an always-available personal system that can later serve a team. It carries operating cost and requires connectivity for full backend operations. A laptop-hosted version can use the same application boundaries, but a backup alone cannot keep it available while the laptop is asleep.

## Target journey

The user attaches a Word document or transcript and asks to add it to The Brain. A client integration transfers the actual source to the backend. The backend verifies receipt, gives it a stable identity, records the original revision and creates a durable ingestion job. Chat reports the stage actually reached.

The pipeline preserves structure and evidence locations, then extracts entities, claims, explicit reasoning and candidate relationships. It resolves obvious references, proposes uncertain matches and identifies conflicting assertions. Routine organisation and draft synthesis proceed automatically under the user's selected policy. Consequential ambiguity becomes a review item.

The user can leave the conversation. Backend jobs continue independently. Later, any connected client can inspect progress or retrieve knowledge through the same authenticated service. Completion notifications would need a separately implemented and configured mechanism; no chat client is assumed to resume itself automatically.

A knowledge article explains the subject and cites original passages. A later deliverable cites either direct evidence or an explicitly identified synthesis, with the underlying source chain available. A reviewer clicks a citation, sees the exact passage highlighted in context, and can inspect the original file. A backlink reveals which claims, articles and deliverables use that passage.

## What is documented for the chat clients

| Surface | Documented capability | Boundary still requiring a test |
| --- | --- | --- |
| ChatGPT custom MCP-backed integration | File parameters can receive a download URL and file ID; optional components support upload and file selection | Ordinary attachment-to-tool mapping, original-byte fidelity, account availability and expiry handling |
| Claude remote connector | Backend actions and retrieval; interactive MCP Apps can supply in-chat interfaces | Original-byte handoff from an ordinary chat attachment to an arbitrary remote connector |
| Local agent execution such as Claude Code or Codex | Filesystem and command access in its configured environment | Actual installed uploader/CLI, permitted filesystem, network and authenticated identity |
| ChatGPT or Claude Project | Instructions, related conversations, files and connected context | A Project is not a documented implementation of our transactional knowledge lifecycle |

Official sources: [OpenAI file integration](https://developers.openai.com/plugins/reference#file-apis), [OpenAI Projects](https://learn.chatgpt.com/docs/projects), [OpenAI MCP](https://learn.chatgpt.com/docs/extend/mcp), [Claude remote connectors](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp), [Claude interactive connectors](https://support.claude.com/en/articles/13454812-use-interactive-connectors-in-claude). Detailed limits are recorded in [ChatGPT research](research/chatgpt-interface.md) and [Claude research](research/claude-interface.md).

A Project called The Brain can provide convenient instructions and ongoing conversations. Other professional Projects can call the same service. MCP is the tool connection protocol; the connected service owns the storage. The whole corpus does not need to be loaded into every conversation.

Cloud CLI execution is one possible adapter in a runtime where it is installed and authorized. We recommend focused operations such as source intake, job status, search, passage retrieval and review resolution. The backend can use cloud SDKs and narrowly scoped service identities internally. Ordinary hosted chat should not depend on the user's interactive laptop CLI login.

If a client cannot transfer an original attachment, it should offer an authenticated upload component or upload page. Capturing a pasted transcript remains useful but must be labelled as supplied text. Capturing a summary must not be reported as preservation of the original document.

## How the information is represented

The proposed design keeps representations linked by stable identities:

| Representation | Contents and purpose |
| --- | --- |
| Original source | Original bytes, source identity, version, ownership and integrity hash |
| Structured source | JSON representation of headings, blocks, tables, images, cells and timestamps, linked to original locations |
| Source view | HTML rendering of the source with persistent passage anchors, highlighting and an original-file comparison/download |
| Knowledge records | Entities, claims, arguments, assumptions, decisions, relationships, context, time and evidence links |
| Knowledge articles | Maintained readable syntheses, exported as Markdown and rendered as HTML |
| Derived indexes | Lexical, semantic and graph retrieval representations, rebuilt from canonical records |
| Review and processing history | Ingestion state, proposed changes, decisions, responsible actors and transformation versions |

Source conversion must preserve content without rewriting it as a summary. Complex Word elements, tables, footnotes, comments and tracked changes need explicit conversion policy and fidelity checks. Where HTML loses a feature, the source view must expose the limitation and retain access to the original.

JSON is useful for structured interchange and exports. A folder of JSON alone does not provide atomic multi-record updates, access control, concurrent reviews or reliable jobs. A database can provide the operational authority while exporting an understandable, vendor-independent bundle. Database choice remains open.

An illustrative export layout is:

```text
brain-export/
  manifest.json
  sources/<source-id>/<version-id>/
    original.docx
    representations/<representation-id>/
      document.json
      source.html
  articles/<article-id>/<revision-id>/
    article.md
    citations.json
  knowledge/
    entities.jsonl
    claims.jsonl
    arguments.jsonl
    relationships.jsonl
  ontology/
    versions.json
  history/
    reviews.jsonl
    transformations.jsonl
```

This is an explanatory example, not an adopted schema or implemented exporter. Export manifests need schema versions, stable IDs, checksums and declared exclusions. A separate backup contract must cover restoration of authoritative data, access policies and required operational state. A readable vault export alone is not a complete system backup.

A reconstructable export must include or explicitly declare omissions of supporting images, recordings, table structure, passage selectors and relationship targets. Integrity checking should identify dangling references. Portable export completeness is a property to test, not a consequence of choosing JSON.

## Exact-passage evidence links

An illustrative route is `/sources/<source-id>/versions/<version-id>/representations/<representation-id>#block-<block-id>`. A citation record identifies the exact selected text or cells within that block and stores enough context to verify the match. An extraction revision is distinct from the original file version because a new parser can change the representation without changing the original bytes.

For exact highlighting, a clicked citation must also resolve a stable passage identity. For example, `/evidence/<passage-id>` can authorize access, locate the pinned representation and apply its quote/cell/time selector. Several passages may share one block. Static exports must include a resolver or equivalent passage anchors and mappings, so they preserve the narrower citation instead of only scrolling to the block.

HTML fragments support navigation; persistent application IDs and source versions make the target durable. [W3C Web Annotation](https://www.w3.org/TR/annotation-model/) provides quote/context and position selectors and warns that offsets alone are brittle under edits. See [citation design research](research/citations-and-review.md).

When a source changes, retain permitted historical citation targets and show a newer version and comparison. Do not silently redirect an old citation to different wording. If evidence is deleted or no longer authorized, return an appropriate unavailable state rather than disclose retained content. A link's existence is not authorization.

The UI should distinguish a quotation, evidence supporting an extracted claim, an inferred argument link and a merely related topic. A paragraph assembled from several sources may need several citations. Every assertion should not be forced into one misleading document-level reference.

## Review workspace

The user has requested these review capabilities:

- Ingestion status, parsing failures and incomplete coverage.
- Proposed claims and arguments beside exact evidence.
- Ambiguous entity matches, duplicate documents and repeated evidence.
- Contradictions, changed circumstances and differences in scope.
- Proposed ontology changes with examples and affected records.
- Differences between existing and proposed article revisions.
- Consequences of accepting, correcting, rejecting, merging or deferring a proposal.

Review actions should persist through the backend and record actor, reason and input revisions. Revalidate an item when its evidence changed during review. Allow independent ingestion to continue while an uncertain item waits. The HTML workspace and optional embedded chat components should operate on the same review state.

## Where the authoritative data could live

| Option | What it gives | Trade-off |
| --- | --- | --- |
| Laptop authority plus cloud backup | Direct local ownership, offline files and local processing | Availability depends on the machine; hosted clients need an authorized connection; team operation requires an always-on deployment |
| Cloud authority plus local export or replica | Always-on jobs, consistent shared state, remote access and a clearer team path | Recurring infrastructure cost; full backend features depend on connectivity; offline copy needs an explicit capability boundary |
| Full local/cloud synchronization with offline writes | Work and edit on either side, with later reconciliation | Most complex option: concurrent edits, graph merges, permissions, migrations and conflict handling all need design |

A local Obsidian vault can indeed be backed up to cloud. That is a valid deployment for stored files, but a backup is not a running query or ingestion service. Obsidian Sync is synchronization and does not replace an independent backup strategy. When the full backend runs locally, its canonical database and source archive must be backed up as well as the vault.

For the user's full intended product, recommend cloud authority with a portable local copy first. Keep the software deployable without a chat-client dependency, and preserve the identifiers and export contract needed for migration. Full offline processing and multi-device offline editing are separate capabilities, not automatic consequences of a local Markdown copy.

## Where AI processing could happen

| Option | Benefit | Trade-off |
| --- | --- | --- |
| Approved direct model APIs | Broad model choice and independent routing by extraction/reasoning task | Data is sent to each selected provider; policies and retention are provider- and feature-specific |
| Managed model services in Azure or GCP | Cloud identity, operations and deployment controls align with the backend | Model availability and processing geography depend on the particular offering and deployment |
| Self-hosted models on laptop or cloud compute | Control over the inference environment | Hardware, operations and model-quality/latency evaluation become our responsibility |
| Source-aware combination | Different source classes can use different allowed processors | Requires explicit policy, observability and testing of every route |

Our recommendation is source-aware routing with approved managed models as the initial default, subject to the user's policy choice. Preserve the ability to add local or self-hosted processing where needed. This is not authorization to send any additional private source to a provider.

Storage geography and inference geography differ. Azure's [Foundry privacy documentation](https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/openai/data-privacy) explains regional, data-zone and global processing distinctions. Its [Claude-specific documentation](https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/claude-models/data-privacy) describes offering-dependent hosting and processor roles. Google documents [training restrictions and feature-specific retention](https://docs.cloud.google.com/gemini-enterprise-agent-platform/resources/zero-data-retention). No universal zero-retention or region guarantee should be inferred from the cloud account alone.

Using ChatGPT or Claude as the conversational interface sends the prompts, uploaded files and retrieved content supplied to that interface to its operator under that product's settings and terms. Hosting the Brain's database or inference workers on Azure does not change the provider of a Claude chat or ChatGPT conversation. Strictly local-only processing would require an appropriate local conversational client and model route for the restricted content.

## Performance and a credible team path

Preserve the full capability target by separating clients, source storage, durable jobs, semantic knowledge, retrieval and presentation. These responsibilities can start in a compact deployment. A separate microservice for every stage is not required.

Measure receipt latency, time to searchable source, time to completed enrichment, extraction fidelity, retrieval quality, query latency, review load and cost separately. Use incremental updates, bounded workers, cached derived views and dependency tracking so a new file does not require rebuilding the whole brain. Caches must preserve access and source-revision validity.

Team readiness requires identity, ownership, permissions, concurrency and audit records from the beginning of the data model. It does not require building every administrative screen before the first personal workflow works. Conversely, forcing every write through a single laptop would impose an availability boundary on later users.

The supplied brain research motivates preserving episodes, semantic concepts, arguments and contextual patterns. It explicitly does not establish a biological software blueprint. We should evaluate whether those representations improve understanding and work rather than use anatomical resemblance as a performance claim.

## Proof before implementation commitment

Use the preserved Alan Watts DOCX and this project's research as the first corpus. Prove original-byte intake, a faithful source view, exact-passage citations, an argument with qualifications, a reviewable conflict, a corrected source and retrieval in a fresh conversation. Verify duplicate submissions do not duplicate knowledge. Test restoring portable data and the consequence of a denied source request.

The first integration experiment should test both chat clients with the same source hash and observable receipt. Treat unsupported original-file transfer as a known client limitation with a direct-upload fallback. It must not silently lower the preservation requirement.

The immediate decisions are authoritative location and required offline capability, plus processor policy. Provider selection, model choices, detailed ontology and performance targets follow. No cloud resource, MCP deployment or production ingestion pipeline has been created.
