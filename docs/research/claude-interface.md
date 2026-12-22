# Claude as the main interface to The Brain

Checked: 2026-09-29. Status: feasibility research and proposed design. No account inspection, implementation, installation, or private-data transfer.

## Recommendation

Claude can plausibly be the main conversational interface, with a backend providing durable ingestion, knowledge retrieval, synthesis, and review. Keep that backend as the system of record. Use a Claude Project for instructions and orientation, an MCP connector for operations, and an authenticated HTML source/wiki interface for inspection. An interactive MCP App could bring parts of that interface into the conversation.

The key unproven step is the exact request: drop a DOCX or transcript into chat and preserve its original bytes in the backend. The inspected official documentation does not promise automatic attachment pass-through to arbitrary remote MCP servers. Treat that as a required integration test, with a direct-upload fallback, rather than silently substituting Claude's extracted text for the original.

## Which Claude surface does what?

| Surface | Documented capability | Consequence for this workflow |
| --- | --- | --- |
| Claude chat on web/mobile/desktop | File uploads and remote connectors | Suitable conversational entry point; upload does not establish backend ingestion |
| Claude Desktop with local integrations | Access to local tools/files through desktop mechanisms | Can support a local uploader when that integration is configured and permitted |
| Cowork / new unified chat experience | Agentic execution, cloud sessions, desktop-mediated local access | More capable file workflows, but execution location and enabled features must be verified |
| Claude Code | Filesystem access, commands, local and remote MCP | Suitable for an explicit authenticated uploader or cloud CLI in its actual runtime |

Remote connectors originate from Anthropic's infrastructure, even when used from Desktop or Cowork. Their endpoint must be reachable from there; local network visibility on your laptop is insufficient. Remote connector access and local desktop integrations are different mechanisms. [Remote connector guide](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp), [Connector surfaces](https://support.claude.com/en/articles/11725091-when-to-use-desktop-and-web-connectors)

Current Cowork documentation describes cloud sessions. Local files remain dependent on a connected desktop, its granted folders, and the applicable session setup. The new chat/Cowork experience is rolling out, so older assumptions that Cowork is purely local are unreliable. [Cowork across surfaces](https://support.claude.com/en/articles/15520349-use-claude-cowork-on-web-desktop-and-mobile), [Unified experience](https://support.claude.com/en/articles/16761823-claude-cowork-and-chat-are-one-claude)

Claude Code explicitly supports reading/editing files, running commands, and MCP. Inference: it can invoke an uploader or installed Azure/GCP CLI when files, network access, and scoped credentials exist in that runtime. A browser conversation does not automatically inherit your laptop's CLI installation or logged-in cloud account. [Claude Code overview](https://code.claude.com/docs/en/overview), [MCP configuration](https://code.claude.com/docs/en/mcp)

## Original files and ingestion

Claude supports DOCX and TXT uploads. Its upload guide says non-PDF documents undergo text extraction and embedded images are not interpreted by that path. Separately, file-creation documentation describes a sandboxed computing environment and access to project files. Those facts support investigation of an upload workflow, not a guarantee of original-byte transport through a connector. [Upload documentation](https://support.claude.com/en/articles/8241126-upload-files-to-claude), [File execution environment](https://support.claude.com/en/articles/12111783-create-and-edit-files-with-claude)

The public Files API is an API-workspace facility; its documentation does not establish access to consumer chat attachments. It also distinguishes uploaded files from downloadable generated outputs. Do not assume a Claude chat attachment identifier can be handed to the backend for download. [Files API](https://platform.claude.com/docs/en/build-with-claude/files)

Proposed ingestion contract:

1. Claude asks the backend to create an ingestion job and a short-lived upload authorization.
2. If the selected Claude runtime can access the actual original and reach the upload endpoint, an uploader transfers its bytes. Verify filename, size, content hash, and backend receipt.
3. Otherwise, Claude presents an authenticated upload page. The user drops the original there and returns to the same conversation. This preserves Claude as the main interface without pretending chat itself completed storage.
4. The backend retains the original, generates structured extraction, and returns a stable source ID, processing status, and source-view URL.
5. Claude queries job status and presents the resulting synthesis and review items.

For pasted transcript text, capture exactly that text as a text source, with declared provenance. Do not label it an archived original recording. An MCP ingestion call that only supplies a summary is synthesis capture, not source-file preservation.

## Projects, connectors, and durable knowledge

Projects provide instructions, files, and shared context across related conversations. Paid project knowledge can use retrieval when content exceeds its context allocation. A new project model is in staged beta, initially for selected Claude Code users; do not assume this account has it. Neither project context nor a growing chat history replaces explicit backend source versions and review state. [Projects](https://support.claude.com/en/articles/9517075-what-are-projects), [Project retrieval](https://support.claude.com/en/articles/11473015-retrieval-augmented-generation-rag-for-projects)

Remote connectors can expose actions as well as retrieval. Suggested tools include source registration, ingestion status, search, exact-passage retrieval, proposed updates, review, and acceptance. These names are proposed backend capabilities, not existing Claude features. Enforce scope, identity, authorization, and revision checks server-side. Project instructions guide behavior but cannot substitute for those controls.

## HTML wiki, citations, and review

Anthropic documents interactive connectors through MCP Apps, including embedded interfaces that can update connected services. This makes an in-chat review panel credible. Custom integration behavior, authentication, file upload, and rendering must still be tested on the user's actual surface. An ordinary authenticated web page remains a useful fallback. [Interactive connectors](https://support.claude.com/en/articles/13454812-use-interactive-connectors-in-claude)

Proposed source links should identify a source version and exact passage: DOCX paragraph/table anchors, PDF page plus extracted span, or transcript timestamp and speaker where available. Store the quoted text and extraction mapping. Render a highlighted passage beside surrounding context and provide the original download. A model-generated citation alone does not prove that mapping.

Review should show evidence, proposed changes, affected knowledge, and explicit accept/reject controls. An acceptance action must persist a versioned backend decision; a visual approval in an HTML artifact is insufficient unless connected to that operation.

## First proof and evidence limits

Test one DOCX containing a table and image, plus one timestamped transcript. Demonstrate byte-identical storage, extraction boundaries, an exact-passage link, one reviewed change, and retrieval in a fresh conversation. Also test a failed upload and repeated ingestion.

Official documentation establishes component feasibility, not this completed integration. Account rollout, connector permissions, sandbox egress, and original-file availability remain unverified. No vendor or runtime is selected by this report.
