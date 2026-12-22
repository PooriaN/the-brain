# Ingestion, storage, context and continuous improvement

29 September 2026. Mobile-readable explanation and design recommendation. No implementation or storage deployment is selected. Supporting research: [agent ingestion and context](research/agent-ingestion-and-context.md), [source viewing and Obsidian](research/source-viewer-and-obsidian.md), and [system improvement](research/system-improvement.md).

## The conversational agent can do the thinking

ChatGPT or Claude can perform substantive ingestion. It can read a document, identify concepts, reconstruct arguments, distinguish proposals from decisions, preserve qualifications, find connections to existing knowledge, propose ontology extensions, identify contradictions and write article updates. Through configured tools it can submit those results directly to the Brain. A second model does not need to repeat all of this work in a cloud worker.

The independent design decisions are who interprets the material, where reliable processing runs, and where authoritative state lives. A local agent can interpret files and write to a cloud database. A cloud model can interpret material stored on a laptop. The location of files alone does not establish the location of inference.

Tool calling supports the division between model-generated operation arguments and application execution. The relevant official references are [Anthropic tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview) and [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling). Our specific ingestion tools remain to be implemented and tested.

## What ingestion actually involves

First, receive and preserve the source. Record its identity, original bytes or explicitly supplied text, revision, owner and access scope. Receiving a transcript pasted into chat is not receiving its original recording. A model summary is not a preserved source.

Second, extract a structured representation. Preserve headings, sections, tables, cells, figures, speaker labels and timestamps where available. Identify source passages and conversion limitations. Deterministic parsers, OCR, document rendering and language models have different roles here. A model can invoke those tools without having to reproduce all their work through generated text.

Third, interpret the content. Extract claims, explicit arguments, assumptions, exceptions, uncertainty and potential implications. Keep an inferred premise distinguishable from a premise explicitly stated in a source. This is where conversational reasoning and the user's immediate feedback can be particularly useful.

Fourth, reconcile with existing knowledge. Find related ideas, conflicting claims, potential duplicate entities, changed decisions and repeated evidence. A quotation copied across several documents is not several independent confirmations.

Fifth, publish a validated change. The backend checks source references, permissions, schema, duplicate requests and expected record revisions. Semantic review evaluates whether the interpretation is supported and complete enough. Schema validation cannot establish truth. Consequential ambiguity follows the user's human-review policy.

Finally, maintain the relationships. Corrections, source changes and access changes must reach affected claims, indexes, articles and task context. Every stage should distinguish pending, partially complete, failed and accepted outcomes.

## Four ways to allocate ingestion work

### Conversation-led ingestion

The current ChatGPT or Claude conversation performs the semantic work and sends evidence-linked proposals to the backend. The backend preserves originals, validates changes and stores them. This retains the user's discussion and corrections without requiring a separate model call for every stage.

The limitation is session continuity. Tool availability, context management, usage limits and the user's continued interaction affect progress. Store source coverage and completed stages externally. If the session stops, the system must show an interrupted or pending job, not claim that ingestion completed. A later session or worker can resume from the recorded checkpoint.

Original attachment transport remains a client-specific integration issue. OpenAI documents file parameters with authorized download URLs. Claude's inspected documentation does not establish original-byte forwarding from every ordinary chat attachment to an arbitrary remote connector. Test hashes and retain a direct-upload or local-file fallback. These limits do not prevent the conversational model from doing interpretation after the source is available.

### Local agent ingestion

A permitted local agent uses the original files, local parsers and the model to run the workflow, with durable local or cloud checkpoints. This can handle a folder of documents, conversions, indexes and controlled backend writes. Original-file access is more direct, and the same source can be revisited at full fidelity.

The machine's availability and capabilities matter. A local process can stop when the computer sleeps. The model may still run remotely. Folder access does not ensure the agent reads every file or retains every detail in working context. Background execution must use an explicitly supported, configured runtime rather than assuming a consumer chat subscription is a general unattended job service.

### Backend worker ingestion

Durable jobs invoke parsers and model APIs independently of an open chat. They can ingest connected sources, handle long queues, retry failures, record costs and perform maintenance while the laptop is off.

Workers need the relevant user intent and accepted guidance explicitly. They do not inherit the conversation automatically. Models exposed through different products and APIs may differ in configuration, tools and behaviour even when names are similar. Evaluate the end-to-end workflow and budget rather than assuming parity.

### Hybrid ingestion

Use the conversation for interactive understanding, teaching and difficult interpretation. Use services for originals, parsing, durable state, validation and mechanical maintenance. Add model workers for unattended workloads and specific review needs. Both model paths submit the same source-grounded proposal format and acceptance policy.

This is the current recommendation. It preserves the conversational model's contribution while making the system recoverable. Checkpoints, task ownership, idempotency and expected revisions prevent two workers from publishing duplicate or incompatible results. An independent model review can be valuable for selected high-impact claims, but should not be an automatic cost multiplier for every source.

## What needs storing

Original files and permitted source snapshots form the evidence archive. Structured document representations retain passages and layout. Knowledge records retain claims, arguments, entities, decisions, relationships, time and uncertainty. Articles and HTML source views provide readable presentations. Search indexes and graph projections accelerate access. Operational records track ingestion, feedback, evaluations and change history.

Some information must survive exactly, such as an accepted decision and its evidence. Other information can be rebuilt, such as a search index. Declare that boundary explicitly. An original-file folder alone cannot restore the user's accepted interpretations, review decisions or provenance links unless they are also preserved.

JSON is useful for interchange, export and inspectability. Markdown is useful for readable knowledge. Neither format alone guarantees consistent concurrent updates. A canonical database can store structured state and produce a portable folder export. A file-based authority is also possible, provided its transactions, revisions and concurrent edits are handled explicitly. These are storage choices, separate from the logical ontology and graph.

### Authoritative laptop with cloud backup

Keep originals, knowledge records, articles and operational state on the laptop. Back up consistent snapshots and files to cloud storage. Obsidian can read the local Markdown representation. Local HTML browsing is feasible, and full offline reasoning requires an appropriate local model.

This maximises direct local availability. Hosted clients still need a permitted connection to the local service, and the laptop must be running for live processing. Backup protects recovery; it does not execute ingestion or answer queries. Backing up only the vault omits any canonical database or processing state outside it.

### Authoritative cloud with a portable local copy

Keep the service, originals and canonical knowledge in one selected cloud environment. Chat clients and the HTML workspace access that service. Export permitted Markdown, structured data and supporting media to a local copy, optionally opened in Obsidian.

This supports always-available jobs, shared identity and later team operation. The local copy can support offline reading, but current shared reviews and cloud retrieval need connectivity. A complete export and a tested operational backup are related but distinct. Define restore procedures, retention and export completeness from the start.

### Local and cloud with independent offline writes

Allow both sides to edit knowledge and reconcile later. This supports richer offline work but adds difficult identity, conflict, permission, migration and transactional problems. A folder-sync mechanism is insufficient for all structured records and review operations.

Do not claim that a local replica provides this capability automatically. It deserves explicit acceptance tests if offline writing is essential. Our current recommendation is cloud authority with a useful local copy; the user has not selected it.

## Project context and external knowledge quality

External storage does not inherently reduce model capability. Poor evidence delivery can reduce answer quality. A curated project containing all relevant context can outperform an external service that supplies only short, poorly selected excerpts.

Four things differ: what is stored, what is accessible, what is actually placed in the active context and what the model successfully uses. Claude's [Project retrieval documentation](https://support.claude.com/en/articles/11473015-retrieval-augmented-generation-rag-for-projects) describes retrieving relevant content as project knowledge grows. [OpenAI Projects](https://learn.chatgpt.com/docs/projects) describes shared access and instructions, not a guarantee that every source is loaded every turn. Local agents also discover and read files selectively.

Recommended context design: keep a compact orientation in the Project, such as the purpose, vocabulary, active task, accepted working decisions and instructions for using the Brain. Retrieve task-specific evidence from the unified corpus, including full sections, qualifications, contrary evidence and explicit knowledge gaps. Let the agent expand from a summary to the original whenever needed. Track source coverage for broad synthesis.

Projects remain valuable interfaces for sustained work. Their guidance and relevant context should be kept current, avoiding competing stale copies of the entire knowledge base. Where the relevant client supports and enables the connector, authentication and backend permissions, different Projects can query the same Brain while task scope controls what is useful.

Test curated project context, retrieval-only access and a hybrid context package on the same questions and source versions. Control model and evidence budgets where possible, and label consumer-product comparisons separately when their hidden configuration cannot be controlled. Evaluate missing qualifications, evidence support, cross-source reasoning, abstention, latency and correction effort. No quality advantage is assumed before measurement.

## The original source inside the HTML workspace

A citation opens an evidence view within the workspace. Offer readable extraction, original or original preview, extraction details and cited-by references. On a phone, these are full-width views with a clear return path; larger screens can show them beside the article.

A PDF can be displayed from its retained original. Images and audio can use their original media with region or timestamp references. A Word document needs a viewer or conversion. A generated PDF is labelled as a preview derived from the original DOCX, with original download available. Its layout and comments may differ, so fidelity needs testing.

Office-native embedding is a separately evaluated option. The [viewer research](research/source-viewer-and-obsidian.md) records temporary Microsoft Graph preview URLs, their permission sensitivity and WOPI eligibility limits. Private documents must not be published to an anonymous viewer to make embedding convenient.

## Backlinks across HTML and Obsidian

Keep stable article, source, version and passage identities in the knowledge model. Map them to permanent web citations and to local note/block targets. A rename changes a file path, not the identity of the knowledge.

Obsidian can provide familiar reading, note links, block links, backlinks and media embeds. Its [internal link documentation](https://help.obsidian.md/links) describes block syntax and limitations. Exact table cells, rich evidence highlighting, typed relationships, shared review and operational dashboards require additional handling beyond core backlinks.

The dedicated HTML workspace is therefore recommended for the complete requested experience. Obsidian is a useful alternate reading and working surface. An adapter can open the same source in either view and use web links for targets that cannot be represented locally. Two independently editable copies of canonical knowledge would require an explicit merge contract; they should not arise accidentally.

## The whole system should learn from experience

The user has asked for two connected loops. The knowledge loop ingests, connects, synthesises, reviews and corrects content. The system loop observes performance, investigates failures, proposes changes, evaluates them and verifies whether they improve later work.

A failure means a violation of an agreed outcome or constraint. A user preference, source disagreement, operational defect and unsupported claim require different handling. A complaint is valuable evidence, but its cause remains a hypothesis until investigated. A model-detected mistake is a report to validate, not automatic proof.

Record feedback and failures against the source versions, task, available evidence, tool calls, output and system configuration. Capture supported interactions with the Brain and make coverage visible. A remote MCP service cannot assume it sees the full surrounding ChatGPT or Claude conversation. Exported or explicitly submitted feedback can close some of that gap. The system should not silently collect unrelated sessions or expose private diagnostic text through the knowledge graph.

For a complaint about stale information, inspect the chain: did the connector receive the new source; did extraction preserve the crucial sentence; was the evidence indexed; was it retrieved; was it supplied to the model; was its authority interpreted correctly; and did the citation bind to the right revision? Repair the demonstrated stage rather than automatically changing the prompt.

Proposed improvement flow: retain the signal, group related cases, reproduce or characterize the failure, state and test causal hypotheses, prepare a candidate fix, compare against regressions and held-out tasks, release within the agreed authority, and verify the effect with rollback available. A new model, parser, prompt, ontology or ranking configuration is a versioned system change. A reverted code release may still need knowledge repair if it already wrote incorrect claims.

[OpenAI evaluation guidance](https://developers.openai.com/api/docs/guides/evaluation-best-practices) recommends continuous evaluation and growth of the test set. [Anthropic's agent evaluation guidance](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) combines deterministic, model-based and human assessment. These support the method, not a guarantee that an evaluator or proposed repair is correct. Use real outcome checks, calibrated judges, independent evaluation data and representative sampling.

The workspace should expose failure evidence, severity, affected knowledge, observed versus hypothesized causes, proposed repair, evaluation results, deployment status and later verification. Track latency, throughput, quality, costs, review effort and monitoring coverage separately. A single health score can hide a serious citation or access failure.

Automatic recovery can include bounded retries of idempotent operations, job reconciliation and rebuilding disposable indexes. Meaning-changing ontology edits, uncertain knowledge merges, source-access changes and consequential fixes follow the agreed review policy. Broader automated release authority remains a decision; requesting an improving system does not specify every deployment rule.

See the [failure and improvement research](research/system-improvement.md) for the initial failure catalogue, mitigations, monitoring signals and evaluation controls. No live monitoring, background task or self-modifying deployment has been activated. These requirements will become part of implementation and acceptance testing.
