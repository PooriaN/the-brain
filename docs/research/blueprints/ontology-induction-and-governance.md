# Ontology induction and governance: blueprints for a self-evolving ontology

Research report, 19 December 2026. Status: research and proposal only. Nothing here is an accepted decision. The decision register still records that no ontology standard or autonomous knowledge-promotion policy is approved ([graphs-and-retrieval.md](../graphs-and-retrieval.md)).

Evidence labels used throughout:

- **Verified (code):** read in the repository source at the stated branch on 19 December 2026.
- **Documented:** stated in the project's own README, docs or PRD, not checked in code.
- **Claim:** from a paper abstract, vendor blog, secondary press or X post, not independently checked.
- **Metadata only:** repository existence, licence, stars and last push checked with `gh api`; mechanism not reviewed.

No software was installed or run.

## Summary

1. **The project the user remembers is most likely Unity Ontology**, formerly Genie Ontology, which Databricks announced as open source on 16 December 2026. The open code sits on the `ontology` branch of `unitycatalog/unitycatalog` (Apache-2.0, verified). Two Databricks Labs projects are close neighbours: **OntoBricks** (LLM ontology generation, 667 stars) and **Ontos** ("A Business Catalog for Unity Catalog"). Both Labs projects use the restrictive Databricks License, so The Brain can learn from their design but cannot reuse their code.
2. **Unity Ontology's open-source version does not induce an ontology with an LLM.** Its `derive_ontology.py` is deterministic: it uses table and column naming conventions (verified, no model calls). The blog says most knowledge "is learned automatically", but that describes the managed product (claim).
3. **Unity Ontology's governance model fits The Brain closely.** It keeps a learned "bronze" layer of uncurated snippets separate from a curated "gold" layer of pages. Agents can only create drafts, and a curator publishes. A sync that would remove more than 10 snippets and more than 75% of a source is refused (documented).
4. **OntoBricks is the clearest open blueprint for LLM ontology generation with a human in the loop.** It runs in three stages: detect candidate entities, have a human review them, then complete relations, attributes and axioms in a fixed order. Locked anchors are never renamed or removed, each run only appends, and any reference outside the agreed set is rejected rather than repaired (verified, code).
5. **Ontos has a concrete confidence-band design.** Deterministic scoring auto-accepts at 0.90 or above, treats 0.70 as the low-confidence line, and auto-rejects at 0.40 or below (verified, code). "Auto-accept" only pre-marks a suggestion, and a human still clicks Apply (documented, PRD). Ontos also versions concepts, with exactly one current row per IRI enforced by a database index (verified, migration code).
6. **Unconstrained induction works at web scale but drifts toward generic types.** AutoSchemaKG reports 92% semantic alignment with human-crafted schemas, with no manual intervention (claim, abstract). GraphRAG `--discover-entity-types` and EDC "extract, define, canonicalize" let the LLM name types first and canonicalise afterwards.
7. **The "extract, define, canonicalize" pattern is the most transferable induction mechanism.** The model extracts freely, writes a definition for each new type or relation, and then maps it to an existing schema item or proposes a new one (documented, EDC).
8. **Grounding beats generation for identifiers.** OntoGPT/SPIRES never lets the model invent ontology IDs. Anything it cannot ground gets an `AUTO:` prefix, so the only identifiers in the output are ones that exist (documented).
9. **The practical systems keep unmatched items instead of dropping them.** Cognee's default "annotate" mode keeps entities that match no ontology class with `ontology_valid = False` (documented). Graphiti keeps an extracted predicate as a plain edge name when no typed edge applies (documented). Neither writes new types back into the ontology automatically.
10. **Schema changes rarely migrate existing data in these tools.** Graphiti and Cognee both require re-ingestion to apply a new type to old data (documented). The Brain needs its own migration step, because its records are canonical and cited.
11. **Change has standard forms in mature communities.** KGCL expresses edits as statements such as `rename X from 'a' to 'b'` and supports both change requests and diffs (documented). Wikidata requires a proposal open for more than a week, consensus, and a different person to create the property (documented).
12. **Data catalogs converge on the same pattern: drafts, reviewers, a review queue.** OpenMetadata starts AI-proposed glossary terms as Draft, and only a person can approve them, even in glossaries without reviewers (documented). DataHub's versioned entities start each new version in Draft (documented).
13. **There is counterevidence that formal ontologies help agents.** arXiv 2610.37809 (December 2026) found that curated ontologies used as checkers flagged correct agent answers too. On real agent answers they were "only marginally more precise than random flags" (claim, abstract). A small third-party Unity Ontology test scored 3 of 8 with auto-derived structure alone, and 5 to 6 of 8 once hand-written rule pages were added (claim, single README).
14. **Proposed blueprint for The Brain:** keep `schema.py`'s record kinds and relation types as a fixed core. Add a separate, versioned layer of induced domain types and vocabulary. The LLM proposes changes as change requests, which follow the existing contract in [knowledge-contracts.md](../../knowledge-contracts.md). Review is routed by consequence (what accepted records a change touches, and whether it is a merge, rename or deprecation), not by the model's self-reported confidence.

## The Databricks finding, with verification

The user recalled an open-source GitHub project said to be from Databricks, named something like "Unity Catalog Ontologies". Three real projects match parts of that memory.

### Unity Ontology (closest match to the name)

- **What it is:** a "context layer for agents and people" built into Unity Catalog. It stores business meaning (terms, rules, entities and relationships) and serves it over MCP. It was announced on 16 December 2026 as the renamed and expanded Genie Ontology, which Databricks had announced in June 2026 (documented in the blog; the rename is confirmed by several X posts).
- **Where the code is:** the `ontology` branch of [unitycatalog/unitycatalog](https://github.com/unitycatalog/unitycatalog/tree/ontology). The latest commit was on 16 December 2026: "[Docs] Link the README's Unity Ontology entry to the prototype (#2594)" (verified via `gh api`). There is no standalone repository.
- **Licence:** Apache-2.0 on that branch (verified, the LICENSE file at `ref=ontology`).
- **Maintainer:** the Unity Catalog OSS project (LF AI and Data hosted, Databricks-led). The managed "Ontology Manager" is a separate, generally available Databricks product (claim, blog).
- **Maturity:** an initial prototype released three days before this report. The blog says the open-source version covers fewer features than the managed product.
- **Data model (documented, `docs/usage/ontology.md` on the branch):**
  - **Domains** are flat business areas, such as finance. A tag key decides which tables belong to a domain.
  - **Pages** are the curated "gold" layer: one authoritative definition with synonyms, owners and a Markdown body. A page is `DRAFT` or `PUBLISHED`. Typed pages are Class, Property (mapped to a column) and Relationship (with a cardinality).
  - **Snippets** are the learned "bronze" layer. Connectors (Markdown folder, CSV glossary, RDF) sync them in, nobody edits them, and each sync replaces a source's previous snippets.
  - **Promotion:** today an admin promotes a snippet to a draft page by hand. Automatic promotion is described as planned.
- **Governance mechanisms worth copying (documented):**
  - Agents get five MCP tools. Only `ontology_create_page` writes, and it "never publishes". The FAQ states that an agent cannot publish a page.
  - The tool descriptions ask agents to prefer published pages when a page and a snippet disagree, and to cite what they use.
  - A bulk-deletion fail-safe refuses any sync that would remove more than 10 snippets and more than 75% of a source. An admin must re-run it with `--force`.
  - Read access to a page link is filtered per reader. Snippets linked to tables are shown only to callers who can read every linked table.
  - RDF and OWL import and export: OWL classes and properties become typed pages, and SKOS concepts become default pages. Imports create drafts unless `--publish` is passed.
- **Induction (verified, code):** `ai/knowledge/src/unitycatalog/knowledge/generators/derive_ontology.py` is 528 lines of deterministic heuristics. It singularises table names (with an irregular-plural list), maps column types to XSD, and generates Turtle for import. It contains no LLM calls. The "learned automatically from data, queries and artifacts" capability and "OntoRank" authority ranking are blog claims about the managed product.

### OntoBricks (the one that actually generates ontologies with an LLM)

- **Repository:** [databrickslabs/ontobricks](https://github.com/databrickslabs/ontobricks). 667 stars, 123 forks, v0.9.5 released 12 December 2026, created April 2026, primary author `benoitcayladbx` (verified, `gh api`).
- **Licence:** Databricks License, "Copyright (2024) Databricks, Inc." Use is limited to "connection with your use of the Databricks Services" (verified, LICENSE.txt). Databricks Labs projects carry no support SLA.
- **What it does:** turns Unity Catalog tables and parsed documents into an OWL ontology, R2RML mappings and a materialised knowledge graph, with SHACL quality checks, SWRL rules and an MCP server.
- Mechanism: see the deep dive below.

### Ontos (the business-catalog sibling)

- **Repository:** [databrickslabs/ontos](https://github.com/databrickslabs/ontos), "A Business Catalog for Unity Catalog". 242 stars, v1.1.1 released 14 December 2026, main author `larsgeorge-db`. Same Databricks License (verified).
- **What it does:** data products, data contracts (ODCS v3.1.0), compliance DSL, semantic models (RDF), a business glossary as a view over SKOS concepts, an ontology generator adapted from OntoBricks, and bulk term mapping.
- Mechanism: see the deep dive below.

**Conclusion:** if the user saw "Unity" and "ontology" together recently, it was Unity Ontology. If they saw a Databricks GitHub project that "sets up ontologies systematically" with AI, it was OntoBricks. Ask the user which one they saw. For The Brain, Unity Ontology is the only one with a reusable licence, and OntoBricks has the most instructive generation workflow.

## Deep dives

### 1. OntoBricks: staged generation with locked anchors

- **Mechanism (verified, `src/agents/agent_owl_generator/staged.py`, `src/back/objects/ontology/generate/GenerateWorkflow.py`):**
  - **Stage 1, Detect:** the model reads table metadata and the parsed document corpus. It returns a bounded set of candidate entities, each with evidence (a source plus an excerpt), deduplicated against the locked anchors. It never designs relations at this stage.
  - **Stage 2, Review:** a human includes or excludes candidates and edits a fixed list of fields: canonical label, description, type hint, evidence, alternate labels and inclusion. Manual candidates can be added.
  - **Stage 3, Complete:** relations, then attributes, then axioms, in that strict order. Each sub-stage reads only the persisted, validated draft and addresses entities by stable ID. "An out-of-closure reference is rejected (reject-only), never fed back to the LLM for an in-request rewrite."
  - **Merge:** results are appended to the existing ontology. Locked entities are never renamed or removed (documented, README).
  - **Staleness:** a source fingerprint marks a draft as stale when the sources change after detection, and the UI offers Re-detect rather than silently reusing the draft (documented, README; `compute_source_fingerprint` verified in imports).
  - **Relation deduplication:** `RelationDeduplicator` treats `settles`, `settledBy` and `isSettledBy` as one fact. It strips copulas and inverse markers and keys on the unordered entity pair. Verb cores shorter than four characters fall back to an exact match (verified).
  - **Import conflicts:** `OntologyConflictDetector` classifies each incoming item as new, duplicate, `uri_conflict` or `name_conflict`. The last two require a user decision (verified).
  - **Pitfall checks:** a 19-rule "Ontology Pitfalls Detector", derived from a third-party pitfalls library, catches problems such as a class disjoint with its own subclass, or a redundant subclass link to a grandparent (verified, `PITFALL_RULES.md`).
- **LLM decides:** candidate entities and their evidence, relations, attributes and axioms.
- **Human decides:** which candidates are included, their names, and publication.
- **Change process:** each domain version moves DRAFT, then IN-REVIEW, then PUBLISHED, enforced server-side. One editor holds a draft at a time. Reviews use a configurable sign-off quorum and an append-only audit trail. Domains can be mirrored to GitHub (documented).
- **Maturity:** active, with frequent releases. Pre-1.0. A Japanese practitioner on X noted that generation only produced a usable graph with strong models such as Opus or Sonnet (claim, X).
- **Evidence quality:** high for the mechanism (code read). There is no published evaluation of generation quality.

### 2. Unity Ontology: learned versus curated layers

- **Mechanism:** see the verification section above.
- **LLM decides (open source):** nothing structural. Agents can write drafts through MCP. The managed product reportedly learns from usage and lets Genie Code propose domain structures and draft pages (claim).
- **Human decides:** promotion of snippets, and publication of pages, by curators with `MODIFY` or `MANAGE` on the domain.
- **Change process:** draft, then published. Syncs replace a source's previous snippets, with the deletion fail-safe. Turtle is the export format.
- **Maturity:** prototype, released 16 December 2026.
- **Evidence quality:** documented and partly verified. A third-party lab ([Angel-Shresth/unity-ontology-lab](https://github.com/Angel-Shresth/unity-ontology-lab)) reports 3 of 8 correct with the auto-derived ontology alone, and 5 to 6 of 8 with 11 rule pages (claim, single small test).
- **Relevance:** the strongest structural match for The Brain. Its bronze/gold split mirrors The Brain's draft and accepted statuses, and its MCP-first, draft-only agent writes mirror The Brain's local MCP server.

### 3. Ontos: confidence bands, judge in the middle, concept versioning

- **Mechanism:**
  - The term-mapping suggester is heuristic first. Name similarity contributes up to 0.7, type compatibility adds 0.2 or subtracts 0.1, and a primary-key or foreign-key hint adds 0.1. `AUTO_ACCEPT = 0.90`, `LOW_CONFIDENCE = 0.70` and `AUTO_REJECT = 0.40` (verified, `src/backend/src/controller/term_mapping/scoring.py`).
  - An optional LLM-as-judge re-ranks only mid-confidence candidates and outputs a confidence between 0 and 1 plus a rationale (documented, PRD). Only a `heuristic.py` engine was present in the engines folder, so whether the judge has shipped was not verified.
  - Every suggestion carries a human-readable reason, for example a trigram similarity of 0.91 plus compatible types (documented).
  - Rejected suggestions are kept as negative feedback for future runs, and the queue statuses are pending, accepted, rejected, applied and superseded (documented, PRD; not verified in code).
  - Apply is atomic per run, can be undone, and records the run, its configuration and statistics (documented).
  - Concept versioning: `(iri, version)` is the versioned unit. A partial unique index makes two current versions of one IRI structurally impossible. Triples are owned by the version of their subject IRI (verified, `alembic/versions/m1_concept_versioning.py`).
  - A planned publishing workflow moves ontologies through draft, pending approval, published or rejected, then retired. Only published ontologies feed the suggester (documented as a follow-up PRD).
- **LLM decides:** generated ontology drafts (`ontology_generator_manager.py`, adapted from OntoBricks), and possibly mid-band re-ranking.
- **Human decides:** acceptance, final Apply, and publication.
- **Maturity:** v1.1.1, active, with coverage-tested CI.
- **Evidence quality:** thresholds and versioning verified in code. The workflow is documented in a PRD.

### 4. EDC: Extract, Define, Canonicalize

- **Mechanism (documented, [clear-nus/edc](https://github.com/clear-nus/edc), arXiv 2404.03868):**
  1. Open information extraction with free-form relation names.
  2. The LLM writes a natural-language definition for each extracted relation.
  3. Canonicalisation: each relation is embedded with its definition, compared against the existing schema, and either mapped to an existing relation or added as new. This is the "self-canonicalization" setting when no target schema exists.
  4. An optional trained schema retriever feeds relevant schema items back into extraction for an iterative refinement pass.
- **LLM decides:** everything, including whether a new relation is a true synonym of an existing one.
- **Human decides:** nothing in the loop. The README notes that only relations are canonicalised, not entity types.
- **Maturity:** research code, last pushed August 2024, MIT.
- **Evidence quality:** peer-reviewed (EMNLP 2024 Findings, claim) with automatic and human evaluation on standard KG construction benchmarks.
- **Relevance:** the "define" step is the key idea for The Brain. Every proposed type gets a written definition before it is compared with existing types. That definition can live as a `definition` record.

### 5. AutoSchemaKG and GraphRAG auto-tuning: unconstrained induction at scale

- **AutoSchemaKG (claim, arXiv 2505.23628; metadata verified, [HKUST-KnowComp/AutoSchemaKG](https://github.com/HKUST-KnowComp/AutoSchemaKG), MIT):**
  - Extracts entity and event triples, then induces a schema through "conceptualisation" with no manual intervention.
  - The ATLAS graphs were built from more than 50 million documents and have more than 900 million nodes and 5.9 billion edges.
  - Reports 92% semantic alignment with human-crafted schemas.
- **Microsoft GraphRAG auto prompt tuning (documented, [docs](https://microsoft.github.io/graphrag/prompt_tuning/auto_prompt_tuning/)):**
  - Samples text units (random, top, all, or a centroid-based "auto" selection) and generates domain-adapted extraction prompts.
  - `--discover-entity-types` lets the LLM discover entity types. The suggested minimal command turns this off.
  - There is no human review step. The user only points the configuration at the generated prompts.
- **LLM decides:** the types and their granularity. **Human decides:** at most the domain string and whether to enable discovery.
- **Relevance:** useful for bootstrapping candidate types from a corpus. On its own it offers no stability guarantees, migration or review.

### 6. OntoGPT / SPIRES: schema-driven extraction with grounding

- **Mechanism (documented, [monarch-initiative/ontogpt](https://github.com/monarch-initiative/ontogpt), BSD-3-Clause, 1,133 stars):**
  - A LinkML template defines the target structure. SPIRES prompts recursively, one class at a time.
  - The model returns names, not IDs. OntoGPT grounds names against ontologies using OAK annotators.
  - Ungroundable names get an `AUTO:` prefix rather than a guessed ID.
- **LLM decides:** surface strings for each field. **Human decides:** the schema and which ontologies to ground against.
- **Maturity:** active, used in biomedical curation. Peer-reviewed (Bioinformatics 2024, claim).
- **Relevance:** directly transferable. The model should never mint canonical type IDs; deterministic code should. Unresolved types should get an explicit provisional marker.

### 7. Graphiti and Cognee: practical typed memory without induction

- **Graphiti (documented, [help.getzep.com](https://help.getzep.com/graphiti/core-concepts/custom-entity-and-edge-types); [getzep/graphiti](https://github.com/getzep/graphiti), Apache-2.0, 33,677 stars):**
  - Developers define entity and edge types as Pydantic models, plus an `edge_type_map` that lists allowed edge types per pair of entity types, with an `("Entity", "Entity")` wildcard.
  - The LLM classifies entities and edges into those types, and the result is validated against the Pydantic model.
  - Edges with no mapped type keep the extracted predicate as their name.
  - Adding attributes does not break existing nodes, but applying new types to old data requires re-ingestion into a new graph.
  - Certain attribute names are reserved for the core node class.
- **Cognee (documented, [docs](https://docs.cognee.ai/core-concepts/further-concepts/ontologies); [topoteretes/cognee](https://github.com/topoteretes/cognee), Apache-2.0):**
  - Takes an RDF or OWL ontology and matches extracted entities to classes with `difflib` at a 0.8 cutoff.
  - "annotate" mode keeps unmatched entities with `ontology_valid = False`. "strict" mode drops them along with their edges.
  - Never writes back to the ontology file. Changing the ontology requires re-running `cognify`.
  - It has no version history or rollback.
- **LLM decides:** classification into a fixed type set. **Human decides:** the type set.
- **Relevance:** good runtime patterns (a typed core, an open fallback, and a validity flag). Neither offers induction or governance.

### 8. iText2KG / ATOM and KGGen: entity and relation resolution

- **iText2KG / ATOM (documented, [AuvaLab/itext2kg](https://github.com/AuvaLab/itext2kg), Apache-2.0, 982 stars):**
  - Builds graphs incrementally.
  - Entities are matched by embeddings of the name (weighted 0.8) and the label (weighted 0.2), at a 0.8 cosine threshold. Relations are matched at 0.7.
  - ATOM adds temporal 5-tuples and keeps observation time separate from validity time. iText2KG does not resolve temporal or logical conflicts.
- **KGGen (documented, [stair-lab/kg-gen](https://github.com/stair-lab/kg-gen), NeurIPS 2025, no licence file):**
  - Clusters entity and relation variants under a canonical label, either during generation or afterwards, and ships the MINE benchmark.
- **LLM decides:** the extraction. Merges are decided by embedding thresholds (iText2KG) or clustering (KGGen).
- **Relevance:** merge thresholds of this kind are fine for proposing a merge, but too risky for applying one automatically to cited records. The project's own rule that "a same-name match is a candidate" (graphs-and-retrieval.md) still holds.

### 9. Governance references: KGCL, Wikidata, OBO, data catalogs

- **KGCL (documented, [INCATools/kgcl](https://github.com/INCATools/kgcl), MIT):**
  - A data model plus a controlled natural language for ontology changes, for example `rename ENVO:01000575 from 'wax' to 'oil'` and `create exact synonym 'cell nucleus' for GO:0005634`.
  - Used both for requesting edits and for recording applied ones, like a patch and a diff.
- **Wikidata property creation (documented, [policy](https://www.wikidata.org/wiki/Wikidata:Property_creation)):**
  - A proposal must be open "over a week ago" and needs consensus.
  - The creator must be someone other than the proposer, should not act on a single vote, and must address any reasonable objection first.
- **OBO ontologies (documented from long-standing practice; ROBOT and ODK metadata verified):**
  - Terms are never deleted. They are marked `owl:deprecated true`, given an `obsolete` label, and pointed to `IAO:0100001` "term replaced by", or given "consider" pointers. Releases are diffed and validated by tooling ([ontodev/robot](https://github.com/ontodev/robot), [INCATools/ontology-development-kit](https://github.com/INCATools/ontology-development-kit)).
- **OpenMetadata (documented, [glossary approval](https://docs.open-metadata.org/latest/how-to-guides/data-governance/glossary/approval)):**
  - Reviewers inherit from the glossary or the parent term.
  - AI-proposed terms start as Draft, and only a person can approve them, even where a glossary has no reviewers.
  - Assets tagged with a pending term keep that tag pending until approval.
- **DataHub (documented, [business glossary](https://docs.datahub.com/docs/glossary/business-glossary)):**
  - Term groups nest, and terms have "Inherits From" and "Contains" relationships.
  - DataHub Cloud adds propose privileges.
  - With entity versioning on, a new version starts in Draft and the previous version stays latest until the new one is published.
- **Relevance:** together these give The Brain change statements (KGCL), a cooling-off period and separation of duties for consequential changes (Wikidata), deprecation without deletion (OBO), and draft-first AI proposals (OpenMetadata).

### 10. LLM ontology-learning research: OLLM, LLMs4OL, OntoLearner

- **OLLM (documented, [andylolu2/ollm](https://github.com/andylolu2/ollm), NeurIPS 2024, Apache-2.0):**
  - Fine-tunes Mistral-7B to generate whole subgraphs of a taxonomy, with a regulariser against high-frequency concepts.
  - Evaluated on Wikipedia categories and arXiv, with new semantic and structural similarity metrics.
  - Learns a taxonomic backbone only. It does not cover governance.
- **LLMs4OL (metadata verified, [HamedBabaei/LLMs4OL](https://github.com/HamedBabaei/LLMs4OL), [sciknoworg/LLMs4OL-Challenge](https://github.com/sciknoworg/LLMs4OL-Challenge)):**
  - Defines the standard sub-tasks: term typing, taxonomy discovery and non-taxonomic relation extraction. ISWC challenge editions ran in 2024 to 2026.
- **OntoLearner (documented, [sciknoworg/OntoLearner](https://github.com/sciknoworg/OntoLearner), MIT):**
  - A library implementing those tasks plus Text2Onto, with more than 150 benchmark ontologies.
- **Relevance:** useful as an evaluation vocabulary. Term typing is "which domain type is this entity", and taxonomy discovery is "which type is a subtype of which". None of the three addresses evolution, migration or review.

## Long-tail catalogue

Labels: [V] verified code, [D] documented, [C] claim, [M] metadata only. Stars and dates are as of 19 December 2026.

Ontology generation and induction:

- OntoChat, LLM-assisted collaborative ontology engineering, MIT, 40 stars [M]. https://github.com/King-s-Knowledge-Graph-Lab/OntoChat
- LinkML schema-automator, infers schemas from TSV and JSON Schema and annotates them, BSD-3-Clause [D]. https://github.com/linkml/schema-automator
- LinkML, a modelling language usable as the schema format for induced types, Apache-2.0, 746 stars [M]. https://github.com/linkml/linkml
- Neo4j LLM Graph Builder, which offers a predefined schema, a custom schema, the existing database schema, or "Get Schema From Text" LLM suggestion, Apache-2.0, 5,347 stars [D]. https://github.com/neo4j-labs/llm-graph-builder and https://neo4j.com/labs/genai-ecosystem/llm-graph-builder-features/
- TrustGraph, ontology-driven extraction that rejects facts violating domain or range rules, with versioned ontologies, Apache-2.0 [D, README only]. https://github.com/trustgraph-ai/trustgraph
- LightRAG, LLM entity typing with a configurable type list, MIT, 41,227 stars [M]. https://github.com/HKUDS/LightRAG
- Microsoft GraphRAG, MIT, 37,147 stars [D]. https://github.com/microsoft/graphrag
- FalkorDB GraphRAG-SDK, which offers ontology detection from sources (claim), Apache-2.0 [M]. https://github.com/FalkorDB/GraphRAG-SDK
- LlamaIndex property graph index with schema-guided extractors, MIT [M]. https://github.com/run-llama/llama_index
- mem0 graph memory, Apache-2.0 [M]. https://github.com/mem0ai/mem0
- Basic Memory, Markdown knowledge with typed relations, AGPL-3.0 [M]. https://github.com/basicmachines-co/basic-memory
- databricks-ontology-generator and similar community repositories, built on Databricks with very few stars [M]. https://github.com/arunsr1ni/databricks-ontology-generator
- skunkworks-powerweave/ontology-entity-binder, which maps vendor objects onto ontology-typed canonical entities [M]. https://github.com/skunkworks-powerweave/ontology-entity-binder

Standards and ontology tooling:

- KGCL Python tools, MIT [M]. https://github.com/INCATools/kgcl-rdflib
- Ontology Access Kit (OAK), used by OntoGPT for grounding, Apache-2.0 [M]. https://github.com/INCATools/ontology-access-kit
- SSSOM, a standard for mapping sets with confidence and justification fields, BSD-3-Clause [M]. https://github.com/mapping-commons/sssom
- W3C SHACL [M]. https://github.com/w3c/shacl and https://www.w3.org/TR/shacl/
- W3C SKOS Reference, for concepts, `prefLabel`, `altLabel`, `broader`, `exactMatch` and `closeMatch` [D]. https://www.w3.org/TR/skos-reference/
- W3C OWL 2 Overview [D]. https://www.w3.org/TR/owl2-overview/
- schema.org, which runs a public issue-based extension process, with "pending" and "attic" areas for new and retired terms, Apache-2.0 [M]. https://github.com/schemaorg/schemaorg
- Apache Ossie (listed in the repository description as a semantic metadata exchange specification), Apache-2.0, 3,013 stars [M]. https://github.com/apache/ossie
- Protege, ROBOT, ODK and the OBO Relations Ontology [M]. https://github.com/protegeproject/protege, https://github.com/oborel/obo-relations
- Gene Ontology source repository, a long-running example of issue-driven ontology change [M]. https://github.com/geneontology/go-ontology
- Wikibase [M]. https://github.com/wikimedia/mediawiki-extensions-Wikibase

Catalogs and semantic layers:

- Unity Catalog OSS, Apache-2.0, 4,150 stars [V for the ontology branch]. https://github.com/unitycatalog/unitycatalog
- DataHub, Apache-2.0, 13,138 stars [D]. https://github.com/datahub-project/datahub
- OpenMetadata, Apache-2.0, 16,116 stars [D]. https://github.com/open-metadata/OpenMetadata
- dbt MetricFlow and dbt-semantic-interfaces, where metrics are defined as reviewed code [M]. https://github.com/dbt-labs/metricflow and https://github.com/dbt-labs/dbt-semantic-interfaces

Entity resolution:

- Splink, probabilistic record linkage, MIT [M]. https://github.com/moj-analytical-services/splink
- dedupe, MIT [M]. https://github.com/dedupeio/dedupe
- Zingg, AGPL-3.0 [M]. https://github.com/zinggAI/zingg
- OpenRefine reconciliation, BSD-3-Clause [M]. https://github.com/OpenRefine/OpenRefine

Papers and practitioner writing:

- arXiv 2610.37809, "What Does an Ontology Catch? Curated, LLM-Generated and Data-Derived Ontologies as Checkers of LLM Agents over Knowledge Graphs" [C]. https://arxiv.org/abs/2610.37809
- arXiv 2404.03868, EDC [D]. https://arxiv.org/abs/2404.03868
- arXiv 2505.23628, AutoSchemaKG [C]. https://arxiv.org/abs/2505.23628
- Practitioner threads on X (claims only):
  - Ldataengineer, 24 November 2026, contrasting Genie Ontology (learned) with OntoBricks (designed). https://x.com/Ldataengineer/status/2125209659317293261
  - kuwa_tw, 29 November 2026, noting that OntoBricks requires human verification of LLM guesses. https://x.com/kuwa_tw/status/2126839438420668444
  - y_tsuritani, 2 December 2026, on generation needing strong models. https://x.com/y_tsuritani/status/2128194642311286922
  - TheYotg, 18 November 2026, on KGCL as the change form for an agent-facing ontology contract. https://x.com/TheYotg/status/2123014142449659961
  - Dekrov_Dev and OpenKGraphs, 18 December 2026, on the rename to Unity Ontology. https://x.com/Dekrov_Dev/status/2133997226741342587 and https://x.com/OpenKGraphs/status/2133729025461715253

## Proposed blueprint for The Brain's self-evolving ontology

Status: proposal for discussion. It reuses existing contracts where possible. It does not change `schema.py` or any accepted decision.

### Two axes that must not be mixed

- **Axis 1, epistemic record kinds (fixed core).** The kinds in `brain/schema.py` are claim, argument, definition, assumption, requirement, estimate and rule. The relation types are supports, contradicts, depends_on, assumes, uses_definition, qualifies, refines, supersedes and related. These describe what sort of knowledge a record is and how reasoning connects. They change only by an explicit user decision and a code change, never by induction.
- **Axis 2, domain types and vocabulary (induced layer).** These describe what the knowledge is about: Person, Organisation, Client, Engagement, Deliverable, Method, Tool, Workbook, Activity, and so on. graphs-and-retrieval.md already suggests a modest seed: Person, Organisation, Source, Claim, Decision, Concept, Method, Deliverable and Outcome. This layer is where LLM induction operates.
- A record keeps its kind and gains optional `about` links to typed entities. Inducing a new domain type never adds a new record kind.

### Layers inside the induced vocabulary (borrowed from Unity Ontology)

- **Learned layer (bronze).** Raw type mentions, candidate entities and candidate synonyms produced during ingestion. They are cheap, not curated, can be replaced when re-extracted, and are searchable with a "learned" label. They correspond to The Brain's `draft` status.
- **Modelled layer (gold).** Accepted domain types, each stored as a `definition` record with a canonical label, synonyms (SKOS `altLabel`-style), a parent type, allowed relations, and evidence passages. They correspond to `accepted`.
- Agents and readers prefer the modelled layer when the two disagree, as Unity Ontology instructs its agents to do.

### Induction pipeline (EDC plus OntoBricks plus OntoGPT)

1. **Extract freely.** Ingestion may tag entities with free-text type names, kept as provisional strings with an `auto:` marker in the style of OntoGPT. The model never mints canonical type IDs.
2. **Define.** For each new provisional type that recurs, the model writes a one-sentence definition with cited passages (the EDC "define" step).
3. **Canonicalise.** Deterministic code compares the definition and its synonyms against modelled types, using exact and alias matches, then lexical similarity, then embeddings once semantic search exists. The outcome is one of four:
   - map to an existing type, which is routine;
   - add a synonym, which is routine;
   - propose a new subtype, which is a change request;
   - propose a merge or split, which is consequential.
4. **Lock anchors (OntoBricks).** Accepted types are anchors. Any proposal may add to them but may never rename or remove them. Renames, merges and deprecations are separate, explicit change types.
5. **Batch, do not trickle.** A periodic "ontology gardening" pass groups pending proposals by type with counts and examples. This keeps review minutes low and matches D-004's targeted review.
6. **Fingerprint staleness (OntoBricks).** A proposal records the record revisions it was based on. If those revisions change before review, it is marked stale and re-proposed rather than applied.

### Proposal format

- Use the existing change-request contract in knowledge-contracts.md, which already lists "ontology updates". Each proposal states its base revision, its exact change, its rationale, its evidence, any uncertainty, and the dependent records affected.
- Express the change itself in KGCL-style statements so it can be shown to a person and diffed. Examples:
  - `create class 'Client engagement' subClassOf 'Engagement'`
  - `create exact synonym 'SoW' for 'Statement of work'`
  - `obsolete 'Customer' with replacement 'Client'`

### Review routing by consequence, not by self-reported confidence

The project already rejects presenting uncalibrated model scores as probabilities (graphs-and-retrieval.md, point 3). Routing therefore uses observable properties of the change. Ontos's banded design is the model, but the bands here describe consequence rather than raw score.

- **Applied automatically and logged (no human):**
  - mapping a mention to an existing modelled type when an exact or alias match exists;
  - adding a learned-layer candidate.
- **Applied as a draft, reviewable in a batch, no interruption:**
  - a new synonym;
  - a new subtype that affects no accepted record;
  - a mapping where deterministic similarity and an LLM judge agree. As in Ontos, the judge is consulted only in the middle band.
- **Needs review (`needs_review` with a `review_question`):**
  - any merge, split, rename or deprecation;
  - any change that would re-type an accepted record;
  - any change whose affected-record count exceeds a fixed cap;
  - any case where the deterministic score and the LLM judge disagree.
- **Consequential, with a cooling-off period (Wikidata-style):** changes to the core seed types and to allowed relations between them. In organisational use, the proposer and the approver should be different people.
- **Bulk-change fail-safe (Unity Ontology):** refuse any single change that would re-type or deprecate more than N records and more than a set share of a type until a person forces it. N and the share are open parameters.

### Versioning

- Each domain type is a `definition` record with a stable ID and revisions. Ontos's rule of exactly one current version per stable identity is already implied by The Brain's revision model.
- An ontology release is a named snapshot: the set of current type revisions. Exports go to Turtle (SKOS for vocabulary, OWL for classes) for interoperability, as Unity Ontology does. The canonical store remains The Brain's own records.
- Deprecation follows OBO practice and uses existing machinery. The old type's status becomes `superseded`, a `supersedes` relation points from the new type to the old one, and the old ID is never deleted or reused.

### Migration of existing records

- A rename or synonym needs no record migration. Records link to the stable ID, and labels are resolved at read time.
- A merge (A into B) re-points `about` links from A to B in one atomic, reversible change. The original A links are kept in the change record, so a later split can restore them. This follows "treat identity changes as reversible" in graphs-and-retrieval.md.
- A split, or a new subtype that narrows existing records, produces a re-typing proposal per affected record. Routine ones are batched. Any that touch accepted records go to review.
- Unlike Graphiti and Cognee, re-ingestion is not required. Migration operates on canonical records and keeps their citations.

### Evaluation before trusting induction

- Add ontology questions to the planned benchmark: alias and synonym questions, "all X across projects" questions, and type-dependent questions. Measure answer quality with the induced layer, with a hand-seeded layer, and with no typed layer at all. arXiv 2610.37809 and the Unity Ontology lab suggest the gain is not automatic.
- Track review minutes per week, the number of proposals per kind, the share later reverted, and duplicate types found after the fact. Those are drift signals.

## Open risks

- **The benefit may be small or negative.** Curated ontologies produced false alarms when used to check agents (arXiv 2610.37809, claim). Hand-written rule pages helped more than derived structure in one small test (claim). Induction should be justified by benchmark gains, not assumed.
- **Type sprawl and drift.** Unconstrained discovery (GraphRAG, AutoSchemaKG) produces many near-duplicate types. Without canonicalisation and periodic merging, retrieval by type degrades.
- **Silent meaning change.** A rename or merge can change what an accepted record means. The safeguards are locked anchors, consequential-change routing and stable IDs. Each still needs tests.
- **Uncalibrated confidence.** Similarity thresholds from other tools (0.8 in Cognee and iText2KG, 0.90 and 0.40 in Ontos) were tuned for their data. They should not be copied as truth thresholds for The Brain.
- **Over-modelling.** OWL axioms, SHACL shapes and SWRL rules add power and maintenance cost. The Brain's needs are mostly vocabulary, a hierarchy and a small set of relations. SKOS-level expressiveness may be enough for a long time.
- **Licence traps.** OntoBricks and Ontos code cannot be reused outside Databricks Services. Zingg and Basic Memory are AGPL-3.0, and KGGen has no licence file. Unity Ontology (Apache-2.0) is reusable, but it is a three-day-old prototype that may change.
- **Organisational governance is undefined.** Who curates which domain, quorum, and separation of duties all matter once The Brain is shared. Unity Ontology's domain-scoped curators and OntoBricks's quorum are reference points, not decisions.
- **Model dependence.** Practitioners report that ontology generation quality depends strongly on the model (claim, X). The induction pass needs model and prompt versions recorded with every proposal.

## Sources

All accessed 19 December 2026.

- Unity Catalog `ontology` branch, docs/usage/ontology.md, derive_ontology.py and LICENSE. https://github.com/unitycatalog/unitycatalog/tree/ontology
- Databricks blog, "Introducing Unity Ontology", 16 December 2026. https://databricks.com/blog/introducing-unity-ontology-open-governed-context-layer-enterprise-ai
- Databricks Unity Ontology product page. https://www.databricks.com/product/unity-ontology
- Unity Ontology lab (third-party test). https://github.com/Angel-Shresth/unity-ontology-lab
- ScottHMcKean/ontology (third-party Unity Ontology prototype). https://github.com/ScottHMcKean/ontology
- OntoBricks repository, README, LICENSE.txt, staged.py, GenerateWorkflow.py, RelationDeduplicator.py, OntologyConflictDetector.py, PITFALL_RULES.md and docs/advanced_features.md. https://github.com/databrickslabs/ontobricks
- Ontos repository, README, LICENSE.txt, GLOSSARY.md, docs/handbook/ontology-and-knowledge-graph.md, docs/prds/prd-ontology-term-mapping.md, term_mapping/scoring.py, ontology_generator_manager.py and m1_concept_versioning.py. https://github.com/databrickslabs/ontos
- EDC repository. https://github.com/clear-nus/edc ; paper https://arxiv.org/abs/2404.03868
- AutoSchemaKG repository. https://github.com/HKUST-KnowComp/AutoSchemaKG ; paper https://arxiv.org/abs/2505.23628
- Microsoft GraphRAG auto prompt tuning. https://microsoft.github.io/graphrag/prompt_tuning/auto_prompt_tuning/
- OntoGPT. https://github.com/monarch-initiative/ontogpt
- Graphiti custom entity and edge types. https://help.getzep.com/graphiti/core-concepts/custom-entity-and-edge-types
- Cognee ontologies. https://docs.cognee.ai/core-concepts/further-concepts/ontologies
- iText2KG / ATOM. https://github.com/AuvaLab/itext2kg
- KGGen. https://github.com/stair-lab/kg-gen
- OLLM. https://github.com/andylolu2/ollm
- LLMs4OL. https://github.com/HamedBabaei/LLMs4OL and https://github.com/sciknoworg/LLMs4OL-Challenge
- OntoLearner. https://github.com/sciknoworg/OntoLearner
- TrustGraph. https://github.com/trustgraph-ai/trustgraph
- Neo4j LLM Graph Builder features. https://neo4j.com/labs/genai-ecosystem/llm-graph-builder-features/
- LinkML schema-automator. https://github.com/linkml/schema-automator
- KGCL. https://github.com/INCATools/kgcl and https://incatools.github.io/kgcl/
- Wikidata property proposal, property creation and property creators. https://www.wikidata.org/wiki/Wikidata:Property_proposal , https://www.wikidata.org/wiki/Wikidata:Property_creation , https://www.wikidata.org/wiki/Wikidata:Property_creators
- OpenMetadata glossary approval. https://docs.open-metadata.org/latest/how-to-guides/data-governance/glossary/approval
- DataHub business glossary. https://docs.datahub.com/docs/glossary/business-glossary
- arXiv 2610.37809, "What Does an Ontology Catch?". https://arxiv.org/abs/2610.37809
- W3C SKOS Reference. https://www.w3.org/TR/skos-reference/
- W3C SHACL. https://www.w3.org/TR/shacl/
- W3C OWL 2 Overview. https://www.w3.org/TR/owl2-overview/
- GitHub metadata for all long-tail repositories was checked with `gh api repos/<owner>/<repo>`.
- X posts are listed in the long-tail catalogue with their URLs.
