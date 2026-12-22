# Unity Catalog: map and review for The Brain

20 December 2026. Research and proposals only. Nothing here is an accepted decision; [docs/decisions.md](../decisions.md) stays the authority. Nothing was cloned, installed or run. Nothing was recorded in the Brain.

## How this review was done

- Repository read through the GitHub API on 20 December 2026: `unitycatalog/unitycatalog`, Apache-2.0, created 13 June 2024, last push 19 December 2026, about 4,300 stars, an LF AI and Data Foundation sandbox project. Latest release v0.8.0, 10 December 2026.
- Two branches read: `main` and `ontology` (last commit 16 December 2026).
- Read in full or in substance:
  - `README.md` and `roadmap.md` (the whole feature matrix)
  - `api/all.yaml`: every path, every schema name, the privilege, securable, principal, table and volume enumerations, and the fields of the main objects
  - `docs/server/auth.md` (authorisation sections), `docs/server/users-privileges.md`
  - `server/.../audit/AuditRecord.java`, the first 90 lines of `Auditor.java`
  - the server package layout under `server/src/main/java/io/unitycatalog/server/`
  - on `ontology`: `docs/usage/ontology.md`, `api/knowledge-vocabulary.ttl`, `api/Models/Page.md`, `Snippet.md`, `TagAssignment.md`, `SecurableTagAssignment.md`, the `TagsApi.md` operation list, the first 60 lines of `derive_ontology.py`, and the evaluation section of `examples/knowledge-demo/README.md`
- Read in part: `docs/usage/metric-views.md`, `docs/server/opensharing.md`, `docs/server/configuration.md`, `docs/server/deployment.md`, `docs/ai/usage.md` (opening sections).
- Not read: `spec/protocols/ManagedDeltaTablesSpec.md` (100 KB), `api/delta.yaml`, the Iceberg service, the Spark and Hadoop connectors, the UI, the Helm chart, the Java authoriser classes line by line, the RDF connector (82 KB) and its tests.
- The Brain side: the decision register (D-039, D-047, D-051, D-053, D-062, O-010, O-012), `brain/schema.py`, `brain/signing.py`, `brain/engine.py`, `brain/statements/`, the blueprint synthesis and the auto-ontology review.

## 1. What it really is

### Verified facts

**The object model** (`api/all.yaml`, main)

- A fixed three-level namespace under one metastore: `catalog.schema.object`.
- Objects in a schema:
  - **Tables**, of type MANAGED, EXTERNAL, VIEW, MATERIALIZED_VIEW, STREAMING_TABLE or METRIC_VIEW, in formats DELTA, ICEBERG, PARQUET, CSV, JSON, AVRO, ORC, TEXT. Columns carry name, type, position, nullability and a comment.
  - **Volumes**, MANAGED or EXTERNAL: governed folders of files.
  - **Functions**: SQL or Python routines with typed parameters and declared dependencies.
  - **Registered models** with numbered **model versions** (PENDING_REGISTRATION, READY, FAILED_REGISTRATION).
- Around them: storage **credentials**, **external locations**, **staging tables**, Delta commits, and (through embedded OpenSharing) **shares** and **recipients**.
- Every object has an immutable ID, a `full_name`, `owner`, `comment`, free `properties`, and `created_at`, `created_by`, `updated_at`, `updated_by`. Names can change; IDs do not.
- Managed means the catalogue owns the storage location and lifecycle; external means the bytes stay where they are and the catalogue only governs access.

**Governance: access control** (`api/all.yaml`, `docs/server/auth.md`)

- Securable types: metastore, catalog, schema, table, function, volume, registered_model, external_location, credential, share, recipient.
- 28 privileges. The pattern:
  - usage gates on containers (`USE CATALOG`, `USE SCHEMA`), required to touch anything inside
  - creation rights per container (`CREATE SCHEMA`, `CREATE TABLE`, and so on)
  - data rights (`SELECT`, `MODIFY`, `EXECUTE`, `READ VOLUME`, `WRITE VOLUME`)
  - `BROWSE`: discover that an object exists and see its discovery fields, with `browse_only=true`, without any data access
  - `READ METADATA`: full metadata and grants, no data
  - `MANAGE`: change grants, metadata, ownership, and delete
  - ownership, checked as an `OWNER` alternative on every rule
- A table says which privilege may be granted on which object type, and the server rejects a grant on the wrong type. Grants on a catalog or schema apply to matching children.
- Principals are USER and GROUP in the API, but "Grants to groups are not supported yet" (`users-privileges.md`). Group management is planned for 0.9.
- Authentication is delegated to an outside identity provider (OIDC, token exchange); users also live in a local database, provisioned by SCIM.
- Authorisation is pluggable: Casbin by default, with grants in a `casbin_rule` table; Open Policy Agent as an alternative; an allow-all authoriser when authorisation is off. For OPA the server sends one request per privilege: the principal, the privilege and the resource with its chain of parents.
- List calls filter out items the caller may not see; unexpected errors fail the whole request.
- Table data is reached through short-lived storage credentials that the server issues after checking `USE CATALOG`, `USE SCHEMA` and `SELECT`.
- Stated limits: with several server instances, a grant or revoke is seen by the others only on a polling interval, and "the poll interval is not a guaranteed revocation deadline".

**Governance: audit, tags, lineage**

- **Audit** exists but is narrow. A record has a time, an action (ISSUE_CREDENTIAL, GRANT, REVOKE, CLEAR_RESOURCE_GRANTS, CLEAR_PRINCIPAL_GRANTS, QUEUE_CLEANUP), a user, a request ID, a purpose, a location and an access level, and holds no secrets. Sinks are pluggable; the shipped one writes a log file. It is off by default, and a failing sink never fails the caller. (`AuditRecord.java`, `Auditor.java`, `configuration.md`). Full auditing is on the roadmap for after 1.0.
- **Tags** are not in the main branch's API. The roadmap plans object tags for 0.9. The `ontology` branch has a Tags API: key and optional value, set on catalogs, schemas, tables and functions.
- **Lineage** has no API on either branch. The only lineage data is the declared dependencies of views and functions on tables and functions. "Lineage integration with OpenLineage" is planned for 0.9.
- Planned, not present: row filters and column masks (1.0), tenant isolation (1.0), RBAC and ABAC (after 1.0).

**APIs and server**

- A REST API under `/api/2.1/unity-catalog`, specified in OpenAPI, plus an Iceberg REST catalogue, Delta commit APIs, SCIM and the OpenSharing provider API. (`api/`, `server/.../service/`)
- A Java server (JDK 17 or later), using Armeria and Hibernate, with repositories and DAOs per object type. Database: embedded H2 by default, PostgreSQL 14 to 18 or MySQL for real deployments. (`server/.../persist/`, `deployment.md`)
- A CLI (`bin/uc`), Java and Python clients, two web UIs, a Helm chart, metrics, and schema upgrade tooling.

**Integrations**

- Engines: Spark, DuckDB, Trino, Daft, StarRocks, Kuzu, PuppyGraph, Spice AI, XTable, OLake. (`docs/integrations/`)
- AI: catalogue functions exposed as tools for Anthropic, OpenAI, Gemini, LangChain, LlamaIndex, CrewAI, AutoGen and LiteLLM. (`docs/ai/integrations/`)
- MLflow for models; OpenSharing for sharing tables with outside recipients.

**Semantic layers and Ossie**

- **Metric views** are the semantic layer on main: a view defined in YAML with dimensions and named measures, queried with `measure(...)`, needing Spark 4.2 or later. (`docs/usage/metric-views.md`)
- **Apache Ossie** appears only as a plan. The README says Turtle and OWL export work today and "Apache Ossie and OKF planned". No Ossie code was found in either tree.

**Unity Ontology** (`ontology` branch, a prototype, "coming in Unity Catalog 1.0" per the README; the roadmap matrix places it after 1.0)

- **Domains:** business areas, flat, each with a tag key. An asset belongs to a domain by carrying that tag, so one table can sit in several domains.
- **Pages:** the curated layer. A title, description, Markdown body, synonyms, owners, and a state of DRAFT or PUBLISHED. Typed pages are CLASS, PROPERTY (with a datatype, the class it applies to, and an optional mapping to a table column) or RELATIONSHIP (origin, destination, cardinality, and extra axioms stored as text).
- **Snippets:** the learned layer. Small items synced from a wiki, a glossary or a Markdown folder by Python connectors. Nobody edits a snippet; each sync replaces what its source sent before. Each has an external ID, a source, and a content hash over canonical JSON (RFC 8785).
- **A sync safety rule:** if one sync would remove more than 10 of a source's snippets and more than 75% of them, the server refuses.
- **Promotion:** an admin turns a snippet into a draft page; a curator publishes it. Automatic promotion is planned.
- **Access:** a page's visibility depends on its domain and state. Each link on a page is filtered for the reader: a link to a table the reader cannot read is hidden, but the page stays visible. A snippet shows in search only to a caller who can read every table it links.
- **MCP:** one endpoint with five tools: search, get asset info, list domains, create a draft page, submit feedback. Agents can draft; they can never publish.
- **Import and export:** RDF and OWL in (Turtle, N-Triples, RDF/XML, JSON-LD), Turtle out, with its own small vocabulary (`api/knowledge-vocabulary.ttl`).
- **Derivation:** `derive_ontology.py` builds typed pages "from catalog tables and column naming conventions", in code, with no model.
- **Evaluation:** the demo compares an agent with and without the ontology on eight SQL questions, with `claude-cli` as the default backend.

### Claims this review could not check

- Anything about the managed Databricks product; only the open-source code was read.
- That the listed supporters use it in production.
- How well the catalogue-managed commit protocol works; its specification was not read.

### Inferences

- The open-source catalogue is a governance layer for **data assets**, not for knowledge. Its unit is a table, file folder, function or model. It has no notion of evidence, a claim, supersession or review beyond draft and published.
- On lineage and audit of changes the Brain is ahead: passage-level evidence, `derived_from` links, a change record per write and signed approvals. On access control the Brain has nothing built, and Unity Catalog has years of worked detail.
- Unity Ontology is Databricks arriving at the Brain's territory from the data side: a learned layer and a curated layer, promotion between them, agents that may only draft. It confirms the Brain's design and is far shallower on evidence.
- This is very probably the "Databricks project" of `qst-databricks-project-identity`; the main README now links it. The user should still confirm.

## 2. The map against the Brain

### Spaces and nesting versus catalog and schema

- Unity Catalog has exactly three levels. The Brain's spaces nest to any depth (D-039) and are records with a `space` field on entries.
- What matches: a container that owns things, has an owner, and passes grants down to its children.
- What does not: depth, and cross-cutting grouping. Unity Catalog adds grouping across the tree with tags and tag-backed domains. That is the same move as the Brain's subjects, which "do not own registers but connect spaces".
- **Adopt as design:**
  - an immutable ID plus a human `full_name` path on spaces and records. This answers `qst-record-id-style` with "both", the way Unity Catalog does.
  - `owner`, `created_by`, `updated_by` on every object.
  - subjects implemented as tags with a key, so one record can belong to several.
- **Do not adopt:** the fixed depth. When a team's Brain talks to a Unity Catalog, map organisation to metastore, a top space to catalog, its sub-spaces to schemas, and deeper levels to tags.

### Access scopes

- The Brain today: no access fields (`qst-access-fields-now` is open), one user, quorum per space in `brain/signing.py`.
- **Adopt as design, now:**
  - the vocabulary: securable, principal, privilege, grant, owner.
  - the privilege pattern, cut down to the Brain's objects: usage on a space, read, propose, approve, manage, and browse.
  - `BROWSE` as a first-class idea: a person may learn that something exists without reading it. The Brain needs this for search results that touch restricted material.
  - a table of which privilege is valid on which securable, checked by the validator, as Unity Catalog does even with authorisation off.
  - grants inherit down the space tree; usage on the parents is required.
  - one authoriser interface with the OPA input shape (principal, privilege, resource with its parents). It answers part of `qst-mcp-access-identity` and gives M8's "authorisation engine" a seam that can be local code first and a policy engine later.
- **Keep the Brain's stricter rule.** Unity Ontology hides a link to a table the reader cannot read but still shows the page. A page body written from that table can leak it. The Brain's rule (derived content is never more visible than its most restricted input) is stronger and should stay; link filtering is an extra, for citations.
- **A lesson for M8's exit evidence:** Unity Catalog admits its revocation is only as fast as a polling interval, with no deadline. "Access revocation" in M8 needs a measured upper bound.

### Lineage versus evidence and `derived_from`

- Unity Catalog: object-level dependencies for views and functions; OpenLineage planned.
- The Brain: every record cites passages; statements cite passages and quotes; `derived_from` and the basis relations give record-level lineage; the engine keeps reverse edges.
- **Nothing to adopt in design.** The Brain is finer-grained.
- **Integrate later (M8):** emit OpenLineage events for the Brain's own runs (intake, extraction, statement runs, generated artefacts), so a team's lineage tool sees where Brain content came from. Adopt the property-to-column mapping (`mapsTo`, `mapsToColumn`) as the shape of D-062's table mappings.

### Audit

- Unity Catalog audits credential issue, grants and revokes, to a pluggable sink that holds no secrets.
- The Brain audits every write (change records, receipts, signed approvals) and no reads.
- **Adopt at M8:** an access audit record of the same shape (time, actor, action, object, purpose, request ID), for reads of restricted and sealed material and for every key unlock, to a pluggable sink.

### The team pilot (M8) and organisation use

- A team that already runs Unity Catalog has its tables, columns, tags and permissions there. The Brain's semantic layer over team databases (D-062) should read that catalogue instead of crawling databases itself, and should ask the catalogue whether the caller may read each table before showing anything derived from it.
- The Brain's accepted concepts and definitions can be published into Unity Ontology as pages, and its derived statements as snippets, through the Python connector framework on the `ontology` branch (`ai/knowledge/connectors/template.py`). A Brain connector contributed upstream would suit a project meant to be open-source research.
- In the other direction, Unity Ontology's pages and snippets are sources for the Brain, taken in as drafts through the governed writer.
- Groups, row filters, column masks and full auditing are not in the open-source catalogue yet. A team pilot cannot lean on them.

### The Postgres engine (D-053)

- Unity Catalog supports PostgreSQL 14 to 18 as its metadata store; the Brain's engine is Postgres 18 on its own port as a disposable cache. They would be separate databases and do not conflict.
- **Adopt as design:** grants in a table the engine can join against, so the derived search index filters by permission in SQL instead of after the fact; the grant index they recommend; owner and grant saved in one transaction.
- The Brain's "one schema per store" is already the shape tenant isolation will need.

### Canonical storage at team scale (O-012)

- Unity Catalog's answer to the same problem: metadata in a transactional database, bytes in object storage, and the catalogue as the single coordinator of commits for managed tables (the roadmap line "managed Delta tables with catalog-managed commits"; the specification itself was not read).
- That is the Brain's governed writer, at scale: one authority that accepts a commit against an expected version.
- It also gives the vocabulary for originals: a **managed** source is a copy the Brain owns; an **external** source stays in the team's system and the Brain holds a reference and a hash. Automatic feeds (D-063) will need both.
- **Input to O-012, not a decision:** the evidence here favours the third option for a team (a hash-chained event log in Postgres behind the same governed writer, originals in an object store), with Git kept as an export and audit mirror. For the personal Brain, Git stays right.

### Auto-ontology as an add-on for team databases

- D-062 says the Brain owns its semantic layer. Unity Catalog supplies the two target shapes for it:
  - **metric views** for metrics with their SQL: named measures and dimensions in YAML.
  - **typed pages** for concepts: class, property with a column mapping, relationship with a cardinality.
- Both Unity Ontology and Auto Ontology point at Apache Ossie for interchange (planned in the first, a lossy converter in the second, per the auto-ontology review). An Ossie and Turtle export of the Brain's concept layer therefore reaches both.
- If the team's warehouse is governed by Unity Catalog, an Auto Ontology sidecar (the M8 step in the earlier review) inherits its permissions from the catalogue.
- Unity Ontology's own evaluation (the same agent with and without the ontology, on SQL questions) is a ready template for M4's "ontology usefulness evaluation".

## 3. Adopt, integrate, ignore

**Adopt as design (concepts, names, API shapes)**

- Securable, principal, privilege, grant, owner; usage gates; `BROWSE`; `MANAGE`; valid-grant table; inheritance down the tree.
- Immutable ID plus `full_name`; `created_by` and `updated_by`.
- Managed versus external, for sources and originals.
- The authoriser interface with the OPA input shape.
- The two-layer naming, learned and modelled, with promotion: it is the Brain's statements and records, and it is language a data team already knows.
- Content hashes over RFC 8785 canonical JSON, in place of the Brain's own `canonical()` in `brain/signing.py`, so signatures and hashes can be checked by other tools.
- The sync safety rule (refuse a sync that would remove more than a set count and share) for feeds and for statement re-runs.
- MCP tool shapes: a search that prefers the curated layer and says so, an asset-info tool, a draft-only create tool.
- Page fields for concepts: synonyms, class, property, relationship, cardinality, column mapping.
- The audit record shape and pluggable sink.

**Integrate with later**

- M4: Turtle and Ossie export of the concept layer, shaped to import as typed pages.
- M6: Unity Catalog's storage pattern as an input to O-012.
- M8: read a team's catalogue metadata and permissions for D-062; publish Brain knowledge to Unity Ontology through a connector; take its pages and snippets in as sources; emit OpenLineage events; align metric records with metric views.

**Ignore**

- Running the server for the personal Brain: a JVM service with nothing to govern.
- Delta, Iceberg and Hudi tables, credential vending for cloud storage, Spark and the engine connectors, the model registry, OpenSharing, Helm, the UI.
- Casbin as the Brain's policy store: its revocation timing is weaker than M8 needs.
- Storing Brain knowledge as Unity Ontology pages: no evidence, no supersession, two states only.

## 4. The most ambitious sound use, by milestone

- **M2 and M3 (now): an access model for the Brain, designed on this pattern.** Answer `qst-access-fields-now` with owner, access and sensitivity fields defaulting to private, a privilege list, a valid-grant table in the validator, and an authoriser seam that returns "allow" for the single user. Personal use sees no change; M8 extends instead of rewrites. Needs: a decision on the privilege list. Risk: designing permissions before a second user exists; mitigated by keeping it to names, fields and one interface.
- **M4: concept layer aligned to typed pages, with Turtle and Ossie export, and the with-and-without evaluation.** Needs: the statement layer and concept records. Risk: both Ossie and Unity Ontology are moving.
- **M6: decide O-012 with this map in hand.**
- **M8: the Brain as a first-class citizen of a team's catalogue,** both directions, with a published connector. Needs: Unity Ontology to ship, a team that runs Unity Catalog, and the team's decision on processors. Risk: the prototype's API will change before 1.0.

## 5. Recommendation, in grilling format

**Context.** The user asked for a proper map because Unity Catalog affects current and future design. It is the open standard a data team is most likely to already run. It is strong where the Brain has nothing (access control), weak where the Brain is strong (evidence, lineage, change audit), and its ontology prototype now overlaps the Brain's purpose.

**Option A. Note it and revisit at M8.** Change nothing now.

**Option B (recommended). Adopt the design now, integrate at the named milestones.** Take the access vocabulary and patterns into the Brain's schema design in M2 and M3; align the concept layer and exports in M4; use the storage pattern as input to O-012 at M6; build the two-way integration at M8. Do not run the server.

**Option C. Option B, plus run a local Unity Catalog now as a test bed.** Install the server, load the ontology demo, and try the connector early.

**Option D. Build the team Brain on Unity Catalog: knowledge as pages and snippets, the catalogue as the authorisation engine.**

**Why B.**
- A costs the most later: access fields and names are cheap to add before M3 brings in real material, and expensive to retrofit onto every record afterwards. The blueprint synthesis already said "access fields now".
- C is sound but early: the ontology branch is a prototype that changed days ago, and it is an install, which the user approves separately (D-050). Worth doing at the start of M8, or sooner if the user wants a look.
- D gives up what makes the Brain different. Pages cannot carry evidence, review status or supersession, and the open-source catalogue has no groups or row filters yet.
- B gets the benefit of a mature access model now, at the cost of design work only, and keeps every integration door open.

**Decisions B asks of the user**
- Confirm that Unity Ontology is the Databricks project seen (`qst-databricks-project-identity`).
- Approve access, owner and sensitivity fields now (`qst-access-fields-now`), with the vocabulary above.
- Record IDs: keep readable IDs and add an immutable ID, or the reverse (`qst-record-id-style`).

## 6. What to record in the Brain

One line each. Nothing was recorded by this review.

**Research note**
- Unity Catalog (Apache-2.0, v0.8.0, read 20 December 2026) is a three-level catalogue for tables, volumes, functions and models with mature access control, narrow audit and no lineage API; its `ontology` branch prototypes a learned and a curated knowledge layer served over MCP.

**Corrections to existing records**
- The blueprint synthesis dates Unity Ontology's open-sourcing to 16 December 2026; that is the date of the branch's last commit as read today. The first publication date was not checked.
- Lineage, tags and full auditing are roadmap items in the open-source catalogue, not shipped features on main.

**Questions**
- Which privileges does the Brain need, and on which securables?
- Does a restricted record appear in search as browse-only, or not at all?
- What is the upper bound on revocation delay the team pilot must meet?
- Should signing move to RFC 8785 canonical JSON before more approvals are signed?

**Proposed decisions (for the user)**
- Adopt Unity Catalog's access vocabulary and patterns as the Brain's access design (Option B).
- Subjects are implemented as keyed tags.
- Sources are managed or external.

**Roadmap candidates**
- Access fields, privilege list, valid-grant table and authoriser seam (M2 to M3).
- Concept records aligned to typed pages; Turtle and Ossie export (M4).
- Sync safety rule for feeds and statement re-runs (M3).
- Access audit records with a pluggable sink (M8).
- Unity Catalog connector, both directions, and OpenLineage events (M8).

**Lessons**
- Discovery and access are different privileges.
- Filtering links is not enough to protect derived content.
- A polling interval is not a revocation deadline.
- A catalogue that coordinates commits is a governed writer at scale.

**Risks**
- Unity Ontology's API is a prototype and will change before it ships.
- The open-source catalogue lacks groups, row filters and column masks today; a team pilot that assumes them will stall.
- Designing access before a second user exists can harden wrong assumptions.

**Dependency candidates**
- Unity Catalog and Unity Ontology (M8, candidate).
- Apache Ossie as an interchange format (M4, candidate; already noted in the auto-ontology review).
- OpenLineage (M8, candidate).

**Glossary**
- Securable, principal, privilege, grant, managed, external, browse, domain, page, snippet, metric view.

## Limits of this review

- The Java authoriser code, the managed-table commit specification, the Iceberg and Delta services and the RDF connector were not read; statements about them rest on documentation and file layout.
- The managed Databricks product was not examined.
- No Ossie code exists in the repository to assess; the relation is a stated plan.
- Versions, star counts and branch state were read on 20 December 2026 and will change.
