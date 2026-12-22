# Ontologies, graphs, time and retrieval

Research date: 2026-09-28. Status: discovery evidence and design hypotheses, not an approved architecture. Scope: a unified professional knowledge brain that can later serve one organisation. No framework was installed, and no local benchmark was run.

## Main finding

A sophisticated ingestion pipeline should produce reusable, inspectable knowledge while preserving the original evidence. Graph extraction, temporal memory and corpus synthesis solve different parts of this problem. Research supports evaluating them as complementary capabilities. It does not establish that routing every question through the largest possible graph produces better work.

The strongest candidate direction for discussion is an evidence-preserving core with several derived retrieval views: original passages, lexical and semantic indexes, a claim and entity graph, and maintained syntheses. A graph may be valuable for provenance and change propagation even when a particular answer is retrieved through ordinary search. This is our inference, not a finding demonstrated on the user's material.

## Twelve primary sources

### 1. Microsoft GraphRAG research

[From Local to Global: A Graph RAG Approach to Query-Focused Summarization](https://arxiv.org/abs/2404.16130), first submitted 2024-04-24, revised 2025-02-19. Research by the system's creators.

Supported finding: extracting entities, grouping them into communities and preparing community summaries can improve the comprehensiveness and diversity of answers to global sensemaking questions over approximately million-token corpora.

Limit: the reported result concerns a particular query class and conventional RAG comparison. It does not establish superiority on precise lookup, temporal updates, permissions or the quality of business deliverables. Relevance: cross-project questions such as recurring implementation risks are plausible candidates for this approach.

### 2. Microsoft GraphRAG query documentation

[Query engine overview](https://microsoft.github.io/graphrag/query/overview/), live documentation checked 2026-09-28. Implementation documentation, not independent evaluation.

Supported finding: local search combines graph data and source chunks; global search performs map-reduce over community reports; DRIFT expands local search using community context and follow-up questions. The documentation explicitly calls global search resource intensive. A basic vector search mode is also available.

Limit: basic vector RAG inside a framework is not automatically a competitive hybrid baseline. Relevance: query routing is a first-class design question, not an afterthought.

### 3. LightRAG

[LightRAG paper, original version](https://arxiv.org/html/2410.05779v1), 2024-10-08. Creator-authored experimental paper; this research inspected the original version rather than auditing the current implementation.

Supported finding: combines entity-level and theme-level retrieval with graph and vector representations, and adds new documents incrementally. The evaluation uses four UltraDomain corpora, generated questions and GPT-4o-mini comparisons of answer quality.

Limit: preference wins are not calibrated factual accuracy. Its striking retrieval-cost comparison excludes the whole lifecycle and uses a particular global GraphRAG configuration. It should not be read as the current total cost of either project. Relevance: incremental entity and concept indexing is a useful candidate, but deletion, corrections, identity errors and source fidelity require separate evaluation.

### 4. Graphiti open-source framework

[Graphiti repository](https://github.com/getzep/graphiti), live README checked 2026-09-28. Maintainer documentation.

Supported finding: Graphiti is a self-hosted framework for temporal knowledge graphs. The README distinguishes it from Zep's managed infrastructure: Graphiti requires a third-party database and surrounding application work; Zep provides additional managed context infrastructure and governance.

Limit: Zep's advertised scale, latency and enterprise features must not be attributed automatically to an installation of Graphiti. Relevance: temporal graph construction is reusable; organisational identity, policy, operations and user experience still need explicit design.

### 5. Graphiti temporal design

[Beyond Static Graphs: Engineering Evolving Relationships](https://blog.getzep.com/beyond-static-knowledge-graphs/), vendor engineering article checked 2026-09-28.

Supported finding: distinguishes when relationships apply in the world from when the system learns about them. Date extraction uses episode reference time, and model calls identify potentially conflicting edges. Historical relationships can be invalidated rather than erased.

Limit: automated contradiction detection is model interpretation, not a reliable rule that the newest statement is true. The documented conversion of year-only dates to January 1 also demonstrates why original temporal precision matters. Relevance: preserve date precision and competing claims; distinguish genuine changes from disagreements and corrections.

### 6. Provenance through graph mutations

[How Zep tracks provenance in agent memory](https://blog.getzep.com/how-zep-tracks-provenance-in-agent-memory/), vendor engineering article checked 2026-09-28.

Supported finding: describes retained source episodes and multiple source associations for derived facts, maintained through entity resolution, reaffirmation and invalidation. Several sources may contribute to one claim.

Limit: an episode association is not proof that a particular sentence entails the extracted claim. The account describes vendor behavior and is not an independent correctness audit. Relevance: add exact evidence spans and an explicit distinction between extraction and inference, then verify these links through mutations.

### 7. PROV-O

[W3C PROV Ontology](https://www.w3.org/TR/prov-o/), W3C Recommendation, 2013-04-30.

Supported finding: supplies a standard vocabulary for entities, activities and agents, including derivation, attribution, generation, revision and invalidation. Provenance can describe both output dependencies and the activity that created an output.

Limit: provenance records how something came about. It does not establish truth, authority, access rights or model confidence. Relevance: a claim can identify the source version, extraction run and responsible person or software without binding the product to one retrieval framework.

### 8. SHACL

[W3C Shapes Constraint Language](https://www.w3.org/TR/shacl/), W3C Recommendation, 2017-07-20.

Supported finding: validates RDF data against shapes and returns structured validation reports. Constraints can cover cardinality, datatypes, allowed values and relationships between properties.

Limit: structural conformance is not factual correctness. A fabricated decision with a valid date can pass a shape. Relevance: ingestion gates could require provenance, an owner and a valid state before promoting a decision. Equivalent application-level validation is possible if the storage model is not RDF; selecting SHACL would be a later interoperability decision.

### 9. OWL 2

[W3C OWL 2 overview](https://www.w3.org/TR/owl2-overview/), second edition, 2012-12-11.

Supported finding: ontologies define shared concepts and relations with formal semantics. OWL profiles trade expressiveness for computational or implementation benefits; adopting an ontology does not require the most expressive reasoning regime.

Limit: this is a representation standard, not evidence that a universal ontology will emerge correctly from an LLM. Relevance: begin discovery with a small explicit professional vocabulary and extension policy. Treat extraction labels, vocabulary definitions and logical inference rules as separate concerns.

### 10. Entity resolution and uncertainty

[On Leveraging Large Language Models for Enhancing Entity Resolution: A Cost-efficient Approach](https://arxiv.org/abs/2401.03426), revised 2024-09-12. Research preprint.

Supported finding: proposes uncertainty-aware selection of valuable record-pair questions for LLM verification and error-tolerant handling of LLM mistakes. Identity resolution is itself an inference problem with a budget.

Limit: performance on record matching does not guarantee correct identity across messy transcripts, organisations, aliases and changing jobs. Relevance: do not irreversibly merge every similar name. Retain candidate matches, reasons and reversible merge history; spend review effort where a wrong merge would corrupt valuable downstream knowledge.

### 11. Comparative RAG evaluation

[RAG vs. GraphRAG: A Systematic Evaluation and Key Insights](https://arxiv.org/html/2502.11371v1), 2025-02-17. Comparative research, inspected original version.

Supported finding: graph and text retrieval have different strengths across question answering and query-focused summarisation. The paper identifies strong answer-position effects in some LLM judging comparisons and explores combining approaches.

Limit: results depend on tested tasks, LLM-extracted graphs and primarily Llama 3.1 generation models. They do not rank current products universally. Relevance: evaluate source coverage and factual support separately from whether an answer sounds comprehensive; randomise answer ordering and include human assessment.

Follow-up: the supplied worldview research prompted a check of the [March 2026 v3 revision](https://arxiv.org/html/2502.11371v3). The [evidence review](alan-watts-evidence-review.md) records that newer check. It continues to support task-dependent comparison and attention to judge bias; the paragraph above describes the original-version review and should not be mistaken for a complete review of the latest revision.

### 12. GraphRAG-Bench

[When to use Graphs in RAG](https://arxiv.org/html/2506.05690v2), comparative benchmark, version inspected 2026-09-28.

Supported finding: evaluates fact retrieval, complex reasoning, contextual summarisation and creative generation with pipeline-level analysis. It includes RAG with and without reranking and reports substantial differences in graph structure and token overhead across methods.

Limit: novel and medical corpora are not this user's professional archive. Default framework configurations are not equal-budget tuning. The HTML token tables and nearby prose differ in magnitudes, so this report intentionally does not reuse numerical cost ratios. Relevance: borrow task categories and inspect intermediate retrieval quality, then measure cost directly in our own experiment.

## Candidate capabilities to compare

The table is design interpretation based on the sources above, not a product ranking.

| Capability | Most relevant job | Evidence base | Principal cost or failure mode | Local evaluation needed |
|---|---|---|---|---|
| Hybrid passage retrieval with reranking | Precise lookup, quotations and evidence collection | Baseline to establish; comparison methodology in sources 11 and 12 | Relevant information can remain disconnected | Exact source recovery and multi-source coverage |
| Microsoft GraphRAG local/DRIFT | Questions around entities with wider context | Sources 1 and 2 | Additional extraction and query expansion; irrelevant neighbours | Recall gained per additional token and second |
| Community synthesis/global search | Themes and patterns across the archive | Sources 1 and 2 | Summary staleness, indexing expense and broad query expense | Coverage, missed exceptions and supported cross-project insight |
| LightRAG-style indexing | Incremental entity and theme retrieval | Source 3 | Extracted summaries can compress away qualifications | Update, correction and deletion fidelity |
| Temporal claim graph | What changed, when, according to whom | Sources 4 to 6 | Incorrect identities or invalidation can spread errors | Out-of-order events, contradictions and reversibility |
| Ontology plus validation | Stable meaning and admissible records | Sources 7 to 9 | Over-modeling, migration work and false confidence in valid data | Coverage of real material and review burden |

## Design implications to investigate

These are proposals for discussion rather than settled decisions.

1. **Separate a source assertion from accepted knowledge.** “A meeting participant proposed a launch date” and “the launch date is approved” must remain different records. Preserve speaker, modality, scope and authority. A decision, hypothesis, observation and external claim should not collapse into a generic fact.
2. **Keep evidence recoverable.** Give originals and versions stable identities. Locate citations by page, paragraph, cell or time range. Preserve extraction run, model and prompt versions so improved processing can replace a derived view without losing the source.
3. **Represent uncertainty in several dimensions.** Source reliability, extraction fidelity, identity match and inference support are different. A single confidence percentage obscures these differences. Do not present an uncalibrated model score as a probability of truth.
4. **Treat identity changes as reversible.** A same-name match is a candidate. Merging two people or clients should preserve the original identities and provenance and permit a split with affected summaries identified.
5. **Preserve disagreement.** Distinguish a new state, a corrected recording, two different scopes and a genuine unresolved conflict. Keep both claims and evidence until a defined rule or user judgement resolves them. “Latest wins” is inadequate for proposals, signed decisions and retrospective recollections.
6. **Separate time dimensions.** Record document publication, ingestion time and claimed validity independently, preserving unknown dates, intervals and approximate precision. Out-of-order ingestion must not rewrite history.
7. **Evolve a modest core ontology.** Candidate concepts include Person, Organisation, Source, Claim, Decision, Concept, Method, Deliverable and Outcome. Project remains useful as context and lineage, while retrieval can cross projects. New domain extensions should be proposed and versioned rather than silently altering existing meanings.
8. **Make synthesis inspectable.** A useful wiki page should identify what supports it, what conflicts with it, when it was refreshed and which important sources changed since then. A generated synthesis should not become independent corroboration of its own inputs.
9. **Carry permissions through derived knowledge.** One organisational brain can present a unified experience while respecting different source rights. Cross-source summaries and relationships need explicit visibility rules, including when access is revoked. This requires dedicated design beyond the graph libraries reviewed here.
10. **Spend effort according to value.** Fast initial availability can coexist with deeper asynchronous enrichment. Expensive ontological analysis and global synthesis should have measurable completion states and incremental invalidation, so a single new source does not demand an unexplained full rebuild.

## Proposed evaluation contract

Collect a small benchmark from actual professional work before selecting a graph framework: direct evidence lookup; synthesis across engagements; multi-step relationship questions; changing decisions; contradictions; anonymous names and aliases; and drafting a deliverable from mixed sources. Include questions the corpus cannot answer.

Use the same source versions, parsing, access rules, generation model and answer budget across approaches. Establish a competitive baseline with lexical search, embeddings, reranking, metadata filters and passage context. Compare graph additions by capability, not just as one bundled replacement. Record graph-only misses as well as successes.

Measure citation correctness, factual support, missing evidence, contradiction preservation, identity mistakes, user usefulness, time to first searchable content, deeper-enrichment lag, query latency, full ingestion cost, recurring update cost and human review minutes. Keep ingestion, retrieval and answer-generation token accounting separate. Test source correction, deletion and access removal, then inspect every affected derived artifact.

Research benchmarks guide test design. None reviewed here establishes production readiness for our corpus or demonstrates improved proposal quality, learning retention or organisational judgement directly.

## Decision questions for the next interview

1. What concrete deliverable should improve first: a customer proposal, architecture recommendation, meeting preparation or a learning synthesis? Use one completed example to make the quality target inspectable.
2. Which cases should enter the review queue: ambiguous identities, contradictory decisions, changes to accepted methods, or all new synthesis? The user has chosen automatic routine organisation with review for consequential uncertainty, but its threshold remains undefined.
3. What does current truth mean when a recent transcript disagrees with an older signed document? Establish authority by knowledge type before implementing conflict resolution.
4. How soon must a newly captured source be useful, and how much additional enrichment delay is acceptable? This separates search availability from deep integration.
5. Should organisational reuse include client-specific evidence, abstracted lessons only, or both with explicit access boundaries? The answer shapes identity, derivation and sharing semantics.

No tool selection, graph database, ontology standard or autonomous knowledge-promotion policy is approved by this report.
