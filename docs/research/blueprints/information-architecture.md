# Information architecture blueprints for The Brain

19 December 2026. Research and a proposed design, not an accepted decision. Nothing here changes the store, the code or the decision register. Software found during research was not installed or run.

The question: what folder structure and organisation lets a human browse The Brain and find things, starts from a sensible blueprint, keeps evolving, works for one person now and an organisation later, and is easy for agents to navigate?

How claims are marked:
- **[V]** verified on the fetched primary page. Most pages were read through a fetch tool that summarises them, so the wording is close to the source but not a raw transcript.
- **[S]** secondary only: search summaries or third-party write-ups.
- **[I]** inference by this research, not stated by the source.
- **Proposal** marks a recommendation for The Brain. **Accepted** marks an existing decision in [docs/decisions.md](../../decisions.md).

## Summary

- **Every mature system separates identity from location.** Luhmann's fixed card numbers, Wikidata item IDs, DOIs, Basic Memory permalinks, SharePoint term IDs and "Cool URIs don't change" all give an item an address that survives reorganisation. Folders and paths are where things are shown, not what they are. [V for each source; the convergence is I]
- **Structure is earned, not designed up front.** PARA, ACE ("structure must be earned"), Diátaxis ("good structure develops from within") and Zettelkasten all start small and let hubs appear when material piles up. Johnny.Decimal is the exception: designed up front with hard caps of 10. [V]
- **Membership works better as links than as containment.** Wikipedia categories form a multi-parent graph with no loops. SharePoint hubs "model relationships as links, rather than hierarchy or ownership". Maps of Content are overlays that leave notes in place. A single folder tree forces one parent and makes every reorganisation a move. [V]
- **Renames need aliases.** Wikipedia redirects, Wikidata merge-redirects, SKOS altLabel, Stack Overflow tag synonyms, SharePoint term labels and HTTP 301 all keep old names resolving. [V]
- **Reorganisation should be proposed, approved, then carried out mechanically.** Wikipedia's Categories for discussion (CfD) runs at least 7 days, an admin closes it, and a bot moves the members. SharePoint term merges update tagged content automatically. This matches The Brain's governed change model. [V for the sources; I for the fit]
- **For organisations, classify by function, not by org chart.** ISO 15489 and the UK National Archives (TNA) both base classification on business activity. Names of business units create silos and leave dead folders after a restructure. [V]
- **Generated hubs with no owner decay.** Wikipedia's portals became stale and little-read, and thousands of auto-generated portals were mass-deleted in 2019 [V for the criticism; S for the 2019 history]. Notion attaches an owner and an expiring verification to each wiki page. [V] Every generated view needs a regeneration rule or an owner.
- **Agents navigate files with a small entry map, plus search as the corpus grows.** Karpathy's LLM wiki uses `index.md` plus `log.md` and says index-only navigation works for around 100 sources and hundreds of pages. Beyond that he recommends search. [V] Cursor measured semantic search adding to grep, with the biggest gain on large codebases. [V]
- **Overview files do not help agents navigate, but specific instructions are followed.** A February 2026 study found that repository context files did not speed up finding relevant files and raised cost by about 20%. Specific instructions in them were reliably obeyed. [V] No controlled study isolates directory depth or file naming. [V, absence]
- **Proposed shape for The Brain:**
  - Keep the canonical store flat by kind, with stable IDs. It is never reorganised.
  - Make the taxonomy itself canonical data: concepts with IDs, a preferred label, aliases, multiple parents, and a replaced-by link when retired.
  - Generate every human-facing folder, hub and Map of Content from the canonical store and the taxonomy, as a generalisation of the existing Project projection in [brain/project.py](../../../brain/project.py).
  - Make reorganisation a semantic change record that goes through the governed writer.

## Deep dives

Each dive covers principle, strengths for humans, strengths for agents, growth and reorganisation, and failure modes.

### 1. PARA (Tiago Forte)

- **Principle [V].** Four buckets sorted by how actionable something is:
  - Projects: they end.
  - Areas: they continue indefinitely.
  - Resources: interests.
  - Archives: anything that has gone inactive.
  - Forte says to organise by "the projects and goals you are committed to right now".
- **For humans.**
  - Only four top-level choices.
  - Folders turn over as projects finish, so the active surface stays small.
  - Part 2 lists explicit moves between buckets, for example Projects to Archives, Resources to Projects when an interest "catches fire", and Projects to Resources after harvesting intermediate work. [V]
- **For agents.**
  - PARA is the most common top layer in Claude Code and Obsidian starter vaults. [S]
  - Kenneth Reitz runs a PARA-inspired vault whose CLAUDE.md tells the agent not to restructure folders and to "link liberally". [V]
  - How actionable something is changes over time, so an agent's filing judgement goes stale. [I]
- **Growth and reorganisation.**
  - Reorganising is opportunistic: you move a note while you are already touching it, with no fixed schedule. [V]
  - Every move changes the item's path, which breaks path-based references unless links are ID-based. [I]
- **Failure modes.**
  - The line between Areas and Resources is blurry. [S]
  - Resources turns into a hoarding pile. [S]
  - Each item has only one place, so one resource cannot serve several projects. [S]
  - A personal "Areas" layer does not map onto organisational ownership. [I]
- **Lesson for The Brain [I].** Actionability (active, dormant, archived) is useful but belongs in a facet, not in the item's identity or folder. Present PARA as one view: "my active work".

### 2. Johnny.Decimal

- **Principle [V].**
  - Up to 10 areas (10-19, 20-29 and so on), each with up to 10 categories, each holding IDs of the form `15.22`.
  - "The 'no more than 10' concept is at the heart of Johnny.Decimal."
  - Several systems are distinguished by a prefix, written `SYS.AC.ID`.
- **The index comes first [V].**
  - The JDex is the master index, with one entry per ID.
  - An ID is created in the JDex before anything is filed. "Your filesystem is not your index."
  - The JDex records where each item lives across email, drives and apps.
- **For humans.**
  - IDs are short, easy to say aloud, sort stably and are predictable.
  - The caps stop sprawl.
- **For agents.**
  - The rules are deterministic, and the index-first rule suits agents. [I]
  - Numeric folder names carry no meaning, so an agent must read the JDex to interpret them. [I]
  - A practitioner argued that numeric folders waste tokens and hurt retrieval. This is opinion only. [S]
- **Growth and reorganisation.**
  - Johnny.Decimal advises leaving room in broad areas.
  - An area can be expanded beyond the scheme, with a warning: "So be careful." [V]
  - Reorganising means renumbering, which breaks references. [I]
- **Failure modes [I].**
  - Commitment up front before the material is known.
  - Hard caps force early, often wrong, splits.
  - Organisational use needs someone to govern who allocates IDs.
- **Lesson.** Keep the index-first rule: the catalogue is authoritative and the filesystem is a rendering. Do not adopt numbered folders as identity.

### 3. Zettelkasten and Luhmann

- **Principle [V], from Schmidt 2018.**
  - About 90,000 cards in two collections.
  - Each card has "a fixed position in the file that does not change over time".
  - New cards are inserted by branching, for example `1/1a` between `1/1` and `1/2`.
  - A keyword register lists only one to four entry points per term. The first collection's register had about 1,250 entries and the second about 3,200.
- **Correction to a popular claim [V].**
  - The cards were not reorganised, and revisions were added as new cards.
  - The second collection's register was rebuilt four times.
  - So: the identities stayed fixed, while the index evolved. That is exactly the separation this report recommends.
- **Hub and structure notes [V].**
  - Structure notes map other notes, and overlapping ones form a semilattice rather than a tree.
  - Hubs are entry points into the web of notes.
  - Links should say why they exist.
- **For humans.**
  - Serendipity and dense cross-linking.
  - There is no browsable top level beyond the register and hubs. [I]
- **For agents [I].**
  - Fixed IDs and explained links can be parsed and survive renames.
  - A sparse register is a good model for an agent's entry index.
  - Risk: an LLM can generate links in bulk, inflating the link graph without adding meaning.
- **Growth.** Growth happens by insertion and linking, never by moving. The "Folgezettel" debate continues:
  - Sascha Fast argues numeric sequence IDs are a paper workaround, and time-based IDs plus structure notes suffice. [V]
  - Others argue sequence numbers were central to Luhmann's success. [S]
- **Failure modes.**
  - The Collector's Fallacy: gathering material without processing it. [V]
  - Links without context. [V]
  - Orphan notes. [I]
- **Unverified.** The specific example card `21/3d7a` was not confirmed on a primary source.

### 4. Maps of Content, LYT and ACE (Nick Milo)

- **Principle [V].**
  - A Map of Content (MOC) maps a cluster of notes in context.
  - You build one at the "Mental Squeeze Point", when loose notes start to overwhelm you.
  - MOCs are non-destructive overlays: several MOCs can map the same notes.
  - ACE has three top-level "head spaces":
    - Atlas: knowledge, organised by relatedness.
    - Calendar: time.
    - Efforts: action, organised by importance.
  - "Structure must be earned."
- **For humans.**
  - Very few folders.
  - Curated, readable entry points.
  - Hierarchy is added later without moving files.
- **For agents.**
  - MOCs are index files, the same pattern as the `index.md` entry map. [I]
  - One practitioner setup has the agent read `index.md` before pulling files. It offers no comparative evidence. [V]
- **Growth.** You add a MOC when a cluster gets dense. MOCs can nest, and a top-level "Home" note links them all. The Home note was not confirmed on a primary page. [S]
- **Failure modes [I].**
  - MOCs drift and go stale when hand-maintained.
  - MOCs sprawl.
  - The Atlas becomes a catch-all.
  - Milo himself warns against copying a complex setup too early. [V]
- **Lesson.** MOCs are the right human-facing layer, but in The Brain they should be generated from the taxonomy and records, with optional human-written introductions, not maintained by hand.

### 5. Diátaxis (Daniele Procida)

- **Principle [V].** Documentation falls into four kinds, by the reader's need: tutorials, how-to guides, reference and explanation.
- **Emergent structure [V].**
  - "Good structure develops from within."
  - Documentation is never finished but can be complete at each stage.
  - Don't create empty sections.
  - Organising around product features is "rarely successful".
- **For humans.** Readers know what kind of page they are on.
- **For agents.**
  - Commentators claim a clean split helps retrieval, but this is untested. [S]
  - A page-type field lets an agent pick reference over explanation when it needs exact facts. [I]
- **Growth.** Grows organically in small, publishable steps. [V]
- **Failure modes.** Neighbouring types blur, most often tutorials and how-to guides. [V]
- **Lesson [I].** Diátaxis classifies documents by purpose, not topic. In The Brain it fits as a page-type facet on articles, not as the top folder axis.

### 6. Wikipedia: categories, lists, portals, redirects, Wikidata

- **Categories [V].**
  - Each page is placed in the most specific categories that apply, and can have several.
  - Categories form a graph with multiple parents and forbidden loops.
  - A page normally does not sit in both a category and its parent. The exception is "non-diffusing" subcategories, where the page stays in the parent too.
  - Categories must rest on defining traits, not be used as free tags.
- **Categories, lists and navigation boxes [V].** The three are complementary:
  - Categories update automatically but cannot carry notes.
  - Lists can be annotated.
  - Navigation boxes should be small and cover a whole topic.
- **Renames and merges [V].**
  - Categories for discussion (CfD) normally runs at least 7 days, then an admin closes it.
  - Speedy renames, such as typo fixes, wait 48 hours.
  - A bot moves the members.
  - Hard redirects are not used between categories.
- **Moves and redirects [V].**
  - A page move leaves a redirect at the old title.
  - Double redirects must be repaired, because they are not followed.
  - Linking through a redirect is fine.
- **Wikidata [V].**
  - Item IDs such as `Q42` are persistent identifiers.
  - A merged item becomes a redirect, and its ID is never reused.
  - Each item has one label plus aliases.
- **For humans.** Many ways to browse, and old names still work.
- **For agents [I].** A machine-readable multi-parent graph, stable IDs with aliases, and a precedent for "a human approves, a bot re-files".
- **Failure modes.**
  - Over-categorisation and category clutter. [V]
  - Portals were rarely read and went unmaintained, with stale copied content. [V, criticism essay]
  - The 2018 proposal to end portals was not carried, and a script then mass-created automated portals that were deleted in bulk in 2019. The close is described inconsistently. [S]
- **Lesson.** This is the closest existing blueprint for an evolving shared taxonomy: concepts with stable IDs, multiple parents, aliases, governed renames carried out by a bot, and generated hubs that need an owner or a rule.

### 7. Karpathy's LLM wiki, its implementations, and Basic Memory

- **Principle [V].** Karpathy's gist `llm-wiki.md` was published 4 April 2026 and has about 5,000 stars. It has three layers:
  - Raw sources, which the LLM reads but never edits.
  - A markdown wiki that the LLM owns.
  - A schema file (CLAUDE.md or AGENTS.md) that sets conventions.
  - Two named files:
    - `index.md`, a catalogue with one line per page, read first on every query.
    - `log.md`, append-only, with greppable headings in the form `## [2026-04-02] ingest | Title`.
  - Operations: ingest (one source may touch 10 to 15 pages), query (good answers are filed back into the wiki), and lint (contradictions, orphans, stale claims).
  - The gist names no folders. `raw/` and `wiki/` are community convention.
- **Scale limit [V].** Index-only navigation works "at moderate scale (~100 sources, ~hundreds of pages)". Beyond that, the gist recommends hybrid search.
- **Implementations [V, star counts checked 19 December 2026 via `gh api`].**
  - **AgriciDaniel/claude-obsidian** (17,217 stars, last push 17 December 2026):
    - `inbox/` for intake.
    - `.raw/` for immutable bytes, with a manifest.
    - `wiki/` holding `index.md`, `log.md`, `hot.md` (bounded recent context) and `overview.md`.
    - Typed folders: `sources/`, `entities/`, `concepts/`, `questions/`.
    - `meta/ledgers/` for source and claim ledgers.
  - **Ar9av/obsidian-wiki** (4,035 stars, 14 December 2026):
    - Underscore folders for `_raw/`, `_staging/` (a review queue) and `_archives/`.
    - `_meta/taxonomy.md`.
    - A `hot.md` capped at about 500 words.
    - A single locked, atomic writer for the bookkeeping files.
    - Its README warns that `index.md` links every page, which made graph "shortest paths" meaningless. Bookkeeping files must be excluded from graph analysis.
  - **SamurAIGPT/llm-wiki-agent** (3,800 stars):
    - `raw/` and `wiki/{sources,entities,concepts,syntheses}`.
    - `index.md`, `log.md` and `overview.md`.
  - **Astro-Han/karpathy-llm-wiki** (2,949 stars):
    - Topic folders, one level deep only.
    - Every number, date or quote in an article must appear verbatim in the linked raw file, and a script enforces this.
  - **nashsu/llm_wiki** (22,340 stars) is a desktop app, not a layout.
- **Basic Memory [V, docs and code].**
  - Storage is plain markdown plus a SQLite index.
  - Frontmatter carries a `permalink`.
  - Typed relations use the syntax `- relation_type [[Target]]`.
  - A link to a missing note stays unresolved and reconnects when the note is created.
  - The setting `update_permalinks_on_move` defaults to `False`, so moving a note within a project keeps its permalink and inbound links survive.
  - A move into another project creates a new identity.
- **For humans.** Plain markdown that opens in Obsidian, with backlinks and git history.
- **For agents.** One entry map, a recent-activity log, a bounded "hot" context file and stable permalinks.
- **Growth.** Mostly by adding typed folders and index entries. Reorganising means rewriting links and the index, and lint catches what breaks.
- **Failure modes.**
  - A commenter's benchmark on the gist: wiki-only scored 0.64, chunk RAG 0.72, and the best retrieval pipeline 0.89, because compiling the wiki dropped specific details. [V, a gist comment, not a peer-reviewed result]
  - Errors compound when the model rereads its own summaries. [S]
  - Lint checks structure, not truth. [S]
  - There is no provenance policy. [S]
- **Lesson.** Convergent layout: immutable raw material, typed knowledge folders, a root index and log, a bounded hot file, and a provenance ledger. The Brain already exceeds this on provenance (passage IDs, review, receipts). Its gap is the generated browsable layer.

### 8. Entry-point files: Cline Memory Bank, CLAUDE.md and AGENTS.md, llms.txt

- **Cline Memory Bank [V].**
  - A `memory-bank/` folder holding six files in a dependency order:
    - `projectbrief.md` comes first.
    - It feeds `productContext.md`, `systemPatterns.md` and `techContext.md`.
    - Those feed `activeContext.md` and `progress.md`.
  - The agent reads every file at the start of every task, because its "memory resets completely between sessions".
- **CLAUDE.md [V, code.claude.com/docs/en/memory].**
  - Files from the working directory upwards load at launch.
  - CLAUDE.md files in subdirectories load the first time the agent touches that subdirectory.
  - Files are concatenated rather than overridden, and contradictions may be resolved "arbitrarily".
  - Keep each file under about 200 lines.
  - `.claude/rules/*.md` files with `paths:` frontmatter load only for matching files.
- **AGENTS.md [V, agents.md].**
  - Plain markdown, nestable, and the nearest file to the edited file wins.
  - Stewarded under the Linux Foundation. The site claims "over 60k" projects use it.
  - Claude concatenates while AGENTS.md says nearest wins, so do not rely on overriding. [V for both behaviours, I for the advice]
- **llms.txt [V, llmstxt.org].**
  - Published by Jeremy Howard in 2024.
  - A markdown file with an H1 name, a summary, then H2 sections of `[name](url): note` links.
  - `llms-full.txt` is community convention, not part of the current page. [I]
  - Ahrefs found most llms.txt files receive no requests, and the main readers are coding agents. [S]
- **For humans.** A small, fixed, readable set of orientation files.
- **For agents.** A deterministic boot sequence, and rules that load lazily per folder.
- **Growth.** Poor for the Memory Bank, which is flat and per-project. Good for nested instruction files, which scale with folders.
- **Failure modes.**
  - Stale files that the agent confidently follows. [S]
  - Token cost on every session. [S]
  - Conflicting rules across levels. [I]
  - The study in "Evidence" below found overview content did not help navigation. [V]
- **Lesson.** Entry files should be short, specific and generated where possible. The Brain's `BRAIN.md` orientation file in each Project already follows this pattern.

### 9. Enterprise IA: SharePoint, Confluence, Notion

- **SharePoint [V, Microsoft Learn].**
  - "The world is flat": one site per topic or unit of work, instead of subsites.
  - Subsites are physical and appear in the URL, so a reorganisation breaks the relationships.
  - Hubs link sites together. A site belongs to one hub at a time and can be re-associated.
  - Folders nested more than one or two levels make content hard to discover. Use metadata columns and content types instead.
  - Managed metadata: each term has a unique ID and many labels (synonyms). Merging terms updates tagged content automatically.
  - Enterprise keywords are free tags that can be promoted into the managed term store.
- **Confluence.**
  - Spaces per team or project, a page tree, and labels that cut across spaces. [V]
  - The sidebar shows only the 200 pages nearest your current location. [V]
  - Atlassian advises a shallow hierarchy, a standard label set and a "gardener" for each space. [S]
  - Whether links survive a page move was not verified.
- **Notion [V].**
  - Teamspaces per department.
  - Shared documents are best kept as one database with properties and views.
  - Each wiki page carries Owner, Tags and Verification. Verification expires and prompts the owner to review.
- **For humans.** A flat top level, curated hubs, and filtered views.
- **For agents [I].**
  - Term IDs with many labels are exactly the alias model agents need.
  - Properties can be queried.
  - Verification expiry is a freshness signal.
- **Growth.** Reorganise by re-associating and relabelling, not by moving.
- **Failure modes.**
  - Deep folders exceed path limits. [S]
  - Confluence sprawl: buried pages and duplicate templates. [S]
  - Hubs left without an owner go stale. [I]

### 10. Records management, faceted classification, and letting the taxonomy evolve

- **ISO 15489-1:2016 [V, preview].**
  - Defines a business classification scheme, function, activity and transaction.
  - Records decisions rest on analysing business activity.
- **UK TNA [V].**
  - Model the filing structure on functions, not business units or personal names. Unit names create silos and leave legacy folders after restructures.
  - Use three levels (function, activity, transaction). The upper levels hold no records.
  - Use pointers rather than duplicate copies.
- **National Archives of Australia [S].** Classifying by function survives machinery-of-government changes. The pages timed out, so this is unverified.
- **Faceted classification [V, encyclopaedic summary].**
  - Items are described by combining independent facets rather than by one tree.
  - New facets are added without reorganising.
  - An item can appear in many places.
  - Ranganathan's PMEST facets (Personality, Matter, Energy, Space, Time) are the classic scheme. [S]
- **SKOS [V].**
  - One preferred label per language, plus alternative and hidden labels.
  - `broader` and `narrower` are direct links, with a transitive variant for inference.
  - SKOS has no deprecation mechanism. Common practice adds `owl:deprecated` and `dct:isReplacedBy`. [S]
- **Persistent identifiers.**
  - "Cool URIs don't change": keep subject, classification, status and access level out of identifiers. [V]
  - HTTP 301 marks a permanent move. [V]
  - DOI persistence is a matter of organisation, not technology. [V]
  - ARK prefers opaque identifiers. [S]
- **Stack Overflow [V].**
  - Tag synonyms silently remap variants to the main tag, so they never reappear.
  - Merges cannot be undone. [S]
- **Obsidian [V].** Can update internal links on rename when the setting is on. This only works inside Obsidian.
- **For humans.** Functions are stable labels. Facets give many browse paths.
- **For agents [I].** Facets are typed properties that suit structured queries better than walking folders.
- **Growth.** Add facets or terms. Merges and renames leave aliases.
- **Failure modes.**
  - Functional analysis is costly, and users find function labels abstract. [I]
  - A file system does not prevent misfiling. [V, TNA]
  - Facet notation grows complex. [V]

## Evidence on how agents navigate file trees

What is measured, and what is not:

- **Overview context files did not help navigation [V].** Gloaguen et al., arXiv 2602.11988 (February 2026), tested Claude Code, Codex and Qwen Code.
  - LLM-generated context files changed task success by -0.5 to -2 points.
  - Developer-written files changed it by +2.4 points.
  - Context files raised cost by about 20 to 23%.
  - Overviews did not reduce the steps before the agent opened a relevant file.
  - Specific instructions were followed: a mentioned tool was used about 1.6 times per task, against under 0.01 times when not mentioned.
  - A smaller study (arXiv 2601.20404) found AGENTS.md cut median runtime by 28.6% with comparable completion. [V]
- **Grep plus semantic search beats either alone at scale [V].** Cursor (6 November 2025):
  - Adding semantic search to grep raised offline accuracy by 12.5% on average.
  - In an online test it raised code retention by 2.6% on codebases with 1,000 or more files.
  - Cursor's benchmark is internal.
- **Filesystem tools versus RAG depends on scale [V].** LlamaIndex (13 January 2026):
  - On 5 papers, a filesystem agent scored 8.4 against 6.4 for RAG, but was slower.
  - At 100 to 1,000 documents, RAG was faster and slightly more accurate, and the agent needed a metadata index file.
  - The sample is tiny.
- **Splitting by domain helped at scale [V, abstract].** McMillan, arXiv 2602.05447: 9,649 runs.
  - Retrieving context from files helped frontier models by 2.7% and hurt open models.
  - File format had no significant effect.
  - Scaling to 10,000 tables relied on splitting files by domain.
- **Exploring in a loop beats extra tools [V, abstract].** arXiv 2606.11976:
  - A multi-turn exploration loop raised file-location F1 from 0.199 to 0.677.
  - Extra tools added nothing significant.
  - Agents largely missed narrative documentation and new files.
- **Hierarchical summaries help retrieval.**
  - RAPTOR (ICLR 2024) improved QuALITY by about 20 points. [V, abstract]
  - PageIndex claims 98.7% on FinanceBench using tree-of-contents reasoning, but the figure is vendor-reported and for a full system. [S]
- **Long inputs degrade performance.** Chroma's "Context Rot" found this across 18 models. [S] This argues for small, focused files. [I]
- **Practitioner statements, not measurements.**
  - Anthropic recommends just-in-time retrieval and notes that folder hierarchies, naming and timestamps act as signals. [V, guidance]
  - Claude Code reportedly dropped vector RAG for grep and glob. This is from Boris Cherny, secondary reports only. [S]
  - Letta reports a filesystem-only agent scoring 74.0% on LoCoMo. The page returned 403. [S]
  - Manus treats the filesystem as externalised memory. [V, opinion]
- **Not measured.** No study isolates directory depth or file naming. [V, absence of evidence in the searches made]

What this supports for The Brain [I]:
- A small generated entry map.
- Short, specific orientation files.
- Typed metadata, so facets can be queried.
- Partitioning by domain as the corpus grows.
- Hybrid search beyond a few hundred pages.
- Keep exact figures in sources and passages, never only in compiled pages.

## Proposed information architecture for The Brain

All of this section is a **proposal** unless marked **accepted**.

### Principles

1. **Identity is not location.** Every source, record, article, artefact and concept keeps its ID forever. Paths in human views can change. IDs cannot.
   - This aligns with WD-001 (stable identities, a working default) and D-018 (canonical structured content, accepted).
2. **The canonical store is never reorganised.** It stays flat by kind, as it is today.
3. **The taxonomy is data, not folders.** Concepts, facets and their relationships live in the canonical store and change through governed change records.
4. **Every browsable structure is a projection.** Folders, hubs, Maps of Content, indexes and Obsidian exports are generated from the canonical store plus the taxonomy. They can be deleted and rebuilt at any time.
   - This generalises the existing Project mechanism (D-009, WD-002 and WD-007): `BRAIN.md`, `knowledge/<id>.md` and `.brain/manifest.json`, which pins the revision and file hashes.
5. **Old paths keep working.** Every view rename or move leaves an alias.
6. **Structure is earned.** Start with a few generated views. Add a hub only when a cluster becomes dense or a person asks for one.

### Layer 1: the canonical store (exists today, unchanged)

The current `store/` layout, held in a local Git repository under D-029 (accepted):
- `sources/` holds immutable originals and extractions, with opaque IDs such as `src-311380c80bc6` and passage IDs.
- `records/` holds claims, arguments, assumptions and definitions, as JSON.
- `articles/` holds synthesised articles.
- `artefacts/` holds definitions of generated XLSX and DOCX outputs.
- `changes/` holds semantic change records.
- `policy.json`
- `brain.json`

Proposed additions, both canonical and both only writable through the governed writer (WD-006):
- **`taxonomy/`**: one JSON file per concept, for example `cpt-7f3a9c.json`, holding:
  - `pref_label`
  - `alt_labels` (aliases, including former names)
  - `broader` (zero or more parents, no loops)
  - `kind`, one of topic, function, entity or facet value
  - `scope_note`
  - `status`, one of active or deprecated
  - `replaced_by`
  - `owner`
  - This copies SKOS, Wikidata and SharePoint term IDs: one ID, many labels, multiple parents, and a replacement link when retired.
- **Facet fields on records and articles**, assigned at ingestion by D-004 and D-014 automatic organisation, with targeted review:
  - `concepts`: links to taxonomy IDs.
  - `function`: for organisational use, a function or activity from the business classification.
  - `actionability`: active, dormant or archived, the PARA axis as a facet.
  - `page_type`: for articles, tutorial, how-to, reference, explanation or synthesis, the Diátaxis axis as a facet.
  - `owner` and `verified_until`: on articles and hubs, following Notion.
  - The organisation unit is also a facet, never a folder or ID component, because units change and functions are more stable.
- **`views.json`**: declares which projections exist, which facet or concept each one is generated from, and its regeneration rule.
- **`aliases.json`**: a list of retired view paths, each mapped to the ID it pointed at. Alternatively this can live inside `views.json`.

### Layer 2: generated, human-facing views (proposal)

A single generator renders a browsable tree, for example `views/`, an Obsidian-compatible export, or the HTML workspace navigation. It carries the same generated-file marker and manifest as Projects. A sketch:

- **`Home.md`**: the generated top entry map. It lists the hubs, recent changes (from `changes/`), items awaiting review, and active work. It follows the gist's `index.md` and Milo's Home note, and stays short.
- **`index.md`**: a one-line-per-item catalogue, grouped by concept. It is generated, read first by agents, and excluded from graph analysis.
- **`log.md`**: generated from `changes/`, in greppable dated headings.
- **`topics/<label>/`**: one folder per top-level concept. Each holds:
  - A generated hub page (a Map of Content) listing the concept's narrower concepts, articles grouped by page type, key records, open questions and gaps.
  - An optional human-written introduction, stored canonically as a short article and embedded in the hub.
  - Items with several concepts appear in several hubs, as links or stubs, never as duplicated content.
- **`work/`**: active, dormant and archived Projects (PARA as a view). This is where the existing Project working sets surface.
- **`functions/`**: added in the organisational stage. The ISO 15489 and TNA axis, generated from the `function` facet.
- **`sources/`**: browsable by origin and date, with each source linking to its readable extraction and original.
- **Per-folder `AGENTS.md` or `CLAUDE.md`**: added only where a view has specific rules. These contain instructions, not overviews, given the Gloaguen result.

Folder names in views use human labels, because humans browse by name. Every file carries its canonical ID in frontmatter, and every link resolves by ID. Folder names can therefore change without breaking anything.

### How links stay stable (proposal)

- **Canonical links only use IDs.** Record relations, evidence passages, article citations and the taxonomy's `broader` all point at IDs, never at paths. This is already true of records and passages.
- **View links resolve by ID.** In Markdown exports, emit links with the ID in frontmatter or block markers, as in the earlier Obsidian research ([source-viewer-and-obsidian.md](../source-viewer-and-obsidian.md)).
- **A view rename leaves a stub.** When a view path changes (a concept is renamed, split or merged), the generator writes a small redirect stub at the old path naming the new location and ID, and records the mapping in `aliases.json`. Wikipedia's double-redirect rule applies: on each regeneration, collapse chains so a stub always points at a live target.
- **Concept renames add labels.** A renamed concept keeps its ID and gains its old name as an `alt_label`. Search and agents still resolve the old name, as with Stack Overflow synonyms and Wikidata aliases.
- **Concept merges retire one ID.** The merged ID becomes `deprecated` with `replaced_by`, and is never reused.
- **Projects already pin revisions and hashes.** A refresh after a reorganisation reports which projections moved, using the existing stale-detection path.

### How reorganisation is proposed and approved (proposal)

Modelled on Wikipedia's CfD-then-bot pattern, and on The Brain's accepted change model (D-015, D-023, D-024; WD-003 and WD-006):

1. **Detect.** A scheduled lint, or the ingestion agent, notices a signal, for example:
   - A hub over a size threshold (Milo's squeeze point).
   - A concept with very few items.
   - Two concepts with heavily overlapping members or near-synonym labels.
   - Items with no concept.
   - A hub whose verification has expired.
   - A user search that returned nothing, or a repeated question.
2. **Propose.** The agent writes a semantic change proposal to `changes/`, of a type such as `taxonomy.split`, `taxonomy.merge`, `taxonomy.rename`, `taxonomy.reparent`, `taxonomy.add` or `refile`. The proposal carries:
   - A structured before and after.
   - The affected records and views.
   - The evidence for the change, such as member counts, overlap and query logs.
   - The aliases the change will create.
   - A rollback.
3. **Classify the risk under the policy.**
   - Low-risk operations auto-apply under D-023 and D-024. Examples: adding a concept below an existing one, filing a new item, adding an alias.
   - Consequential operations go to the user. Examples: merging or deleting a concept, changing top-level hubs, re-filing many items, and anything in organisational scope.
   - The thresholds belong in `policy.json`. Projects cannot override them (WD-007).
4. **Apply.** The governed writer commits the taxonomy change and facet updates atomically against the expected revision. The generator then re-renders the views and writes alias stubs, like the Wikipedia bot step.
5. **Verify.**
   - No broken links in the views.
   - No orphan items.
   - No alias chains.
   - Project manifests flag that they are stale.
   - Every operation is recorded in `log.md`.
6. **Organisational stage.** Each top-level hub or function gets an owner. CfD-style proposals are visible to the owner for a review window before they apply, and the user or owner decides.

### Start-up blueprint (proposal)

- **Day one.**
  - The concept list is seeded by an agent from the existing records and articles, about 5 to 12 top-level concepts. This is an inference from the "no more than 10" and "earned structure" sources.
  - Generated `Home.md`, `index.md` and `log.md`, `topics/` hubs, and `work/` from Projects.
  - No `functions/` yet.
- **Growth triggers.**
  - Split a hub when it exceeds a size threshold.
  - Add hybrid search once the corpus passes a few hundred pages, following Karpathy's scale note and the Cursor and LlamaIndex results.
  - Add `functions/` and owners when a second person joins.

### Open questions for the user

- **Readable or opaque record IDs.**
  - Record IDs are currently readable slugs such as `clm-d005-preserve-reasoning` and `asm-structure-beats-plain-rag`.
  - Source IDs are already opaque hashes.
  - Cool URIs, Wikidata and ARK all argue for opaque, meaningless IDs, because a meaningful slug goes stale when the claim's wording or scope changes.
  - The options:
    - Keep slugs, and treat them as frozen even when the label changes.
    - Move to opaque IDs with a label field.
  - This is not decided here, and no files were changed.
- **Where the taxonomy lives.** Concepts could be a new canonical kind (`taxonomy/`), or a record kind inside `records/`. This depends on schema preferences.
- **Which views first.** For example the HTML workspace navigation only, an Obsidian export only, or both.
- **The auto-apply threshold.** How much taxonomy change may happen without the user, in personal scope and later in organisational scope.

## Gaps in this research

- **Practitioner experience from X is missing.**
  - The read-only X CLI wrapper points at a missing Python 3.14 interpreter.
  - Running its script with the system Python worked, but X returned HTTP 429 (rate limited), so no X results were collected.
  - Karpathy's original X post was not located. The gist was.
- **Pages not retrieved:**
  - National Archives of Australia (timeouts and 403).
  - ISO (403; a preview PDF was used instead).
  - The Luhmann archive (no content).
  - Letta's benchmark page (403).
  - Atlassian move-page help (404).
- **Unverified:**
  - Luhmann card `21/3d7a`.
  - Milo's Home note and "fluid frameworks" on a primary page.
  - The Johnny.Decimal multiple-system prefix format.
  - The outcome of Wikipedia's 2018 portals RfC.
- **GitHub repository lists** are the top results by stars for the queries used, not an exhaustive survey.
- **None of the proposals here has been prototyped or tested** against the store.

## Sources

All accessed 19 December 2026.

**PKM methods**
- https://fortelabs.com/blog/para/
- https://every.to/forte-labs/para-part-2-just-in-time-organization-850888
- https://kennethreitz.org/essays/2026-03-06-obsidian_vaults_and_claude_code
- https://forum.obsidian.md/t/challenging-paras-traditional-folder-approach/110515 (search summary)
- https://fabric.so/learn/para-method (search summary)
- https://johnnydecimal.com/10-19-concepts/11-core/11.01-introduction/
- https://johnnydecimal.com/10-19-concepts/11-core/11.05-the-jdex/
- https://johnnydecimal.com/10-19-concepts/13-multiple-systems/13.01-introduction/
- https://johnnydecimal.com/10-19-concepts/13-multiple-systems/13.11-multiple-system-guidelines/
- https://johnnydecimal.com/documentation/expand-an-area-overview.md
- https://zettelkasten.de/introduction/
- https://zettelkasten.de/posts/no-categories/
- https://zettelkasten.de/posts/luhmann-folgezettel-truth/
- https://zettelkasten.de/posts/understanding-hierarchy-translating-folgezettel/
- Schmidt, J. F. K., "Niklas Luhmann's Card Index", Sociologica 2018: https://sociologica.unibo.it/article/download/8350/8270?inline=1
- https://blog.linkingyourthinking.com/notes/ace-folder-framework
- https://blog.linkingyourthinking.com/notes/mocs-overview
- https://diataxis.fr/
- https://diataxis.fr/how-to-use-diataxis/
- https://diataxis.fr/map/
- https://www.mindstudio.ai/blog/ai-second-brain-obsidian-vault-folder-architecture

**Wikipedia, enterprise IA and records management**
- https://en.wikipedia.org/wiki/Wikipedia:Categorization
- https://en.wikipedia.org/wiki/Wikipedia:Categories,_lists,_and_navigation_templates
- https://en.wikipedia.org/wiki/Wikipedia:Categories_for_discussion
- https://en.wikipedia.org/wiki/Wikipedia:Overcategorization
- https://en.wikipedia.org/wiki/Wikipedia:Redirect
- https://en.wikipedia.org/wiki/Wikipedia:Moving_a_page
- https://en.wikipedia.org/wiki/Wikipedia:Navigation_template
- https://en.wikipedia.org/wiki/Wikipedia:Portal
- https://en.wikipedia.org/wiki/Wikipedia:The_Problems_with_Portals
- https://en.wikipedia.org/wiki/Faceted_classification
- https://www.wikidata.org/wiki/Help:Items
- https://www.wikidata.org/wiki/Help:Merge
- https://learn.microsoft.com/en-us/sharepoint/information-architecture-modern-experience
- https://learn.microsoft.com/en-us/sharepoint/planning-hub-sites
- https://learn.microsoft.com/en-us/sharepoint/managed-metadata
- https://confluence.atlassian.com/doc/organize-your-space-829076206.html
- https://www.notion.com/help/guides/build-a-docs-first-culture-with-a-beautiful-team-wiki-powered-by-a-database
- https://www.notion.com/help/guides/how-to-set-up-your-notion-workspace-for-your-team
- ISO 15489-1:2016 preview: https://cdn.standards.iteh.ai/samples/62542/fe383f4fe10448d5b22ce628b1542ed6/ISO-15489-1-2016.pdf
- The National Archives (UK), Managing digital records without an electronic record management system: https://cdn.nationalarchives.gov.uk/documents/information-management/managing-electronic-records-without-an-erms-publication-edition.pdf
- https://www.w3.org/TR/skos-reference/
- https://www.w3.org/Provider/Style/URI
- https://www.rfc-editor.org/rfc/rfc9110
- https://www.doi.org/the-identifier/what-is-a-doi/
- https://stackoverflow.blog/2010/08/tag-folksonomy-and-tag-synonyms
- https://obsidian.md/help/Linking+notes+and+files/Internal+links

**LLM wikis and agent conventions**
- https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f
- https://github.com/AgriciDaniel/claude-obsidian
- https://github.com/Ar9av/obsidian-wiki
- https://github.com/SamurAIGPT/llm-wiki-agent
- https://github.com/Astro-Han/karpathy-llm-wiki
- https://github.com/nashsu/llm_wiki
- https://github.com/breferrari/obsidian-mind
- https://github.com/basicmachines-co/basic-memory
- https://aihola.com/article/karpathy-llm-wiki-rag-replacement (secondary)
- https://extendedbrain.substack.com/p/the-wiki-that-thinks-ingest-lint (secondary)
- https://aksel.mataroa.blog/blog/karpathys-llm-wiki-full-analysis-with-comments/ (secondary)
- https://docs.cline.bot/prompting/cline-memory-bank
- https://kangax.substack.com/p/memory-bank-and-the-many-failures (secondary)
- https://code.claude.com/docs/en/memory
- https://agents.md/
- https://llmstxt.org/
- https://ahrefs.com/de/blog/llmstxt-study/ (secondary)

**Agent navigation evidence**
- https://arxiv.org/abs/2602.11988
- https://arxiv.org/abs/2601.20404
- https://cursor.com/blog/semsearch
- https://www.llamaindex.ai/blog/did-filesystem-tools-kill-vector-search
- https://arxiv.org/abs/2602.05447
- https://arxiv.org/abs/2606.11976
- https://arxiv.org/abs/2401.18059
- https://github.com/VectifyAI/PageIndex (vendor claim)
- https://research.trychroma.com/context-rot (secondary summaries)
- https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- https://www.anthropic.com/news/contextual-retrieval
- https://newsletter.pragmaticengineer.com/p/building-claude-code-with-boris-cherny (secondary)
- https://www.letta.com/blog/benchmarking-ai-agent-memory (403; secondary)
- https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus
