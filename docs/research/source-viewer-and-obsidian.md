# Original-source viewing and Obsidian interoperability

29 September 2026. Research and proposed UX, not an adopted implementation. This extends [citation and review research](citations-and-review.md) without changing its versioned evidence model. Seven primary documentation sources were checked. No viewer or Obsidian integration was built.

## One workspace, several views of the same evidence

The HTML workspace can keep the original source and readable extraction together. Clicking a citation should open an evidence panel inside that workspace, resolve the exact source revision and passage, highlight the supporting text, and retain a route back to the claim or article. The user should not need to leave the workspace merely to inspect evidence.

On a larger screen, show the article and evidence beside each other. Within the evidence panel offer **Readable source**, **Original preview**, **Extraction details** and **Cited by**. On a phone, use full-width views with a clear back action and preserved reading position. An original document's complex table may require horizontal movement; the surrounding controls and explanations should not.

“Original preview” needs an honest meaning. An embedded original PDF can display the actual retained PDF. A PDF generated from a DOCX is a derived preview of that DOCX, not the original file. Keep the original download alongside it and identify the conversion version. HTML extraction offers readable content, but neither HTML nor a generated PDF guarantees reproduction of every Word feature.

## Viewing Word documents

Do not assume that supplying a DOCX URL to an ordinary browser frame produces a dependable Word viewer. A document-rendering component or an Office integration is needed. Two candidate paths deserve evaluation.

**Controlled conversion and an embedded preview.** Convert the retained DOCX into a PDF using an approved processing environment, then serve it through the authenticated workspace. [Mozilla PDF.js](https://mozilla.github.io/pdf.js/) is a primary example of a browser-based PDF parsing and rendering platform. It renders PDFs; it does not convert DOCX. Converter choice, fonts, pagination, tracked changes and comments need separate fidelity tests. A page-rendered preview can complement the searchable structured extraction without pretending they are identical representations.

**Microsoft-hosted document preview where already available.** [Microsoft Graph `driveItem: preview`](https://learn.microsoft.com/en-us/graph/api/driveitem-preview?view=graph-rest-1.0), sections **Permissions**, **Request body** and the opening caution, documents short-lived embeddable previews for SharePoint and OneDrive for Business. Page and zoom options depend on the preview application. Critically, the preview runs with the calling identity's permissions. The URL must not become a reusable citation or be shared across users. Authorize each viewer request, obtain an appropriately scoped preview and keep the permanent citation in The Brain's own namespace. The API does not promise arbitrary exact-text highlighting inside Word's viewer.

[Microsoft's WOPI integration overview](https://learn.microsoft.com/en-us/microsoft-365/cloud-storage-partner-program/online/) describes another path for files stored in a service: implement WOPI endpoints and host the Microsoft 365 iframe. However, cloud integration requires membership in the Cloud Storage Partner Program, which is intended for eligible storage vendors rather than ordinary Microsoft 365 customers. It is not a ready-to-use viewer entitlement conferred by having an Azure account.

None of these paths requires publishing private files to an anonymous viewer URL. If no authorized native preview is available, use the controlled derived preview and original download. Preserve visible limitations instead of weakening access controls to make an embed work.

## Images, audio and exact location

For an image, offer the original alongside the interpreted content, with the cited region highlighted when coordinates exist. For audio, align the retained recording with its transcript and play the cited interval. Keep transcript corrections separate from the underlying media version.

A browser's exact text highlight, a PDF page coordinate and an audio interval are different locators. Map them explicitly; do not claim that an HTML paragraph anchor automatically identifies the corresponding Word position. Where conversion cannot establish a reliable mapping, retain the exact readable-source citation and label original-preview navigation as approximate. The prior citation report defines the relevant selector and version requirements.

## What Obsidian can reproduce

[Obsidian Internal links](https://help.obsidian.md/links), sections **Supported formats**, **Link to a block** and **Interoperability**, documents both wikilinks and Markdown links. It can update internal links when files are renamed. A block link uses a persistent marker such as `^b7c2` and a target such as `[[Source note#^b7c2]]`. Markers allow letters, numbers and dashes. This syntax is specific to Obsidian, and its documentation excludes links to particular portions of tables, quotations and callouts.

Proposed export behavior: map canonical source, article and block identities into a manifest and note metadata. Emit a local block link for supported targets and an ordinary authenticated web citation for exact cells, spans or richer views. Translate identifiers explicitly when generating HTML. A note rename should update the manifest path while leaving the canonical web identity unchanged. Core rename support alone does not synchronize this mapping with our backend.

[Obsidian Backlinks](https://help.obsidian.md/plugins/backlinks) distinguishes linked mentions from unlinked occurrences of a note's name. This supports familiar discovery in the local vault. A note backlink is not inherently an evidential, argumentative or temporal relationship. Export readable relationship sections with internal links, while retaining typed edges and their provenance in structured data. The web workspace can distinguish “cites,” “supports,” “qualifies,” “contradicts” and “mentions”; core backlinks alone cannot guarantee that semantic parity.

[Obsidian URI](https://help.obsidian.md/uri), **Open note**, supports navigation to an encoded note, heading or block. An optional “Open in Obsidian” action could use it once the device's vault mapping is configured. Vault identifiers are local to a folder on that computer. These URIs are convenience links, not universal identifiers for another teammate's installation. Reliable synchronization of metadata, backend reviews or rich highlighting would require an explicit adapter or plugin beyond the documented navigation commands.

[Obsidian Embed files](https://help.obsidian.md/embeds) documents embedded notes/blocks, images, audio and PDFs, including PDF page selection. Exporting permitted media alongside notes could therefore support useful offline reading. Its documented examples do not establish full Word rendering or exact table-cell citation support. Media format and mobile behavior still need verification.

## One authority and explicit offline behavior

For the currently proposed backend authority, Obsidian should first be a portable reading surface and optional working notebook. Label exported knowledge with its revision and export time. Re-exporting must preserve separate user-authored notes. Edits to canonical knowledge should enter the same review and version workflow, rather than silently becoming a second authoritative graph.

Local files can support reading and local backlinks without connectivity. Current job status, shared review actions, refreshed permissions and backend semantic retrieval require connectivity unless separately implemented locally. Offline writes require conflict reconciliation, not merely folder synchronization.

Team use adds per-person export policy and permission-aware backlinks. Even a reference title or quoted snippet can disclose restricted content. Downloaded copies cannot be reliably recalled after access changes. The shared service must enforce current access while the export policy explicitly governs what may leave it. The proposed experience preserves navigability across web and vault while keeping these limits visible.
