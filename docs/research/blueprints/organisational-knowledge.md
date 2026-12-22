# Blueprints for organisational knowledge: from one person to a company

Research date: 19 December 2026. Status: research evidence and proposals. Nothing here is an accepted decision; see [docs/decisions.md](../../decisions.md). Organisational work is milestone M8 in [ROADMAP.md](../../../ROADMAP.md), but M4 already warns not to "retrofit authority semantics after live data exists", and requirements R-07, R-09 and I-04 in [docs/requirements.md](../../requirements.md) already demand identity, ownership, permissions and access-change handling in the core records. This document is the concrete answer to those requirements, measured against the current code in `brain/`.

## How to read the evidence labels

- **Verified:** I read the primary documentation, paper abstract or source repository on 19 December 2026 and the statement reflects what it says. This verifies what the maintainer documents, not that the software behaves that way in production.
- **Claim:** secondary write-ups, vendor marketing, search-engine extracts, or my own background knowledge that I did not re-open today.
- **Proposal:** my recommendation for The Brain.

Method and limits:

- Primary pages were opened with a web fetcher; GitHub data came from `gh api` (stars, last push, licence as of 19 December 2026).
- Practitioner signals came from the read-only X reader. Its wrapper script points at a missing Python 3.14 interpreter, so I ran the same reader script with the system Python. No configuration was changed.
- Not opened: the CACM/ACM Queue "Industry-scale knowledge graphs" paper (HTTP 403) and Airbnb's Medium engineering posts (HTTP 403). Statements about them are claims.
- Nothing was installed, cloned for execution, or run. Onyx, Cognee, Letta and OB1 are covered in [systems-landscape.md](../systems-landscape.md) and not re-researched here.

## Summary

- **Every serious system separates "who may see a source" from "who may change shared meaning".** Glean, Atlassian, Microsoft and PipesHub mirror source ACLs into the index. Shared vocabulary (DataHub, OpenMetadata, Palantir, dbt, Ontos) is governed by a different mechanism: owners, reviewers and proposal workflows. The Brain needs both, as two separate fields and two separate checks.
- **Query-time trimming of source documents is a solved, widely copied pattern.** The unsolved part is derived content: summaries, extracted claims, entity cards, embeddings, counts. Most vendor docs are silent on it (Glean, Atlassian, Cognee: verified silence).
- **Three working answers for derived content exist.** Palantir markings propagate down lineage "unless the marking is explicitly removed" (verified). Microsoft Copilot makes new AI-generated content inherit the highest-priority sensitivity label of its sources (verified for the Channel Agent wording and the override table; the general Copilot wording comes from search extracts of Microsoft Learn). gbrain treats a synthesized concept as private if any contributing atom's origin is private, "even after a rename" (verified in its docs). All three are taint propagation: derived access is at most the most restrictive input, and widening it is a separate, privileged act.
- **Revocation and freshness are where systems actually break.** Atlassian hides a connector's results entirely while its permissions are out of sync (verified): fail closed. Glean defines "permission freshness" and "identity freshness" as measured properties without publishing figures (verified). Zanzibar's "new enemy" problem shows ordering matters: content written after a revocation must never be checked against the older ACL (verified, Authzed's explanation of the paper).
- **Access is about everyone who will see the answer, not only the asker.** A position paper whose authors include Microsoft researchers argues content must be "explicitly authorized for all users involved in the interaction" (verified, abstract). Microsoft's own Teams Channel Agent does not do this and documents the leak (verified). Supermemory's open-source company brain limits a public-channel answer to public memory (verified).
- **Existence leaks are real.** gbrain applies the caller's read policy to every contributing referrer before computing backlink counts (verified). IDs, counts, "N hidden sources" messages and rankings all need the same filter as content.
- **Shared meaning scales through graded write authority, not open editing or central control.** KCS confidence states separate draft, unvalidated and validated articles (verified); candidates reportedly can only create unvalidated ones (claim). Wikipedia escalates protection only on disruption and keeps most pages open (verified). DataHub separates "manage glossary", "manage direct children" and "propose" privileges (verified). OpenMetadata routes AI-proposed glossary terms to human reviewers even when the glossary has none (verified).
- **Confidence should gate audience.** KCS lets an article reach partners and customers only once validated (verified). Copilot will "reference it with a link" rather than summarise content whose EXTRACT right is missing (verified). Both separate "can know it exists" from "can read it" from "can have it summarised".
- **The user's half-remembered Databricks project is most likely `databrickslabs/ontobricks`** (667 stars, created April 2026). It turns Unity Catalog tables and parsed documents into an OWL knowledge graph, with LLM-driven, human-in-the-loop ontology generation and a server-enforced DRAFT, IN-REVIEW, PUBLISHED lifecycle with single-editor leases, quorum sign-off and an append-only review trail (verified, README). Its sibling `databrickslabs/ontos` (242 stars) is a business catalog whose ontology generator is explicitly "Adapted from OntoBricks" (verified, source code). Both are relevant to the separate ontology research thread.
- **The 2026 "company brain" wave is mostly permission mirroring plus memory.** Real engineering is visible in gbrain (34.5k stars), PipesHub (4.2k) and supermemory's company-brain (1.2k). Launches such as "Brain" (September 2026) are press releases without technical evidence (claim).
- **The Brain's current records have no owner, access, sensitivity or principal identity.** `actor` is `{kind, name}`, approvals record `by` as a string, and the store has one `writer_id`. The `scope` field is semantic applicability, not access, and must not be overloaded. Adding a small set of fields now, defaulting to "one private principal", avoids a rewrite at M8 (proposal).

## Deep dives

### 1. Zanzibar, OpenFGA and SpiceDB: relationship-based access control

What it is:

- Google's Zanzibar stores and evaluates ACLs for "hundreds of client services", scaling "to trillions of access control lists and millions of authorization requests per second", with p95 latency "less than 10 milliseconds" and availability above 99.999% over three years (verified, paper abstract).
- OpenFGA (6,294 stars, Apache-2.0, pushed 18 Dec 2026) and SpiceDB (7,287 stars, Apache-2.0, pushed 18 Dec 2026) are open implementations (verified, gh).

How shared meaning is governed: not its concern. It governs access, and only that. Its authorization model (types and relations) is itself a schema that someone must own.

Who can change what: relationships are tuples such as "user X is viewer of folder Y". Writes are ordinary API calls by the owning application.

How permissions flow into retrieval and derived content:

- OpenFGA's RAG guidance: retrieve candidates, filter through the authorizer, pass only permitted documents to the model. Per-document checks are "fine" for small sets; ListObjects is "dramatically cheaper" at scale. Folder permissions cascade to descendants. Attribute conditions such as classification are evaluated "at check time" (verified).
- A third-party vendor doc suggests pre-filtering with ListObjects only below about 1,000 objects and over-fetching otherwise (claim).
- Nothing in the OpenFGA RAG page covers derived content or chunks (verified silence). You must model a summary as an object with its own relations.

Stale and conflicting knowledge:

- The "new enemy" problem: failure "to respect the ordering between ACL updates or when we apply old ACLs to new content" (verified, Authzed quoting the paper).
- Zookies or ZedTokens record the permission snapshot at write time. Later checks are "at least as fresh". The trade-off is false negatives for very recent grants, never false positives (verified, Authzed).

What breaks at scale: list-style queries ("everything this user can see") get expensive with deep models. Keeping tuples in sync with source systems is your problem, not the engine's.

Evidence quality: strong for the model; production numbers are Google's own.

Lesson for The Brain: keep the permission model expressible as subject, relation, object from day one, even if the M1 engine is a dictionary lookup. Record which ACL version a derived record was computed against.

### 2. Microsoft 365 Copilot: semantic index, Purview labels and the participant problem

How shared meaning is governed: Microsoft Graph is a content and signal graph, not a governed vocabulary. Meaning is left to SharePoint metadata; Copilot uses library column metadata "as additional signals" when a query is scoped to a library (verified).

Who can change what: inherited from Microsoft 365 permissions. Indexing "doesn't change access permissions to content" (verified).

How permissions flow into retrieval:

- The tenant-level semantic index is organisation-wide but "only surfaces the results to a user if the user already has access to the content" (verified).
- Sharing an org-wide link does not put a file in the tenant index; only users who open it get it added to their user index (verified).
- The only exclusion lever for search is making a whole site non-searchable, which removes it from both search and the semantic index (verified).

How permissions flow into derived content (the most explicit published rule found):

- "The highest priority label is displayed in the chat and is used for label inheritance when new AI-generated content is created" (verified, stated for Channel Agent as one of the considerations it shares with Microsoft 365 Copilot). The general Copilot wording, that new content inherits the label with the highest priority, comes from search extracts of Microsoft Learn training modules (claim).
- An inherited label replaces a lower-priority manual label but never a higher one (verified).
- If the inherited label cannot be applied, "the text won't be added to the destination item" (verified). This is fail closed.
- If the user has VIEW but not EXTRACT, Copilot "won't summarize this content but can reference it with a link" (verified). This is a useful three-level distinction: discover, read, derive.
- Container labels on Teams or SharePoint sites are not inherited by their items, so those items "can't support sensitivity label inheritance" (verified). Derived-content protection only works where labels sit on items.
- Teams Channel Agent "honors the EXTRACT permission" for the requester only, so it "could summarize the content of items that one or more users in the channel don't have permissions to open" (verified). Information barriers are not supported there (verified).
- A position paper whose authors include Microsoft researchers argues content must be "explicitly authorized for all users involved in the interaction" and says the approach is deployed in Copilot Tuning (verified, abstract only).

Stale knowledge: SharePoint content accessible to two or more users is indexed daily; updates to indexed documents are indexed "immediately" (verified). No statement on how fast a revocation reaches the index.

Conflicting knowledge: not documented. Copilot grounds on whatever the user can access; it has no notion of an accepted or superseded version beyond the files themselves (verified silence in the pages read).

What breaks at scale: oversharing. Microsoft's own mitigation list (site exclusion, DLP, sensitivity labels, access reviews) is about fixing source permissions, because the index faithfully exposes whatever is overshared (verified).

Evidence quality: primary documentation, current as of 8 December 2026. Behaviour not independently tested.

Lesson for The Brain: distinguish discover, read and derive rights; derived output inherits the most restrictive input; when propagation cannot be applied, refuse to write rather than write unlabelled. Check access for every audience of an output, not only the requester.

### 3. Glean: permission mirroring and the enterprise graph

How shared meaning is governed: Glean's "Knowledge Graph" connects content, people and activity for ranking; the "Enterprise Graph" combines it with personal graphs (verified, glossary). No governed vocabulary or approval workflow is documented.

Who can change what: sources remain authoritative; Glean indexes them. Admins can configure access "at the individual item level" with inclusion and exclusion rules (verified).

How permissions flow into retrieval:

- Permission mirroring: Glean "syncs source access rules and associates them with indexed content" and "checks source-derived permissions when it serves a result" (verified).
- Two modes: indexed access (previously crawled content and permissions) and live retrieval (query the source at request time) (verified).
- Activity data: individual personalisation is isolated per user; collective insights require data from multiple users before they are shown (verified). That threshold is a guard against inferring one person's behaviour from aggregates.

Derived content: no documented rule for entities, summaries or people inferences (verified silence). A Glean-authored comparison piece says access is resolved at query time "rather than from static snapshots" (claim, marketing).

Stale knowledge: "permission freshness", "identity freshness" and "indexing latency" are defined as measurable properties (verified). No numbers are published (verified absence).

Conflicting knowledge: not documented (verified silence). Ranking by activity and authority signals presumably decides which of two contradicting documents surfaces first (claim).

What breaks at scale: group membership drift (identity freshness), connectors whose sources cannot express object-level permissions, and the gap between an index snapshot and live permissions.

Evidence quality: product documentation; engineering internals not published.

Lesson for The Brain: record `acl_synced_at` and identity freshness per connector source and treat both as monitored quantities, not assumptions.

### 4. Atlassian Teamwork Graph and Rovo: fail closed when out of sync

How shared meaning is governed: the Teamwork Graph links Jira, Confluence and connected third-party objects. No vocabulary governance is documented in the pages read.

Who can change what: Rovo "permissions mirror the current user's permissions"; agents are "bounded by the end-user's permissions" and never elevate them (claim, search extract of Atlassian community and support pages).

How permissions flow into retrieval:

- Connector objects must carry a `permissions` attribute. Access controls inside one entry are ANDed; principals inside one access control are ORed, for example `((user-123 OR group-456) AND group-789)`. Principal types are USER, GROUP, ATLASSIAN_WORKSPACE and CONTAINER (inherit the container's ACL). The total is capped at 500 principals (verified).
- Enforcement requires a "user link" mapping the external identity to an Atlassian account; until then the graph cannot enforce permissions for that user (verified).
- Teamwork Graph CLI permissions are enforced server-side so local tampering cannot bypass them (claim, search extract of Atlassian support pages).

Stale knowledge:

- Atlassian checks that permission updates are applied within each connector's "freshness window". If updates are delayed or failing, "Rovo hides results from that connector until permissions are back in sync" (verified). Salesforce is checked per query instead (verified).
- Deleting a document removes it from Search, Chat and Agents (verified).
- Conflicting content: not documented (verified silence).

Derived content: not documented (verified silence).

What breaks at scale: the 500-principal cap forces group modelling; user linking is a prerequisite that can silently leave users without results.

Evidence quality: primary support and developer docs.

Lesson for The Brain: the AND-of-ORs ACL shape is expressive enough for most organisations and simple enough to store on every record. Fail closed on stale permission data.

### 5. Palantir Foundry Ontology: markings that follow lineage, proposals that work like pull requests

How shared meaning is governed:

- The Ontology defines object types, properties and links over datasets. Changes go through ontology proposals, "analogous to a Pull Request", with assigned reviewers and each changed resource as a task (claim, search extract of Palantir docs).
- Proposals are disabled by default and must be enabled by an organisation administrator; merged proposals cannot be reverted automatically (claim, search extract).

Who can change what: object and property security policies are managed on the object type in Ontology Manager, independent of backing data sources (verified).

How permissions flow into retrieval and derived content:

- Object security policies control rows; property security policies control columns; together "cell-level security" (verified).
- Granular row and column controls "only apply at read time" and do not carry into downstream outputs or exports; Palantir says to pair them with markings for that (verified).
- Markings are mandatory controls, conjunctive (the user needs every marking), and derived resources "will assume a marking unless the marking is explicitly removed". Removing one requires the "Expand Access" permission on the marking itself, not just ownership (verified).
- Restricted views and multi-datasource objects let different columns of one object carry different access (verified).
- A property referencing a media file needs its own permissions or the file can be reached directly (verified). Same failure mode as an original-source link in The Brain's HTML view.

Stale knowledge: policy changes on object types "take effect almost immediately" (verified, page summary).

What breaks at scale: read-time-only controls leak through exports and derived datasets, which is why markings exist. Ontology change review becomes a bottleneck without per-resource reviewers.

Conflicting knowledge: handled as schema change review (proposals) rather than as contradicting facts; instance-level conflicts are left to the data pipelines (claim).

Evidence quality: primary docs for security and markings; proposal details from a search extract of primary docs.

Lesson for The Brain: this is the clearest blueprint for derived records. Access propagates with evidence lineage automatically; widening access on a derived record ("declassification" or "publish to team") is a separate, privileged, audited action.

### 6. Unity Catalog, OntoBricks and Ontos: hierarchical ownership, attribute policies, and the repos the user remembered

Unity Catalog (4,151 stars, Apache-2.0, pushed 19 Dec 2026, verified gh):

- Object owners "have all privileges on that object, including the ability to grant privileges"; the owner of the containing catalog or schema can also grant (verified).
- Owners can delegate administration with a `MANAGE` privilege (verified).
- BROWSE lets users see an object's owner (verified); the page did not confirm wider metadata-only discovery.
- Attribute-based access control: governed tags on data, plus identity and context attributes, drive row filter and column mask policies attached at metastore, catalog, schema or table level and "evaluated dynamically". Metastore policies, identity and context attributes and DENY policies are Beta (verified).

Ontos (`databrickslabs/ontos`, 242 stars, licence not machine-detected, pushed 19 Dec 2026, verified gh and README):

- Searches for "unity catalog ontology" otherwise return only small personal repos with 0 to 4 stars (verified).
- Asset types, fields and valid relationships derive from an OWL ontology file loaded at startup; business concepts load from RDF/RDFS taxonomy files. Adding concepts means asking an administrator to add files and restart (verified, user guide).
- Lifecycle: Draft, Proposed, Under Review, Approved, Active, Certified, Deprecated, Retired (verified).
- Roles: Admin, Data Governance Officer, Data Steward (review and approve), Data Producer, Data Consumer, Security Officer (verified).
- Exposes governance through MCP and offers "AI-assisted analysis" in steward reviews, described as a tool "to assist, not replace, human judgment" (verified, README and user guide).
- The source includes an `ontology_generator_manager.py`: an LLM agent with schema-inspection tools that generates an OWL ontology in Turtle from table metadata, "Adapted from OntoBricks", with generation runs recorded per user (verified, source code read; not run). The user guide describes adding concepts through administrator-loaded RDF files, so how generated output is reviewed before it enters the catalog was not established.

OntoBricks (`databrickslabs/ontobricks`, 667 stars, licence not machine-detected, created 7 April 2026, pushed 19 Dec 2026, verified gh and README). This is most likely the project the user remembered:

- Turns Unity Catalog tables, views, metric views and parsed documents into an OWL knowledge graph mapped through R2RML, queryable by SPARQL and GraphQL, exposed to agents over MCP (verified).
- Ontology generation is a "resumable, human-in-the-loop wizard": Detect candidate entities from metadata and documents, Review them (include, exclude, edit, add), then Complete relations, attributes and axioms. Every run appends; "locked entities are never renamed or removed"; a draft whose source changed since detection is flagged for re-detection rather than reused (verified).
- Governance: every domain version is DRAFT, IN-REVIEW or PUBLISHED, "enforced server-side"; a single editor holds a draft through auto-releasing leases with admin take-over; reviews collect sign-offs "with a configurable quorum"; every decision is persisted append-only (verified).
- Access: MCP graph tools "run as the end user"; Viewers can search and chat while writes stay blocked; each domain chooses exactly what it publishes to agents (verified, release notes in README).
- An "Ontology Pitfalls Detector" runs 19 structural, logical and semantic checks (verified as documented).

Stale and conflicting knowledge: Ontos and DataHub-style lifecycles end in Deprecated and Retired rather than deletion (verified for Ontos). OntoBricks flags stale drafts and schema drift (verified). Neither documents how contradicting facts in the graph are resolved (verified silence).

How permissions flow into derived content: Unity Catalog records lineage, but the pages read did not say that grants or tags propagate along it (not verified either way).

What breaks at scale: tag sprawl without governed tag definitions, and ownership held by individuals who leave. Delegated `MANAGE` and group ownership are the documented mitigations.

Evidence quality: primary docs and repositories; Ontos and OntoBricks are young Labs projects, not product commitments (claim based on the `databrickslabs` organisation convention).

Lesson for The Brain: give every record and every vocabulary namespace an owner principal that can be a group; separate "can grant" from "can edit".

### 7. DataHub and OpenMetadata: governing a shared business glossary

DataHub (13,138 stars, Apache-2.0) and OpenMetadata (16,116 stars, Apache-2.0), both pushed 19 Dec 2026 (verified gh).

How shared meaning is governed:

- DataHub terms sit in nested term groups; terms link with Inherits and Contains relationships, forming a "business ontology" so concept mappings can change "without re-tagging assets" (verified).
- DataHub terms move through Draft, Published and Deprecated; glossaries can be kept in Git and ingested by CLI or GitHub Action (verified).
- OpenMetadata: when a glossary has reviewers, new terms start as Draft and a task goes to the reviewers; only assigned reviewers can approve or reject (verified).

Who can change what:

- DataHub separates "Manage Glossaries" (anywhere), "Manage Direct Glossary Children" and "Manage All Glossary Children" (subtree authority), plus "Propose Create Glossary Term" for users without create rights (verified). This is namespace-scoped write authority with a proposal path for everyone else.
- OpenMetadata: a glossary without reviewers approves terms by default, but AI-proposed terms are always Draft and "only a person can approve them", escalating reviewers, then owners, then administrators (verified).
- OpenMetadata: an asset tagged with an unapproved term keeps the tag pending and invisible until approval; rejection removes it (verified). Usage of an unapproved definition is held, not silently applied.

Permissions into retrieval: glossary visibility is platform-wide in both; access control applies to data assets, not to definitions (claim, not checked in depth).

Stale and conflicting knowledge: DataHub hides Deprecated terms from default search (verified); OpenMetadata keeps rejected terms marked Rejected (verified). Neither documents how two contradicting definitions of one term from different domains are reconciled (verified silence).

What breaks at scale: glossaries with no active reviewers, duplicate terms across domains, and definitions that drift from use. The proposal path and subtree authority exist to keep central teams from becoming the bottleneck.

Evidence quality: primary docs.

Lesson for The Brain: definitions are records with an owner, a reviewer set and a status; machine-proposed definitions always need human acceptance before they count. This matches D-019 for rules and should extend to definitions in a shared brain.

### 8. dbt Semantic Layer and ADR practice: GitOps for meaning and decisions

dbt Semantic Layer (MetricFlow repo 1,952 stars, Apache-2.0, verified gh):

- Metrics are defined in the modeling layer and served to every downstream tool; "If a metric definition changes in dbt, it's refreshed everywhere it's invoked" (verified).
- AI clients reach governed metrics through the dbt MCP server instead of "guessing at raw tables" (verified).
- That metric YAML lives in version control and goes through code review is standard dbt practice (claim; the page read does not say so).

Architecture decision records (AWS prescriptive guidance):

- States Proposed, Accepted, Rejected, Superseded. Accepted ADRs are immutable; a change needs a new ADR that supersedes the old one (verified).
- Every ADR has an owner who maintains it; rejected ADRs record the reason "to prevent future discussions on the same topic" (verified).
- Reviewers cite ADRs during code review to catch violations (verified).

How shared meaning is governed: one canonical definition in a reviewed repository; consumers never redefine.

Permissions into derived content: dbt says the Semantic Layer has access permissions but gives no detail on the page read (verified vagueness).

Stale and conflicting knowledge: supersession, never silent edit. A changed definition propagates to every consumer, which is exactly the behaviour The Brain wants for definitions and also the risk: one bad merge changes every answer.

What breaks at scale: review queues, and authors bypassing the layer with local definitions.

Evidence quality: primary docs.

Lesson for The Brain: The Brain already has supersession and immutable accepted records. The organisational addition is an owner per accepted decision or definition, and a recorded rejection reason.

### 9. Knowledge-Centered Service and Wikipedia: graded write authority and confidence-gated audience

KCS v6 (Consortium for Service Innovation):

- Article states: WIP (no resolution), Not Validated (complete but "we are not confident"), Validated ("complete and reusable, and we are confident in it"), Archived (logically deleted, restorable) (verified).
- Audience is separate from confidence: Internal versus External. Organisations write rules such as "only Validated articles … can be visible to Partners and Customers" (verified).
- "Reuse is review": people who use an article improve it; those not yet licensed as Publishers flag it and mark it Not Validated (verified).
- KCS Candidates can only create and modify Not Validated articles, reviewed by a Coach; Contributors and Publishers can validate (claim, newer guide and vendor docs via search extract; the older v6 text differs slightly).

Wikipedia protection policy:

- Wikipedia "aims to have as many pages open for public editing as possible"; pre-emptive protection is "contrary to the open nature of Wikipedia" (verified).
- Levels escalate with demonstrated trust: pending changes (edits held for review), semi-protection (autoconfirmed: 10 edits, 4 days), extended confirmed (500 edits, 30 days), template protection, full protection (administrators only) (verified).
- Handling conflicting knowledge by describing disputes with attribution (the neutral point of view policy) is Wikipedia's other core mechanism (claim, not re-opened).

What breaks at scale: KCS fails when licensing becomes ceremony and nobody flags; Wikipedia relies on a large volunteer base to revert vandalism quickly, which a small organisation does not have (claim).

Evidence quality: primary for both.

Lesson for The Brain: authority should be graded by role and track record per namespace, with "propose" and "flag" always available. Confidence (draft, needs_review, accepted) should gate the audience a record can reach, not only how it is labelled.

### 10. The 2026 open-source "company brain" wave: gbrain, supermemory company-brain, PipesHub, Cognee

gbrain (`garrytan/gbrain`, 34,523 stars, MIT, pushed 19 Dec 2026, verified gh):

- Markdown in Git plus a database of pages, chunks and embeddings; per source, Git can be declared canonical (verified, architecture doc).
- Remote callers are confined fail-closed by source grants, `private`/`world` fact visibility, per-token allow-lists and write-side slug fences; "a write op added later is denied until it is fenced and allow-listed" (verified).
- Derived content: "an extracted atom or synthesized concept with no `visibility` is private, an atom whose origin page is private is hidden, and so is a synthesized concept built from a private atom … even after a rename moved that origin" (verified).
- Existence leaks: "Backlink-count ranking applies the caller's read policy to the result page, each contributing referrer, and any independent edge-origin page before counting" (verified).
- Identity of a page is `(source_id, slug)`; entities in different sources are kept apart unless explicitly linked (verified).
- The README reports its own benchmarks: 0/120 restricted-canary exposures with role-scoped permissions; a "standing-question refresh" raising contradiction recall from 0/60 to 60/60 while cutting false flags on unrelated edits from 75% to 0/120; and +9.6 to +10 percentage points on questions over conflicting long documents (claim; self-reported evaluations). These are the most direct conflict-handling results found in this research.
- Practitioner debate on X: a user notes single-machine memory is "purely a single player thing" and a company version must "go multiplayer"; another argues Obsidian folders lack RBAC, SSO and identity-aware MCP, so "50k individual brains" are not a shared company brain (claim, X posts, December 2026).

Supermemory company-brain (`supermemoryai/company-brain`, 1,176 stars, pushed 16 Dec 2026, verified gh):

- Memory is "a permissions graph" written to "the narrowest room a conversation happened in": employee memory, per-private-channel memory and one public memory (verified).
- Reading depends on where the answer will be shown: a public channel reads only public memory; a DM reads everything the asker can see (verified). This is participant-aware access in practice.
- Org-shared tool connections are read-only for everyone; writes only through a personal connection "never a shared service account". Temporary "leases" of a teammate's access need that person's explicit approval and last 10 minutes (verified).

PipesHub (`pipeshub-ai/pipeshub-ai`, 4,214 stars, licence not machine-detected, verified gh):

- Claims permissions are "checked against the source system's permissions for the requesting user, on every tool call", contrasting this with indexes that "approximate" permissions at index time (verified as the README's claim; behaviour not tested).

Cognee "Company Brain" page: "Permissions come along with the data"; agents over MCP share memory "with the same permissions"; no mechanism for derived entities is described (verified as marketing; mechanism unverified). Cognee's ACL model is discussed in [systems-landscape.md](../systems-landscape.md).

"Brain" (September 2026 launch): per-agent keys and mandates, human approval for consequential actions, a tamper-evident access ledger (claim; syndicated press release only).

How shared meaning is governed: barely. None of these define vocabulary governance beyond "the agent curates". One practitioner frames the requirement as "ingestion, curation, permissions, active contradiction resolution and a human to ask" (claim, X post, December 2026).

What breaks at scale: identity mapping across tools, freshness of mirrored permissions, and contradiction handling when memory is written automatically from conversations.

Evidence quality: mixed. gbrain and supermemory docs are specific and checkable; benchmark figures are self-reported.

Lesson for The Brain: gbrain is the closest existing analogue to The Brain's architecture (Markdown in Git, derived index, MCP). Its derived-visibility rule and its fenced write list are directly reusable designs.

## Older enterprise knowledge graphs and knowledge-management frameworks

These inform the long view but contain little on permissions:

- **LinkedIn** (2016): entity graph of members, jobs, titles, skills and companies, continuously changing; built for ML features (claim, search extract of engineering blog).
- **Airbnb**: a taxonomy as shared vocabulary for inventory (2018); a graph with storage, query API and a "storage mutator" for pipeline writes (2019); backed by a relational database; a unified graph platform from 2024 (claim, search extracts; Medium returned 403).
- **Uber**: only a slide deck with lessons such as fitting tooling to existing infrastructure (claim).
- **Industry-scale knowledge graphs** (Noy et al., 2019, Microsoft, Google, Facebook, eBay, IBM): widely cited for lessons on entity disambiguation, schema evolution and provenance (claim; paper returned 403).
- **Google Knowledge Vault** (KDD 2014): 1.6 billion triples, 271 million with confidence of 0.9 or higher, using calibrated probabilities from fused extractors and priors (claim, search extract quoting the paper; PDF not opened). Relevant as a precedent for storing confidence per extracted fact, which supports the user's wish to escalate only uncertain items.
- **Nonaka's SECI model** (1994 article, 1995 book): socialisation, externalisation, combination, internalisation; later extended with "ba" (shared space) (claim, secondary sources only; empirical support is contested, per Gourlay). For The Brain, ingestion is externalisation and synthesis is combination; internalisation (people actually learning) is outside what the system can observe, consistent with D-011.
- **Communities of practice** (Wenger): knowledge stewardship rests with practitioner groups rather than a central team (claim, background knowledge). This supports group ownership of namespaces.

## Long-tail catalogue

Access control and authorization:

- OpenFGA: https://github.com/openfga/openfga (6,294 stars, Apache-2.0); RAG guide https://openfga.dev/docs/use-cases/rag-authorization
- SpiceDB: https://github.com/authzed/spicedb (7,287 stars, Apache-2.0); consistency https://authzed.com/docs/reference/api-consistency
- Auth0 "Authorization for RAG": https://auth0.com/ai/docs/intro/authorization-for-rag
- SpiceDB RAG test demo: https://github.com/sohanmaheshwar/spicedb-testcontainer-rag (2 stars)
- Permission-aware RAG reference repos (small, unvetted): https://github.com/ranajahanzaib/multi-tenant-rag (PostgreSQL row-level security), https://github.com/humorless/levinrag
- Microsoft Graph connector ACL (grant and deny entries, user, group, everyone, everyoneExceptGuests, externalGroup): https://learn.microsoft.com/en-us/graph/api/resources/externalconnectors-acl

Enterprise search and company brains:

- PipesHub: https://github.com/pipeshub-ai/pipeshub-ai (4,214 stars)
- gbrain: https://github.com/garrytan/gbrain (34,523 stars, MIT)
- supermemory company-brain: https://github.com/supermemoryai/company-brain (1,176 stars)
- Agno Scout "Open Source Company Brain": https://github.com/agno-agi/scout (761 stars, last push July 2026)
- Kombo company-brain template (syncs tools into a private Git repo as Markdown; refuses to run on public repos): https://github.com/kombohq/company-brain (31 stars)
- Sylph: https://github.com/getnao/sylph (229 stars)
- Open Ankole: https://github.com/AgentBull/open-ankole (235 stars)
- AnythingMCP gateway: https://github.com/HelpCode-ai/anythingmcp (886 stars)
- Onyx: https://github.com/onyx-dot-app/onyx (33,859 stars; see systems-landscape.md)
- Cognee: https://github.com/topoteretes/cognee (34,079 stars, Apache-2.0); Company Brain page https://www.cognee.ai/company-brain
- Graphiti temporal knowledge graph: https://github.com/getzep/graphiti (33,677 stars, Apache-2.0)
- Letta: https://github.com/letta-ai/letta (25,772 stars, Apache-2.0)

Catalogs, glossaries and semantic layers:

- OntoBricks: https://github.com/databrickslabs/ontobricks (667 stars)
- Ontos: https://github.com/databrickslabs/ontos (242 stars)
- Unity Catalog OSS: https://github.com/unitycatalog/unitycatalog (4,151 stars, Apache-2.0)
- DataHub: https://github.com/datahub-project/datahub (13,138 stars)
- OpenMetadata: https://github.com/open-metadata/OpenMetadata (16,116 stars)
- MetricFlow: https://github.com/dbt-labs/metricflow (1,952 stars)
- Cube: https://github.com/cube-js/cube (21,551 stars)
- Open Data Contract Standard used by Ontos: https://github.com/bitol-io/open-data-contract-standard
- Small Databricks ontology experiments (0 to 4 stars): https://github.com/zhuzp98/lark-databricks-genie-bot, https://github.com/epeyman/retail-ontology-databricks

Research:

- Participant-aware access control position paper: https://arxiv.org/abs/2509.14608
- Knowledge access control for LLMs survey (December 2026): https://arxiv.org/abs/2612.15133
- RAG protection survey by measured endpoint: https://arxiv.org/pdf/2610.30193 (claim from search extract: residual leakage when permissions are inferred from natural language; suppressing an answer is not preventing disclosure)
- Secure RAG review: https://arxiv.org/pdf/2603.21654

## Implications for The Brain's design now

Everything in this section is a proposal. The guiding principle: every field below has a trivial value in personal mode, so adding it now costs little, while adding it after live data exists means back-filling provenance that may no longer be knowable.

### Gap analysis against the current code

- `brain/schema.py` records carry `scope`, `status`, `attribution`, `evidence`, `relations`, `rationale`. There is no owner, access, sensitivity, steward or principal field.
- `scope` is semantic applicability ("use 'unspecified' if the source gives none"). It is not access control. Do not overload it; use a distinct name such as `access`.
- `brain/service.py` attributes changes to `actor = {kind: agent|user, name}` and writes a `Brain-Actor` commit trailer. "User" currently means "the one user"; there is no stable principal ID and no "agent acting on behalf of user X".
- `brain/approval.py` fingerprints approvals with `by` as a free string. Approval invalidation already exists for content, cited passage and superseded source changes; access changes are not a trigger.
- `brain/store.py` has a single `authority.writer_id` and generation. This matches D-022 (controlled handoff) for one person; it is not a model for several writers.
- `rule.agreement.authority` and `agreement.participants` already exist. They are the precedent for owner and steward fields on other kinds.

### Fields to add, with personal-mode defaults

Principals:

- A principal ID format usable everywhere, for example `user:<id>`, `group:<id>`, `agent:<id>`, `service:<id>`. Personal mode: one `user:` principal and the agents already in use.
- Actor on every change: `{principal, kind, on_behalf_of}`. An agent change carries `on_behalf_of: user:<id>`. This is the supermemory and Rovo rule: an agent never has more access than the person it acts for, and writes are attributable to a real person.
- Approvals record a principal ID in `by`, not a display name.

On sources (source manifest, not only records):

- `owner`: principal. Default: the user.
- `access`: AND-of-ORs principal sets, as in Atlassian Teamwork Graph, plus a `level` such as `private`, `group`, `organisation`. Default: `private` with the owner only.
- `sensitivity`: an ordered label (for example `public < internal < confidential < restricted`). Default: `internal` or `confidential`, chosen once by the user.
- For connector sources: `origin_acl` (the mirrored source permissions as received), `acl_source`, `acl_synced_at`. Personal mode: absent for files the user supplied.
- `rights`: whether derivation is allowed (the EXTRACT distinction). Default: allowed. This lets a future source be "discoverable and linkable but not summarisable".

On derived records (claims, definitions, arguments, estimates, rules, articles, and any index or embedding built from them):

- `effective_access`: computed, never hand-set. Rule: the intersection of the access of every contributing input, and the maximum sensitivity among them. In the code's own vocabulary the inputs are: `evidence` passages (their sources), targets of `schema.BASIS_RELATIONS` (`depends_on`, `assumes`, `uses_definition`), argument `premises` and `conclusion`, estimate `requirement`, rule `agreement.evidence`, and the record and passage citations an article makes (`CITE_RE`). Non-basis relations such as `related`, `supports` and `contradicts` do not restrict the record; they fall under the metadata rule below and are hidden from readers who cannot see their target. This is Palantir's lineage propagation, Copilot's highest-priority inheritance and gbrain's derived-private rule expressed as one function.
- `access_basis`: a hash of the contributing sources with their ACL versions. When any input's ACL changes, the hash no longer matches and the record is recomputed or hidden. This extends the existing approval-invalidation mechanism in `approval.py` to access.
- `access_override`: an optional, separately audited widening ("publish this synthesis to the team") with the principal who authorised it and the reason. Only principals with an explicit "expand access" right can set it, as with Palantir markings. Without this, intersection makes many useful organisational syntheses visible to nobody.
- `owner` or `steward` on accepted records, decisions and definitions: who is accountable for keeping it current. Default: the user.

On namespaces (projects, folders or working sets from D-009):

- `owners` and `reviewers` per namespace, and a write policy: `owner_only`, `propose`, or `open`. Personal mode: one owner, `open`. This is DataHub's subtree authority and Wikipedia's graded protection in a single field.

### Rules the service must enforce (single enforcement boundary, R-09)

- **Filter before the model sees it.** Retrieval filters by the reader's access before content enters any prompt; "only use docs this user can see" in a system prompt is not access control (practitioner consensus, claim; consistent with OpenFGA guidance).
- **Check every audience.** When output will be shown to several people (a shared channel, a team page, an exported workbook), the allowed content is the intersection of their access, as in the participant-aware position paper and supermemory's channel rule.
- **Fail closed on stale permission data.** If a connector's `acl_synced_at` is older than its freshness window, hide that source's records, as Rovo does.
- **Apply the reader's policy to metadata.** IDs, counts, backlink rankings, "related records", search facets and "N sources hidden" messages are computed over visible records only, as gbrain does for backlink counts.
- **Treat indexes and caches as derived records.** Embeddings, full-text indexes, generated workbooks and HTML pages carry the effective access of what they were built from; cached answers are keyed by the access set that produced them.
- **Revocation reaches derived content.** On an access change, recompute `effective_access` for every record whose `access_basis` includes the source, and re-render or withdraw generated artefacts. This is I-04's "access changes … without serving withdrawn knowledge".
- **Order ACL changes before content changes.** A record written after a revocation is checked against the new ACL (the new-enemy rule). In a Git-backed store this means the ACL version used is recorded in the commit that publishes the record.
- **Machine-proposed shared meaning stays draft until a person accepts it.** Already true for rules (D-019) and statuses (`USER_STATUSES`); extend to definitions and ontology terms in shared namespaces, with OpenMetadata's escalation order (reviewers, then owner, then administrator).

### Multi-writer authority

- Keep D-022's single authoritative writer per store for now. For an organisation, the authority unit should become the namespace, not the whole store: each namespace has owners, and the governed writer checks namespace write policy atomically with publication.
- Contributions outside one's namespace arrive as proposals, not edits (DataHub "Propose", Palantir proposals, Wikipedia pending changes).
- Accepted records stay immutable and are replaced by supersession with an owner and a recorded rejection reason (ADR practice). The Brain already supersedes; the additions are the owner and the rejection reason.
- Confidence gates audience: a `draft` or `needs_review` record can be visible to its namespace but not promoted to organisation-wide visibility until accepted (KCS rule).

### What to defer to M8

- A real authorization engine (OpenFGA or SpiceDB), group sync from an identity provider, connector permission mirroring, information barriers, and reviewer queues. The fields above keep these as additions rather than migrations.
- Ontology induction by models (the user's wider interest) belongs in a separate blueprint. The governance evidence here is consistent across sources: OntoBricks generates ontologies with an LLM but appends only after human review and keeps locked entities stable; OpenMetadata keeps AI-proposed terms in Draft until a person approves. Machine-proposed shared meaning needs human acceptance in shared namespaces.

### Open questions for the user

- Should the personal default sensitivity be `internal` or `confidential`? It determines what can later be shared without review.
- When a synthesis cites both a private personal note and a team source, should the organisational version hide the synthesis (strict intersection) or show a redacted version that drops the private evidence? The second is more useful and harder to make leak-free.
- Is an "expand access" override acceptable for the user alone in personal mode, or should even personal-to-team publication require a second check?

## Sources

All accessed 19 December 2026.

Primary documentation and papers (opened):

- Microsoft, Semantic indexing for Microsoft Copilot: https://learn.microsoft.com/en-us/microsoftsearch/semantic-index-for-copilot
- Microsoft, Considerations for Purview with Microsoft 365 Copilot and Channel Agent: https://learn.microsoft.com/en-us/purview/ai-m365-copilot-considerations
- Microsoft, DSPM for AI considerations: https://learn.microsoft.com/en-us/purview/dspm-for-ai-considerations
- Google, Zanzibar abstract: https://research.google/pubs/zanzibar-googles-consistent-global-authorization-system/
- Authzed, New enemies: https://authzed.com/blog/new-enemies
- OpenFGA, RAG authorization: https://openfga.dev/docs/use-cases/rag-authorization
- Glean, Knowledge Graph: https://docs.glean.com/security/knowledge-graph
- Glean, Connector key terms: https://docs.glean.com/connectors/key-terms
- Atlassian, How Teamwork Graph connector permissions are kept in sync: https://support.atlassian.com/organization-administration/docs/how-connector-permissions-are-kept-in-sync/
- Atlassian, Teamwork Graph permissions: https://developer.atlassian.com/platform/teamwork-graph/permissions/
- Palantir, Managing object security: https://www.palantir.com/docs/foundry/object-permissioning/managing-object-security/
- Palantir, Markings: https://www.palantir.com/docs/foundry/security/markings/
- Databricks, Unity Catalog ABAC: https://docs.databricks.com/aws/en/data-governance/unity-catalog/abac/
- Databricks, Manage privileges: https://docs.databricks.com/aws/en/data-governance/unity-catalog/manage-privileges/
- Databricks Labs, Ontos README, user guide and ontology generator source: https://github.com/databrickslabs/ontos
- Databricks Labs, OntoBricks README: https://github.com/databrickslabs/ontobricks
- DataHub, Business glossary: https://docs.datahub.com/docs/glossary/business-glossary
- OpenMetadata, Glossary approval workflow: https://docs.open-metadata.org/latest/how-to-guides/data-governance/glossary/approval
- dbt, Semantic Layer: https://docs.getdbt.com/docs/use-dbt-semantic-layer/dbt-sl
- AWS, ADR process: https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/adr-process.html
- Consortium for Service Innovation, KCS v6 article state: https://library.serviceinnovation.org/KCS/KCS_v6/KCS_v6_Practices_Guide/030/040/010/030
- Wikipedia, Protection policy: https://en.wikipedia.org/wiki/Wikipedia:Protection_policy
- gbrain, Brains and sources architecture: https://github.com/garrytan/gbrain/blob/master/docs/architecture/brains-and-sources.md
- supermemory company-brain, Permissions guide: https://github.com/supermemoryai/company-brain/blob/main/docs/guide/permissions.md
- PipesHub README: https://github.com/pipeshub-ai/pipeshub-ai
- Cognee, Company Brain: https://www.cognee.ai/company-brain
- arXiv 2509.14608, Enterprise AI Must Enforce Participant-Aware Access Control: https://arxiv.org/abs/2509.14608
- arXiv 2612.15133, Knowledge Access Control for Large Language Models: https://arxiv.org/abs/2612.15133

Secondary or not opened (claims):

- Microsoft, Graph connector ACL resource (fetch returned 404; content from search extract): https://learn.microsoft.com/en-us/graph/api/resources/externalconnectors-acl
- OpenFGA, Search with permissions (search extract): https://openfga.dev/docs/interacting/search-with-permissions
- Palantir, Ontology proposals and branching (search extracts): https://palantir.com/docs/foundry/ontologies/review-ontology-proposals/ and https://palantir.com/docs/foundry/ontologies/branching-ontology/
- Atlassian Rovo and Teamwork Graph CLI pages (search extracts): https://support.atlassian.com/organization-administration/docs/configure-teamwork-graph-cli-permissions/
- KCS role definitions (search extract): https://library.serviceinnovation.org/KCS/Knowledge-Centered_Success_Practices_Guide/301-Evolve_Loop/Practice_5_Content_Health/Technique_5.2
- Knowledge Vault paper: https://research.google/pubs/knowledge-vault-a-web-scale-approach-to-probabilistic-knowledge-fusion/
- LinkedIn knowledge graph: https://engineering.linkedin.com/blog/2016/10/building-the-linkedin-knowledge-graph
- Airbnb knowledge graph posts: https://medium.com/airbnb-engineering/contextualizing-airbnb-by-building-knowledge-graph-b7077e268d5a and https://medium.com/airbnb-engineering/scaling-knowledge-access-and-retrieval-at-airbnb-665b6ba21e95 (403)
- Uber enterprise knowledge graph lessons: https://www.slideshare.net/joshsh/building-an-enterprise-knowledge-graph-uber-lessons-from-reality/
- Industry-scale knowledge graphs: https://queue.acm.org/detail.cfm?id=3332266 (403)
- SECI model: https://en.wikipedia.org/wiki/SECI_model_of_knowledge_dimensions
- Microsoft Learn module on Copilot label inheritance: https://learn.microsoft.com/en-us/training/modules/purview-ai-secure-copilot/sensitivity-labels-copilot
- Brain launch press release: https://finance.yahoo.com/technology/ai/articles/brain-launches-company-memory-makes-183300957.html
- X posts: https://x.com/pvergadia/status/2128517545393086651, https://x.com/VictorMolla14/status/2132517220073038156, https://x.com/kimblgn/status/2132495380063379867, https://x.com/gustavonline/status/2131031475751465459
