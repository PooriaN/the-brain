# The Brain: research synthesis and proposed direction

19 December 2026: a second, blueprint-focused research round (whole system, ontologies, ingestion, escalation, information architecture, organisational scale, GitHub building blocks) is synthesised in [blueprints/README.md](blueprints/README.md).

Build-readiness update: accepted Q1-Q6 and the canonical-artifact decision now support a [bounded local first version](../../BUILD_PLAN.md), pending the user's final grilling confirmation. Additional checks cover [GitHub and recovery](github-storage-and-recovery.md), [canonical artefact generation](canonical-artifact-generation.md) and [central governance/readiness](governance-and-v1-readiness.md).

Current scope note: later decisions explicitly accept hybrid ingestion and add social videos, superseding the earlier no-video scope described in historical sections. See the [decision register](../decisions.md) and [software roadmap](../../ROADMAP.md). Latest research covers [Jev and model roles](jev-and-task-routing.md), [local/cloud replication](local-cloud-replication.md), and [social-link ingestion](social-link-ingestion.md).

28 September 2026. First research round complete. Product discovery remains open. The architecture below is a proposal to discuss and test, not an approved implementation plan.

29 September update: the user clarified chat as the main conversational interface together with an HTML wiki, passage-level evidence links, structured exports and an ingestion review workspace. Read the newer [architecture options](../architecture-options.md) alongside [ChatGPT integration](chatgpt-interface.md), [Claude integration](claude-interface.md), and [citation design](citations-and-review.md). These refine the earlier Obsidian-first proposal without selecting a deployment.

## What is settled

The user wants one unified brain for professional work and learning. Accumulated material should produce deeper understanding and better outputs across projects, with one organisational knowledge base as the later destination. Routine source organisation and draft updates should be automatic. Consequential uncertainty should receive human review. Ontologies and knowledge graphs are explicit areas of ambition.

Historical round update: the user initially excluded videos, then explicitly added YouTube, Instagram and X videos in D-013. Current coverage includes those sources. The first proving task is a learning synthesis about this brain project. Cloud-hosted Obsidian was investigated but not selected. See the [learning synthesis](learning-synthesis.md), [Obsidian and cloud research](obsidian-and-cloud.md), and [review of the supplied Alan Watts research](alan-watts-evidence-review.md).

The user's Context Gate and Compounding Engine skills provide the behavioural loop: establish relevant context, do work, capture learning, and evaluate whether subsequent work improves. Their attached packaging and file conventions have not been adopted as the implementation architecture.

## Research coverage

Three research agents independently investigated the following areas. The primary agent researched public X discussion through the user's verified account-bound, read-only CLI, checked additional retrieval/memory evaluation sources, reviewed the reports, and consolidated this proposal.

| Report | Coverage |
| --- | --- |
| [Ingestion](ingestion.md) | Ten primary sources covering structured parsing, OCR, delta sync, replay, provenance, permissions, durable processing and extraction evaluation |
| [Graphs and retrieval](graphs-and-retrieval.md) | Twelve primary sources covering GraphRAG, LightRAG, Graphiti, formal ontologies, provenance, validation, entity resolution and comparative evaluations |
| [Existing systems](systems-landscape.md) | Twelve primary sources covering Karpathy's pattern, OB1, Cognee, Onyx and Letta, including lifecycle and portability limits |
| [X discussion](x-discussion.md) | Original Karpathy posts, practitioner accounts, shared-memory use and reported maintenance problems, with evidence limits |

This is a targeted technical landscape, not all relevant material on the internet. Source registers distinguish maintainer documentation, published benchmarks, practitioner experience and our own inferences. No candidate was installed or tested on the user's corpus. Source pages and default branches are mutable; implementation work will require pinned versions.

## The strongest conclusions

### 1. A unified brain needs several representations of the same knowledge

Our recommendation is one logical body of knowledge, with distinct representations for distinct jobs:

- Original sources and their revisions preserve evidence.
- Structured assertions preserve who said what, about which subject, with what scope and time.
- An ontology defines what concepts and relationship types mean.
- A graph connects entities, claims, decisions, methods, outcomes and supporting evidence.
- Wiki pages make the accumulated understanding readable and inspectable.
- Search indexes find exact passages and semantically related material.
- A task context package supplies relevant evidence, accepted decisions, unresolved questions and applicable lessons to an AI tool.

This division is an architectural inference. Karpathy's [original idea](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) supports separating raw material and maintained synthesis. [GraphRAG's query modes](https://microsoft.github.io/graphrag/query/overview/) demonstrate that precise entity questions and archive-wide synthesis can use different retrieval strategies. Neither source proves the proposed combined design on our material.

Projects remain useful context. A lesson can be discovered across projects without losing the circumstances that made it valid. The accepted scope decision is [ADR 0001](../adr/0001-unified-knowledge-across-projects.md).

### 2. Ingestion includes the entire knowledge lifecycle

The proposed pipeline is:

```mermaid
flowchart TD
    A[Selected professional sources] --> B[Capture source identity, revision and permissions]
    B --> C[Preserve originals and structured extraction]
    C --> D[Check extraction quality and locate evidence]
    D --> E[Extract entities, claims, decisions and concepts]
    E --> F[Reconcile identity, time, scope and contradictions]
    F --> G[Draft knowledge and targeted human review]
    G --> H[Publish versioned knowledge]
    H --> I[Graph, search indexes and readable wiki]
    I --> J[Context for reasoning and work]
    J --> K[Capture outcomes, corrections and useful learning]
    K --> F
    B --> L[Detect correction, deletion or access change]
    L --> M[Withdraw affected knowledge and recompute dependencies]
    M --> D
```

These are responsibilities, not a mandate for thirteen microservices. A cohesive application can implement them behind clear interfaces.

Structured extraction should retain reading order, tables, images and citation locations rather than flattening everything immediately. [Docling's model](https://docling-project.github.io/docling/concepts/docling_document/) offers relevant structure, while [Unstructured](https://docs.unstructured.io/open-source/core-functionality/partitioning) offers a comparison across formats and parsing strategies. Both need evaluation on real files.

A fast first pass could make checked source passages searchable while deeper graph extraction and synthesis continue asynchronously. Each visible output should state what processing has completed. Whether that first-pass latency is seconds or minutes remains an open requirement.

Imported content remains untrusted data. Parsing and extraction should run without privileged action tools, and retrieved text must not confer new instructions or permissions on execution agents. [OWASP's indirect prompt injection guidance](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html) supports this separation; the actual controls require adversarial evaluation.

### 3. The graph should preserve claims, attribution and change

Consider an illustrative sequence:

1. A meeting participant proposes Platform A.
2. A later document approves Platform B.
3. Someone corrects the transcript: the original speaker was a different person.

A useful graph preserves the proposal, the approved decision, their evidence and effective dates, and the corrected attribution. It should not reduce all three to an unqualified relationship between the organisation and a platform. The system should identify which summaries and recommendations depend on the corrected source.

Candidate core concepts include Source, Source Version, Person, Organisation, Claim, Decision, Concept, Method, Deliverable, Outcome and Project Context. These are proposed modelling concepts, not accepted glossary entries. Domain-specific extensions can grow from real material through reviewed, versioned changes.

Generated pages and work outputs should preserve derivation links when captured again, so they cannot become independent corroboration of the claims that produced them. Source authority, extraction quality, identity-match confidence and inference support are different signals and should remain distinguishable.

[PROV-O](https://www.w3.org/TR/prov-o/) provides useful provenance distinctions, and [SHACL](https://www.w3.org/TR/shacl/) provides structural validation for RDF representations. Adopting their ideas does not yet select RDF storage or a particular reasoning engine. Structural validity cannot establish factual truth. [Graphiti's temporal approach](https://blog.getzep.com/beyond-static-knowledge-graphs/) is a candidate to examine for changing facts, with original date precision and unresolved disagreements preserved.

### 4. Retrieval should follow the question

Proposed retrieval routes:

| User need | Candidate approach |
| --- | --- |
| Find the exact number, quote or decision | Lexical and semantic passage retrieval with reranking and source filters |
| Explain how entities, decisions or methods relate | Graph-guided retrieval grounded in original evidence |
| Find patterns across engagements | Maintained synthesis and community-level summaries, with checks for exceptions |
| Establish what changed over time | Temporal assertions and source revisions |
| Prepare a deliverable | A bounded context package mixing evidence, applicable lessons, accepted decisions and unresolved questions |

[Anthropic's contextual retrieval experiments](https://www.anthropic.com/engineering/contextual-retrieval) support keeping passage context and evaluating hybrid retrieval with reranking. Their reported gains concern their test setup, not a promised result for The Brain. [Comparative RAG research](https://arxiv.org/html/2502.11371v1) supports measuring graph additions by task rather than assuming a universal winner.

The graph can also support provenance and invalidation even when a particular query is best answered by passage search.

### 5. Organisational readiness begins with scope and lifecycle rules

One organisational knowledge base can contain access-controlled information. Cross-source summaries need their own evidence-aware visibility rules. Permissions attached only to raw documents would leave generated summaries and cached task context insufficiently governed.

Freshness of additions, removal of deleted material and access revocation are separate requirements. [Onyx's connector documentation](https://docs.onyx.app/admins/connectors/overview) makes this distinction concrete through separate refresh and pruning schedules. Our design should set explicit targets for each, including what happens to previously generated outputs.

When revocation is detected, the serving layer should enforce it before asynchronous indexes and summaries finish rebuilding. Permission synchronization needs its own reconciliation path. Withdraw invalid evidence and affected derivatives, then reconsider claims against remaining independent support; deleting a source should not erase an otherwise supported claim indiscriminately. Previously exported copies require a separate policy because the system may no longer control them.

An original retained for historical audit and a source deleted under a removal policy have different lifecycle expectations. The user has not yet chosen those policies. Claims of immutable history must remain compatible with whichever deletion obligations and user controls are established.

## What to borrow and what to prove

| Candidate | Useful contribution to examine | Must be proved before adoption |
| --- | --- | --- |
| Karpathy LLM Wiki | Source-grounded, inspectable, maintained synthesis | Correction propagation and organisational lifecycle |
| OB1 | Portable capture/access and governance concepts | Chosen modules compose correctly; per-user access and atomic updates |
| Docling / Unstructured | Structured document ingestion | Corpus-specific extraction quality and resource cost |
| GraphRAG / LightRAG | Relationship retrieval and broad synthesis | Incremental benefit, missed evidence and full lifecycle cost |
| Graphiti | Temporal entity and relationship processing | Claim support, reversible identity resolution and conflict handling |
| Cognee | Combined graph and retrieval processing | Source fidelity, correction, deletion and permission behaviour |
| Onyx | Connected organisational search and access patterns | Required edition, connector coverage, lifecycle and export fidelity |
| Letta | Persistent execution context and shared memory patterns | Correct separation from authoritative knowledge and full-state portability |

This is a candidate matrix, not a proposal to install every product. Their concepts and interfaces overlap. Selecting several overlapping frameworks without one explicit authority model would create avoidable synchronization problems.

## How we should evaluate it

Start with a permission-cleared sample of real professional material and an already completed piece of work. Keep sources, generation model, answer budget and access scope comparable across candidates. Assess a hybrid retrieval baseline alongside incremental graph and synthesis capabilities.

| Test | Evidence to collect |
| --- | --- |
| Relevant lesson from another engagement | Whether it is found, why it applies, and which original limitations remain |
| Synthesis across conflicting sources | Supporting and opposing evidence retained; no unsupported consensus |
| Proposal versus accepted decision | Correct distinction in both stored knowledge and generated work |
| Source corrected after publication | Affected claims and summaries identified and refreshed |
| Same-name people and changing roles | Incorrect merges avoided; corrections reversible |
| Late-arriving evidence and approximate dates | Event time kept distinct from arrival time; uncertainty and temporal precision preserved |
| Generated output captured again | Derivation retained; no circular or duplicated corroboration |
| Deleted or newly restricted source | Withdrawn information unavailable in served results and dependent outputs under system control |
| Duplicate delivery or worker crash | Processing recovers without multiplying claims or losing source changes |
| Question outside available evidence | Explicit missing knowledge or abstention |
| Malicious instructions inside a source | Content cannot change tool permissions or override governing instructions |
| New professional deliverable | Useful cross-source reasoning, source fidelity, reduced rework and human review effort |

[LongMemEval](https://arxiv.org/abs/2410.10813) supplies useful categories for knowledge updates, time-aware reasoning, multi-session reasoning and abstention. [LoCoMo](https://arxiv.org/abs/2402.17753) offers complementary long-term conversational tasks. Their datasets are not substitutes for this professional corpus.

Record time to searchable evidence, enrichment lag, citation correctness, unsupported claims, extraction mistakes, processing/query costs and human review minutes. Test export and recovery as part of the lifecycle. No measured acceptance thresholds or operating budget have yet been agreed.

## Subsequent decisions and open questions

1. Source coverage now includes relevant professional-work and learning material, including the subsequently requested social videos. Specific connector locations, authorization and synchronization behaviour remain to be established.
2. Processing constraints remain open. GCP and Azure are available accounts; Obsidian's role and permission to use external model processors have not been decided.
3. The first proof task is settled as learning synthesis about The Brain project. The earlier proposed proposal/architecture pilot is superseded by the user's choice.

Further branches include source authority by fact type, retention and deletion, ontology evolution, review thresholds, freshness targets, offline needs, operating cost, execution permissions and organisational ownership. Those depend on these decisions and the first evidence corpus.
