# ChatGPT as the main interface to The Brain

Checked 2026-09-29 using fetched official OpenAI documentation. Status: documented integration capabilities plus a proposed design. No account configuration, upload, installation, authentication, or end-to-end test was performed.

## Conclusion

ChatGPT can be the conversational interface to an independently operated Brain through an MCP-backed plugin. A custom interface is optional. The important boundary is that the Brain owns durable sources, ingestion jobs, knowledge state, access control, and provenance. ChatGPT supplies interaction, reasoning, and optional review UI. This ownership division is our design recommendation.

Current official pages use the name **Plugins**, with the open **MCP Apps UI** standard and optional ChatGPT extensions. Some APIs retain Apps SDK naming or compatibility aliases. Avoid implementing from older naming alone. [UI guide](https://developers.openai.com/plugins/build/chatgpt-ui).

## File handoff: documented versus unproven

**Documented:** `_meta["openai/fileParams"]` identifies top-level tool fields containing a file or file array. Each file schema declares `download_url`, `file_id`, `mime_type`, and `file_name`; only the first two are required. ChatGPT provides the URL and identifier at runtime. [File reference](https://developers.openai.com/plugins/reference#file-apis).

Optional widget helpers provide explicit upload and selection: `window.openai.uploadFile(file)`, `selectFiles()`, and `getFileDownloadUrl({fileId})`. The last returns a temporary download URL. Library availability varies, so feature detection and an upload fallback are necessary. [File reference](https://developers.openai.com/plugins/reference#file-apis).

**Not established:** automatic access to all historical chat/Project attachments, preservation of original bytes across formats, or indefinite download availability.

**Proposed acceptance test:** upload through the ordinary composer, request ingestion, inspect tool arguments, download server-side, and compare SHA-256 hashes. Repeat across PDF, DOCX, image, transcript, and expired-URL cases; test widget upload separately. Composer handoff remains unverified for this account and workflow.

## A durable ingestion conversation

**Proposed workflow:** the user says “Add this to my Brain.” A file-ingestion tool checks authorization, securely acquires the source, persists a receipt and queued work, then returns `source_id`, `job_id`, and the actual stage reached. Its acknowledgement should distinguish “source safely received” from “knowledge ready.” Downloads must have size/time limits, restricted destinations, and redirect validation. Temporary file URLs should not appear in ordinary logs or retained knowledge.

Suggested focused operations are `ingest_file`, `get_ingestion_status`, `search_knowledge`, `fetch_evidence`, and `resolve_review_item`. These names are proposals, not OpenAI built-ins. Ingestion and review changes are writes, even when they do not modify the uploaded source.

Official guidance supports structured results, stable identifiers, accurate tool annotations, and server-side authorization. It also describes standard `search` and `fetch` tools for company-knowledge compatibility, which should be evaluated separately from custom ingestion tools. [MCP server guide](https://developers.openai.com/plugins/build/mcp-server).

Long parsing and graph extraction should run in our job system. ChatGPT can check status with a later tool call; an optional component can refresh through the MCP Apps bridge. This is an application pattern, not a verified guarantee that ChatGPT automatically polls indefinitely or resumes a closed conversation when an external job completes. Backend jobs must continue without an open widget.

UI documentation explicitly separates authoritative business data, transient UI state, and cross-session storage. Tool calls and result notifications use the shared bridge; legacy `window.openai.callTool` remains a compatibility option. [UI guide](https://developers.openai.com/plugins/build/chatgpt-ui).

## Projects are useful context containers

**Documented:** Projects organize chats, instructions, uploaded files, and connected sources. ChatGPT projects do not themselves provide access to a local folder. Local projects and the Codex CLI use a different filesystem-based context. [Projects documentation](https://learn.chatgpt.com/docs/projects).

**Inference:** a “The Brain” Project could hold instructions and ongoing conversations, while other professional Projects use the same Brain service. Project boundaries should filter task context where useful, without fragmenting the authoritative knowledge base. Do not rely on Project memory to implement ingestion state, knowledge revisions, provenance, or organizational permissions. The fetched documentation does not promise those semantics.

## Cloud and local execution are different

ChatGPT Work on the web runs in a managed cloud environment. Desktop local work may use local files and tools when enabled. Availability depends on account, workspace, and platform. [Use ChatGPT](https://learn.chatgpt.com/docs/use-chatgpt).

Hosted ChatGPT can use remote MCP-backed plugin tools. It does not read local Codex configuration. Supported local clients share MCP configuration on the same host and can use local STDIO or remote HTTP servers. [MCP documentation](https://learn.chatgpt.com/docs/extend/mcp).

**Inference:** installed Azure CLI or Google Cloud CLI sessions on this Mac cannot be assumed available to hosted ChatGPT. Local execution requires the executable, authenticated identity, correct target subscription/project, network access, and applicable permissions to be checked in that environment. Hosted ingestion should use narrowly scoped backend service identity, rather than depending on the user's interactive desktop CLI session. No Azure/GCP account access was checked here.

## Authentication and proof boundary

For private data, official guidance specifies OAuth 2.1 with a protected resource server, discovery metadata, PKCE, and validation of token issuer, audience, expiration, and scopes. Authentication applies on every request. [Authentication guide](https://developers.openai.com/plugins/build/auth).

**Proposed design:** expose Brain-specific permissions such as reading evidence, adding sources, and resolving reviews. Derive user and organization identity from validated credentials. A Brain token should not grant general cloud administration. Backend source connectors need their own authorized credentials and permission mapping. OAuth scopes complement document access rules; they do not replace them.

Developer-mode testing may use public HTTPS or Secure MCP Tunnel; public plugin submission has different endpoint requirements. Availability can depend on account and workspace policy. [Connect and test](https://developers.openai.com/plugins/deploy/connect-chatgpt).

Before committing to this interface, prove attachment fidelity, authentication, duplicate ingestion, durable job recovery, cross-chat status retrieval, evidence citations, review writes, and denial after revoked access. No private plugin, deployment, or account capability is claimed complete by this research.
