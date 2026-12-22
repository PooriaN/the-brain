# Passage citations, navigable sources and knowledge review

Research date: 29 September 2026. Status: proposed design, with six primary specifications or documentation sources. No storage technology, parser or UI framework is adopted here.

## Source-grounded findings

1. [W3C Web Annotation Data Model](https://www.w3.org/TR/annotation-model/), sections **4.2.4 Text Quote Selector**, **4.2.5 Text Position Selector** and **4.3 States**, distinguishes a selected passage from the representation containing it. Exact text with preceding/following context helps distinguish repeated wording. Character offsets are explicitly described as brittle under edits. Representation state matters before selection.
2. [WHATWG HTML Standard](https://html.spec.whatwg.org/multipage/browsing-the-web.html#scroll-to-the-fragment-identifier), **7.4.6.4 Scrolling to a fragment**, defines navigation to an element whose ID matches the fragment. The mechanism does not guarantee that an application's IDs remain stable after regeneration or revisions.
3. [Docling document documentation](https://docling-project.github.io/docling/concepts/docling_document/), **Docling document** and **Basic structure**, describes text, tables, pictures, hierarchy, provenance and layout where available. Content items refer to their hierarchy using JSON pointers. It illustrates conversion from DOCX. This is a useful intermediate representation, not a promise that every Word feature converts faithfully or that pointers persist across reparsing.
4. [W3C PROV-O](https://www.w3.org/TR/prov-o/), **Starting Point Terms**, **wasQuotedFrom**, **wasRevisionOf** and **qualifiedDerivation**, supplies vocabulary for attribution, generation and derivation. It can distinguish a source revision from a synthesis derived from several sources. It does not itself enforce citation correctness or permissions.
5. [W3C Media Fragments URI 1.0](https://www.w3.org/TR/media-frags/), **4.2.1 Temporal Dimension**, defines time-range fragments such as `#t=10,20`, with an exclusive end. It also defines spatial regions. Actual playback, highlighting and source-version behavior still require implementation verification.
6. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), **Validate the Permissions on Every Request** and **Enforce Authorization Checks on Static Resources**, recommends consistent access enforcement. A hard-to-guess source URL or static export is not a substitute for authorization.

## Proposed evidence identity

A citation should identify the source, the exact original revision, the extraction representation and the selected content. Proposed records:

- **Source identity:** the logical document across renames and revisions.
- **Source version:** a specific original file with integrity hash, connector revision and acquisition metadata. A matching hash may indicate identical bytes without proving identical access rights or ownership.
- **Representation revision:** parser version, conversion settings and normalized content. Reparsing unchanged bytes can alter extracted text and layout, so this has its own identity.
- **Passage locator:** persistent block IDs, precise span selectors and the expected text. IDs belong to the application, rather than being regenerated from heading names, array positions or chunk numbers.

A proposed browser URL is `/sources/{source}/versions/{version}/representations/{representation}#block-{id}`. It opens the cited representation. A separately stored passage record supplies highlighting and evidence verification. This URL structure is illustrative, not an adopted API.

Store the quoted text and nearby context alongside offsets in a documented normalized text stream. Repeated passages, Unicode normalization and line-break changes need explicit handling. An ambiguous match should become unresolved, not silently jump to similar text. These are engineering recommendations informed by the annotation specification.

For a table, retain table identity, cell or cell-range identity, headers and merged-cell relationships; row and column numbers alone are insufficient across revisions. For images or layout-dependent evidence, preserve page/region coordinates when available. For recordings, retain media revision, time range and transcript revision. A corrected speaker label should not change the original audio target.

## Source rendering and synthesized articles

Every supported original should have a readable source view preserving extracted structure, with the original available for comparison. Unsupported or uncertain content must be visible. Complex tables, tracked changes, comments and footnotes require format-specific fidelity checks. A source render is not an AI rewrite.

A synthesized article has a separate identity, revision history and authorship. Its claims cite source passages. Markdown and HTML are presentations of these records; a JSON export preserves identities, locators, ontology versions and typed relationships. Markdown alone may lose cell structure or explicit anchors depending on the renderer, so export fidelity needs tests.

Backlinks should distinguish relationships:

| Relationship category | Examples | Meaning |
| --- | --- | --- |
| Evidence | quoted from, supported by, challenged by | Why a claim is grounded or contested |
| Derivation | extracted from, synthesized from, revised from | How an artifact was produced |
| Argument | supports, qualifies, objects to | How propositions relate |
| Navigation | mentions, illustrates, same topic | Useful discovery without asserting support |
| Identity | possible duplicate, confirmed alias | A candidate or accepted entity match |

These are proposed vocabulary categories. Inverse backlinks should reflect the same relationship record, avoiding independently editable copies.

## Revision and review behavior

Retained historical citations continue to target their original evidence. A newer version adds a visible successor link and comparison, not an automatic substitution. Reprocessing needs mappings for retained, split, merged or removed blocks. If a source is deleted or restricted, a permitted unavailable-state response replaces disclosure; historical reproducibility is subject to retention rules.

Review items should show the proposed change, exact evidence, competing interpretation and affected artifacts. Candidate duplicate entities remain separate until resolved. Conflict handling offers correction, changed circumstances, different scope or unresolved disagreement. Record reviewer, reason and input revisions. If evidence changes while review is pending, revalidate the proposal before applying it. Routine enrichment can continue independently.

## Storage direction to decide

| Option | Advantage | Team transition cost |
| --- | --- | --- |
| Canonical backend with HTML/Markdown/JSON exports | One authority for revisions, reviews, IDs and permissions; replaceable reading surfaces | Operating backups, migrations and recovery from the beginning |
| Local vault with backup | Direct file ownership, offline reading and familiar editing | Must add concurrent writes, shared identity, conflict resolution, access control and reliable cross-file updates |

Both are viable. The organisational destination favors evaluating one canonical structured authority with portable exports, potentially running locally initially. Backing up a folder does not by itself define transaction boundaries or a shared authority model. Migration remains manageable if identifiers and export contracts exist from the start.

Permissions must govern sources, exact quote snippets, generated articles, backlinks, graph queries and caches. Mixed-source synthesis needs policy over its contributing evidence or a separately reviewed sanitized version. Exported copies already downloaded cannot be reliably revoked; serving access and export policy are separate decisions.
