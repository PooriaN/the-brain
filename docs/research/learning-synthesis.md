# Learning synthesis for The Brain

28 September 2026. First manual synthesis for the user's chosen proving task: understanding how to build a unified professional knowledge system. This is a reviewable research output, not evidence that an automated ingestion or synthesis system already works.

## Main conclusion

The most promising direction is to preserve evidence, represent both assertions and expressed reasoning, and maintain useful syntheses that feed future work. A shared ontology and graph can connect these layers while retaining source, time, scope, uncertainty and authority. Obsidian can make the knowledge readable and editable; cloud services can perform ingestion and retrieval. The division of authority between those components remains a design decision.

This conclusion is our interpretation of the sources, not a result demonstrated by one study. The user confirmed unified knowledge across projects, professional work and learning, automatic routine organisation and drafting, and human review for consequential ambiguity. The video exclusion applicable when this synthesis was written was subsequently superseded by D-013, which includes relevant social videos.

## What the supplied research changes

The [supplied worldview research](../sources/Alan_Watts_Brain_Research.docx) argues that a useful representation retains claims, premises, assumptions, qualifications, objections, stance, context and observable reasoning patterns. Its working example is Alan Watts. For The Brain, its strongest contribution is a way to preserve why a conclusion was reached and the circumstances in which it applies.

Our earlier research already covered entities, claims, provenance, time and maintained summaries. The attachment deepens this into argument structure. For example, a previous architecture recommendation might depend on low latency, restricted connectivity and a small maintenance team. Reusing only its final technology choice could mislead a different project. Reusing its documented reasoning helps determine whether the choice still fits.

An [argument interchange model](https://www.cambridge.org/core/journals/knowledge-engineering-review/article/abs/towards-an-argument-interchange-format/B5398A5BC5ECB369AF119DE7913558AA) provides precedent for representing arguments explicitly. It does not establish reliable automatic extraction of every premise or rhetorical intention. Proposed or inferred relationships therefore need a distinct status from what a source explicitly states.

The attachment also distinguishes directly supported content, cross-source interpretation and new application. This is particularly useful for professional work: a new recommendation can be valuable without being falsely attributed to an old source. Saved recommendations should retain those distinctions when reused.

## How the ideas fit together

| Contribution | What it adds to the proposed brain | What remains to establish |
| --- | --- | --- |
| Karpathy's maintained wiki | Durable, inspectable synthesis linked to raw material | Update fidelity, source authority and organisational access |
| Open Brain | Access to shared knowledge across AI clients | Correct composition, identity and lifecycle behaviour |
| Context Gate | Find consequential missing context before execution | Which unknowns block which actions |
| Compounding Engine | Capture decisions, lessons and feedback after work | Whether captured learning measurably improves later work |
| Supplied worldview research | Expressed arguments, qualifications, perspectives and patterns | Extraction fidelity and useful transfer beyond the original context |
| Ontology and temporal graphs | Shared meaning, explicit relations, history and dependency tracking | Schema evolution, identity resolution and cost on the actual corpus |

The [original wiki idea](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) and [OB1 repository](https://github.com/NateBJones-Projects/OB1) are primary design references. The two skills are user-supplied workflow references. They collectively suggest responsibilities, not a prevalidated combined software stack.

## Tensions to preserve in the design

### Unified knowledge and contextual differences

One brain should connect information across projects. It should also preserve who holds a view, where it applies and what evidence could change it. The same apparent contradiction may represent a changed decision, a different client constraint or genuinely competing explanations. A single universal answer would discard useful context.

### Evidence and truth

An original document is authoritative evidence of what that document said. It is not automatically correct about the world. Assertions should retain source attribution; accepted decisions and reviewed interpretations should have explicit status. Copied sources and generated summaries must not inflate independent support.

### Rich structure and useful performance

Graphs are valuable for relationships, time, provenance and broad synthesis. Precise lookup can still benefit from direct passage search. The [updated comparative RAG study](https://arxiv.org/html/2502.11371v3) supports task-dependent evaluation and checking automated judging bias. It does not establish one universal winning retrieval strategy.

Proposed processing should make checked source material available promptly, then perform deeper argument extraction and synthesis asynchronously. Stages need observable completion, error and freshness states. Quality, latency, cost and review burden need measurement before adopting every possible enrichment step.

### Automation and accountable meaning

The user has chosen automatic organisation and draft updates. The system should apply that policy while asking for judgement on consequential ambiguous decisions, conflicts and identity merges. An explicitly stated user decision should be recorded without a second request to decide it. A model's inference of a decision needs a different treatment.

### Inspectable files and organisational authority

An Obsidian vault is an accessible file representation, but shared vaults do not provide fine-grained permissions or live same-file collaboration. [Official collaboration documentation](https://obsidian.md/help/sync/collaborate).

Two architectural alternatives remain credible:

- A canonical vault with derived indexes and graph projections, provided file ownership, conflicts, history and access can satisfy the intended use.
- A canonical backend for evidence and structured knowledge, with Obsidian-compatible views and an explicit path for human edits to become proposed or accepted updates.

For the organisational destination, our current recommendation favours the second alternative. It adds application work but gives a clearer place to enforce source lifecycle and access. This is not yet an accepted architecture decision.

## Obsidian and cloud hosting

The useful deployment split is a local Obsidian application for reading and editing, cloud compute for ingestion and retrieval, and an explicit synchronization or export boundary between them. Azure and GCP can both host backend software and original-source storage. Their availability does not determine which model services may process the material.

Official [Headless Sync](https://obsidian.md/help/sync/headless) allows a server-side vault replica without a remote graphical desktop. It currently requires an active Obsidian Sync subscription and remains open beta. It uses the hosted Sync service, so running the client on Azure or GCP does not move that service into the user's cloud account. A different controlled import/export integration is also possible and would require design and testing.

The choice between a personal Obsidian interface, a browser workspace and both should precede the detailed hosting choice. See [Obsidian and cloud research](obsidian-and-cloud.md) for the official sources and current limitations.

## Evidence corrections and confidence

The [attachment review](alan-watts-evidence-review.md) verified five consequential claims or references. One bibliographic error was found: the supplied Nature link is [Roy et al. on distributed memory engrams](https://www.nature.com/articles/s41467-022-29384-4), rather than the cited Vetere title. The original attachment remains unchanged; this correction is recorded alongside it.

The person-specific simulation percentages are correctly framed in the attachment as relative consistency measures. They do not validate an argument graph or predict the professional system's performance. Neuroscience analogies may inspire modelling questions but do not select a software architecture. Claims of universal hybrid-retrieval superiority also need qualification by workload and evaluation.

## First evaluation questions

Use this research corpus to test whether a future prototype can:

1. Explain which jobs a wiki, ontology, graph, search index and agent context each perform, citing original evidence.
2. Compare graph-based and passage-based retrieval while preserving benchmark limitations and counterevidence.
3. Explain cloud-hosted Obsidian accurately, distinguishing the application, vault, hosted Sync and processing backend.
4. Recover an architectural recommendation together with its premises, qualifications and rejected alternatives.
5. Identify the incorrect bibliography entry and propagate the correction into dependent summaries without changing the preserved original.
6. Distinguish a statement from the attachment, our interpretation and a new proposed application.
7. State which choices are accepted by the user and which remain open.
8. Avoid treating several reports derived from the same paper as several independent confirmations.

A prototype evaluation should trace answers to primary sources, include a held-out source family where possible, and compare against a competitive retrieval baseline under the same conditions. The manual synthesis here can seed that evaluation, but must not become its only answer key or judge.

## Remaining decisions

- Preferred daily interface and whether browser access is important from the first version.
- Approved AI processing destinations and source-specific restrictions.
- Which component owns accepted knowledge and how edits from clients are reconciled.
- Review thresholds, freshness, retention/deletion and performance budgets.

No cloud deployment, Obsidian configuration, private-app connection or ingestion implementation has been performed.
