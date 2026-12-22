# Decision register

Updated 20 December 2026. Current decision summary for the project; [discovery](discovery.md) preserves the interview history. No deployment architecture is yet approved. The Brain store holds every decision and question below as a record (`dec-`, `qst-`); this file stays the human-readable authority and lists the Brain-only entries at the end.

## Recording policy

**Accepted:** explicitly selected or requested by the user. **Working default:** a documented recommendation that can guide discussion, but has not been explicitly selected. **Open:** a consequential unresolved choice. **Superseded:** an earlier choice replaced by a later one. Silence can support recording a working default; it is not equivalent to explicit consent for consequential execution.

The user has authorised registering decisions, lessons, assumptions and other useful outcomes as the conversation proceeds. Routine documentation does not need a second confirmation per entry. Existing document organisation is retained; the attached Compounding Engine has not been installed or deployed verbatim.

## Accepted decisions

**D-001 One unified knowledge base.** Personal use first, then one organisational knowledge base. Cross-project synthesis is fundamental. [ADR 0001](adr/0001-unified-knowledge-across-projects.md). Accepted 28 September 2026.

**D-002 Professional work and learning first.** Personal-life scope is not part of the initial product. Accepted 28 September 2026.

**D-003 Synthesis and execution support.** Both are central outcomes. The first proving task is learning synthesis about The Brain. Accepted 28 September 2026.

**D-004 Automatic routine ingestion with targeted review.** Organise sources and draft knowledge automatically; ask when consequential uncertainty remains. Explicit user decisions can be recorded without asking the user to decide them again. Accepted 28 September 2026.

**D-005 Preserve evidence and expressed reasoning.** Preserve concepts, definitions, claims, arguments, assumptions, context and reusable reasoning patterns; evaluate their usefulness. The user reaffirmed this on 29 September 2026. Biological resemblance is not itself validation.

**D-006 Conversation plus knowledge workspace.** ChatGPT/Claude should support conversational work. The HTML workspace provides knowledge articles, exact-passage citations, original-source viewing, relationships and review. Obsidian is an additional compatible interface, not the only required UI. Accepted 29 September 2026.

**D-007 Original scope excluding video.** Superseded by D-013. The earlier exclusion remains part of the decision history.

**D-008 Hybrid ingestion.** Conversational agents can perform semantic ingestion; services provide durable processing and persistence; background model workers handle appropriate unattended tasks. Both submit compatible, evidence-linked changes. Explicitly accepted 29 September 2026. [ADR 0002](adr/0002-hybrid-ingestion.md).

**D-009 Projects provide orientation and focused work.** Project/folder subsets should remain aligned with the unified system. Persistent instructions and current task context complement access to the Brain. Explicitly accepted 29 September 2026. Cross-subset retrieval was subsequently accepted in D-021.

**D-010 Whole-system improvement.** Define failures, aggregate feedback, investigate causes, evaluate fixes and verify their results. The workspace must expose the investigation. Feedback begins an investigation rather than immediately rewriting the system. Explicitly accepted 29 September 2026.

**D-011 Observable capture boundaries.** Capture supported Brain interactions and declared integrations; do not claim full visibility of unrelated or inaccessible external conversations. Explicitly accepted 29 September 2026.

**D-012 Typed professional records.** Store important values, estimates, phases, activities, definitions, decisions and their basis as structured knowledge, linked to source cells/passages and contextual analysis. The user's 6/10/8 person-day sequence is illustrative, not a real approved estimate. Accepted 29 September 2026.

**D-013 Social links and videos enter scope.** Ingest relevant YouTube, Instagram and X links, including interesting videos, posts and articles, through available authorised methods. Supersedes D-007. Partial capture and inaccessible content must remain visible. Accepted 29 September 2026.

**D-014 Simple ingestion initiation.** A file or link should trigger the appropriate established workflow without the user repeating comparison, extraction and connection instructions. Ask when the system cannot resolve a consequential choice. Accepted 29 September 2026.

**D-015 Reviewable change proposals.** Support traceable changes and review of consequential uncertainty. This does not select GitHub as the storage or review service. Requested 29 September 2026; D-024 subsequently narrows the initial UI to a lightweight personal workflow and D-023 settles the initial release policy.

**D-016 Treat this as a software project.** Maintain roadmap, requirements, documentation and decision history while continuing grilling. Accepted 29 September 2026.

**D-017 Maintain a task/model responsibility registry.** Track AI and deterministic tasks, candidate systems/models, measured fit, fallback and review triggers. Research Jev as a candidate, without assuming it is suitable for every task. Accepted 29 September 2026.

**D-018 Authoritative agent-friendly content and generated artefacts.** JSON, Markdown or another suitable structured/content representation is authoritative for Brain-authored work. Excel, Word and PDF are human-facing generated artefacts. Preserve imported originals as source evidence; their existence does not make generated outputs a second editable authority. Explicitly accepted in Q5 on 29 September 2026.

**D-019 Conditional reusable rules with explicit agreement.** Preserve scoped examples and allow candidate reusable rules; establish applicability and explicit acceptance before treating them as rules. A meeting transcript documenting a properly discussed and agreed team decision can supply that acceptance evidence when attribution and decision authority are clear. Ambiguous statements remain proposals. Q1 accepted 29 September 2026.

**D-020 Missing rationale remains explicit.** Preserve the gap, allow a labelled reconstruction, and ask when the missing basis could materially change the result. Include reasoning behind estimates and decisions when it exists. Q2 and estimate clarification accepted 29 September 2026.

**D-021 Cross-working-set retrieval allowed.** Agents may retrieve relevant information elsewhere in the authorised brain unless the task is explicitly source-restricted. Q3 accepted 29 September 2026.

**D-022 Controlled authority handoff with offline drafts.** The user accepts offline drafts/captures and controlled authoritative-writer handoff initially, instead of independent authoritative writes on both sides of a partition. Hosting, replication implementation and durability targets remain open. Q4 accepted 29 September 2026.

**D-023 Bounded automatic recovery and reviewed releases.** Automate safe recovery, investigation and testing; initially review behavioural/software releases. Knowledge review should be highly automated and involve the user only when needed under the selected policy. Q6 and review clarification accepted 29 September 2026.

**D-024 Low-friction personal change history.** Keep traceable changes and checks without requiring a manual pull-request ritual for every personal update. A fuller team review interface can be phased later. This narrows D-015's initial UI scope while retaining its audit and version semantics. Accepted 29 September 2026.

**D-025 Continue in Claude Code with a documented handover.** The user requested complete documentation and a handover on 4 October 2026. CLAUDE.md and HANDOVER.md provide the receiving session's entry point. This transfer request does not answer the pending local implementation confirmation.

**D-026 OpenRouter/PAL access preference.** The user's latest supplied instructions prefer the official OpenRouter MCP for model discovery, pricing, documentation, calls, comparisons and second opinions. PAL is a justified fallback for unavailable official-server functionality or its specialised review/consultation workflows, using OpenRouter as provider. Authentication, credit or account-policy restrictions must not be routed around. No primary model switch or tool configuration was requested by the handover.

**D-027 Local M1 approved and sequenced as M1a then M1b.** After reviewing BUILD_PLAN.md in Claude Code, the user accepted the recommendation to split M1 (10 October 2026). M1a proves value first: source intake with hashes and passage IDs, claim/argument/definition/assumption records with qualifications and explicit missing rationale, one governed writer with revision checks and receipts, local MCP tools, an HTML source and article view with exact-passage citations, retrieval in a fresh session, a reviewed correction and a fixed evaluation question set. M1b adds hardening: generated XLSX with scoped-change verification, the full per-stage crash matrix, approval invalidation, out-of-band quarantine, the DOCX preview and Project manifests. Every revision carries an authority-generation stamp from the start so M4 is not retrofitted. The full roadmap is unchanged.

**D-028 M1 client is Claude Code or Claude Desktop over local MCP.** ChatGPT is knowingly deferred until a hosted endpoint exists, because local-only transport cannot reach it. Accepted 10 October 2026.

**D-029 A local Git repository is the canonical store for M1.** Canonical JSON/Markdown lives in its own local repository with no remote, published by the governed writer through atomic commits and an expected-revision check. Accepted 10 October 2026 on the condition that a crash test confirms it. This does not select GitHub or any remote.

**D-030 The project curates its own knowledge.** The user agreed on 19 December 2026 that all nine curation gaps found in the project must be fixed: missing registers (risks, components, open questions), no links between entries, stale registers, no detection contract, facts duplicated across files, research stored but not curated, entries that never change state, a hand-written session ledger, and the Brain not holding the project's own knowledge. Curation must happen continually and without being asked.

**D-031 Curation is layered and linked.** Accepted 19 December 2026: registers grouped by purpose (memory, steering, structural), detection of register-worthy moments, and a curation loop. Links between entries must be explicit, connected data (a knowledge graph or equivalent), not prose. The user added two requirements still being designed: a systematic framework for deciding which registers should exist, and a synthesis step that relates entries (conflicts, inferences, supersession).

**D-032 Minimal approval burden for curation.** Accepted 19 December 2026: the user should not approve every captured entry. Entries are registered automatically where possible, based on decisions and conversations, with the user involved only where needed. The exact tiers are being designed.

**D-033 Reuse established blueprints for registers.** Accepted 19 December 2026: where a recognised template exists (the RAID log, decision logs, lessons learned, arc42 for software architecture), the Brain reuses it instead of inventing a register structure.

**D-034 Registers live in the Brain as typed, linked records.** Accepted 19 December 2026: decisions, questions, risks, issues, dependencies, lessons, roadmap items, components and conflicts become Brain record kinds, joined by typed links (implements, delivers, verifies, mitigates, threatens, resolves, blocks, part_of, derived_from and others). Obsidian and the HTML site are generated graph views, not where knowledge lives. Supersedes the earlier suggestion to start registers in Markdown.

**D-035 Approval by consequence.** Accepted 19 December 2026: observations (risks, questions, assumptions, lessons, roadmap candidates, glossary terms, links) are captured automatically; decisions the user states in conversation are recorded as user-stated with the words as evidence; only commitments (changing an accepted decision, reprioritising the roadmap, accepting a risk, deleting, creating a register type) reach the user, batched in a weekly digest; random sampling and an error rate replace per-item approval.

**D-036 Five curation layers.** Accepted 19 December 2026: 0 register framework, 1 registers, 2 capture, 3 synthesis (conflicts, inferences, supersession, duplicates, gaps, patterns), 4 curation loop.

**D-037 Specialised, communicating, evolving agents.** Accepted 19 December 2026: specialist agents (scribe, architect, risk officer, roadmap keeper, researcher, synthesiser, auditor) propose; one governed writer commits. The user added two requirements: knowledge must flow vertically and horizontally between agents, which can message, ask and challenge each other; and the agent architecture itself must evolve, with the system detecting where a new specialised agent is warranted.

**D-038 Start registering this project now.** Requested 19 December 2026: define the registers for this project and populate them from all conversations and existing project knowledge, so nothing more is lost.

**D-039 Spaces and subjects, with knowledge types above packs.** Accepted 19 December 2026, answering most of O-010: spaces own registers and nest (a team, an area, an initiative such as a deal); subjects (clients, products, people, topics) do not own registers but connect spaces; registers are instances of knowledge types (decisions, uncertainty, intentions, know-how, meaning, structure, evidence) and a space type selects which it needs; knowledge moves vertically (lessons recurring in sub-spaces become rules higher up) and horizontally (through shared subjects); agents attach to spaces. Still open under O-010: how registers of a space relate to those of its sub-spaces (answered as a proposal on 19 December), and a worked example such as a sales team.

**D-040 Approvals go stale only when the cited text changes.** Accepted 19 December 2026: a newer version of a source no longer invalidates an approval if the cited passage text is unchanged in the latest version. Content changes, removed text, new evidence and declared policy changes still invalidate approvals.

**D-041 New roadmap adopted.** Accepted 19 December 2026: built work moves into M1; M2 becomes the curation system; then M3 real material intake, M4 meaning and reasoning, M5 reviewed change and improvement (including model routing), M6 local and cloud continuity, M7 multimodal social intake, M8 team pilot. Supersedes the 29 September milestone order in ROADMAP.md.

**D-042 This Brain holds personal material only; Anthropic may process it.** Stated 19 December 2026: this project holds personal material only, so no professional or client information goes in, and sending it to Anthropic is fine. Answers O-006 for Anthropic (Claude Code, MCP, agents). Adding other processors (cloud converters, embedding APIs, Jev) remains a separate choice per provider.

**D-043 Capture hook imports transcripts only.** Accepted 19 December 2026 (G3 option A): an end-of-session hook imports each session transcript into the Brain as a source; register extraction happens in the next session or the curation sweep, so the hook itself uses no model.

**D-044 Absorb the Compounding Engine, do not run it.** Stated 19 December 2026: rather than adopting the skill, read it, keep what is useful for this project and put it into the project instructions and register framework. Supersedes the open adoption question.

**D-045 Restore the reference-skill snapshot.** Accepted 19 December 2026 (G5 option A): restore the preserved Compounding Engine snapshot and save the currently installed skill beside it as a new dated snapshot.

**D-046 An orchestrator with a standing team of sessions.** Accepted 19 December 2026 (G6 option C, refined): one permanent orchestrator session (the user prefers "orchestrator" to "curator") with a fixed set of permanent specialist sessions, which may have their own sub-sessions. The set is a starting point: sessions can be refocused, added or archived over time, but every session stays open until it is archived.

**D-047 Knowledge moves across all space levels.** Stated 19 December 2026: knowledge must be curated and synthesised across every level of spaces and sub-spaces, moving vertically and horizontally, with everything connected across spaces. Refines D-039.

**D-048 Capture through one writer, speaker-accurate transcripts, sealed evidence and an intake guard.** Accepted 20 December 2026 (G8). Four parts:
- The hook only queues transcripts; `brain intake` imports them through the governed writer, so capture is no longer an exception to the one-writer rule.
- The importer labels each turn by who produced it (User, Assistant, Agent message, Context summary). A `user_stated` decision must cite the user's own words: a User turn captured with speaker labels v2, not a line they quoted, or a source the user supplied. The validator enforces this for agent writes.
- Captured transcripts are sealed: each is encrypted with its own key in the macOS Keychain, so erasing one means destroying its key while Git history keeps only ciphertext. Only the user can erase. Material imported before 20 December stays in plain text in history.
- An intake guard redacts secrets automatically and holds material that matches local work terms until the user releases or discards it (backs up D-042).
Refines D-043.

**D-049 Four tracks in parallel, at maximum ambition.** Accepted 20 December 2026 (G10): fix and harden curation; M3 real-material intake in full (pipeline, Docling, spreadsheet adapter, versioned extractions, local semantic search, graded quote matching, support check); a held-out 100-question benchmark on a larger corpus, scored blind every week; a self-running loop (capture wakes the scribe, the orchestrator runs weekly). Standing preference: recommendations should be the most ambitious sound option.

**D-050 No token cap for two weeks.** Accepted 20 December 2026 (G11 option A): run all tracks without a budget cap until 3 January 2027, then decide on a cap using the benchmark results and real spend. Spending approval does not cover downloads or installs, which are asked for separately.

**D-051 Signed approvals for a team.** Accepted 20 December 2026 (G9, option A after the user asked for a design that considers working as a team). Every accept or reject is a statement signed with the reviewer's own key (`ssh-keygen -Y sign`, a passphrase-protected key that agents cannot unlock). Members, their public keys and roles live in the store; changing membership needs a signed approval from an existing owner. Agent identities can propose but never approve, and nobody approves their own proposal. Each space can require more than one approval. Revoked keys keep old approvals checkable. Approvals made before signing started stay valid and are labelled unsigned. Passkey approval in the web view can come later on top of the same signed statements. Answers O-011.

**D-052 Infrastructure is not a reason to hold back.** Stated 20 December 2026: Heavier infrastructure (for example Postgres with pgvector, extra services or dependencies) is acceptable when it measurably improves the Brain. Each new download, processor or service still gets its own explicit approval, and settled storage decisions are changed only through a new decision.

**D-053 Postgres engine plus the auto-ontology pipeline as a rival.** Accepted 20 December 2026 (G12 option A). Git stays the canonical store. Postgres (18, the version the Homebrew pgvector supports) with pgvector becomes the derived search and query engine, rebuilt from Git and disposable like the SQLite index it replaces; it runs as the Brain's own server on port 5433, separate from any other Postgres on the machine. Auto-ontology's conversation pipeline runs locally as a third benchmark arm, and the Brain gains its own statement layer behind the governed writer. The benchmark and BEAM decide which synthesis wins. Downloads approved: Postgres (installed as 18), pgvector, the auto-ontology and auto-ontology-eval code and dependencies, and the BEAM data.

**D-054 Judges and models through the Codex and Claude Code CLIs.** Stated 20 December 2026: use current models rather than the BEAM paper's gpt-4.1-mini, ideally through the Codex CLI or the Claude Code CLI. Benchmark judging and any model calls for evaluation go through those two CLIs.

**D-055 The statement layer may run on real material before it wins the benchmark.** Stated 20 December 2026. Its output stays derived and draft, behind the governed writer, until the benchmark shows whether it helps.

**D-056 "The brain" session is the orchestrator; the former orchestrator session is the publisher.** Stated 20 December 2026. The session titled "The brain" coordinates the team; the session first started as orchestrator (now titled Brain publisher) becomes the publisher, the team's one writer that validates and publishes change files. Refines D-046: the roster changes, the one-writer rule does not.

D-041 to D-047 are dated 19 December 2026: the user answered G1 to G7 in one message sent that evening; the records were written on 20 December.

**D-057 Models by role, adjusted by measured errors.** Accepted 20 December 2026 (G13 option A): Sonnet for the routine roles (publisher, scribe, roadmap-keeper, researcher, risk-officer, architect, hourly scribe task), Opus where judgement is the job (orchestrator, auditor, decision-keeper, synthesiser). The orchestrator reviews the map weekly against the auditor's error rate per specialist. Sessions batch messages, end no-op wake-ups in one line and keep context small. Details in docs/curation/session-team.md.

**D-058 Ironclad approvals, scheduled in M5.** Accepted 20 December 2026 (G15 option A): approvals will cover the record, its cited passages, every record it depends on and the policy version; verify runs on every publish; a red-team agent and an independent second checker test approvals continuously. Placed in M5 and required before M8 lets anyone else approve. Switching on signed approvals (D-051) stays the user's step now.

**D-059 An architecture drivers register.** Accepted 20 December 2026 (G16 option A): goals, requirements, quality attributes and constraints as linked records, each with its origin and a measurable check where possible; every architecture decision cites its drivers and the options weighed. Next step in M2.

**D-060 A compiled wiki in M4.** Accepted 20 December 2026 (G17 option A): readable, cited pages per concept, subject and space, synthesised from records and statements and regenerated on change, with answers filed back as cited articles.

**D-061 Fable decides on EmbeddingGemma 2.** Stated 20 December 2026: Fable reviews replacing bge-small with Google's EmbeddingGemma 2 (the model DigUp runs locally); if Fable recommends it, it is adopted. The benchmark run of 20 December stays on bge-small for both arms.

**D-062 The Brain owns its semantic layer over structured data.** Accepted 20 December 2026 (G18 option A): rather than running auto-ontology beside the Brain, adopt its essence inside it. Spreadsheets and databases become sources; concepts, metrics with SQL, table mappings and join paths become records behind the governed writer and signed approvals; a query tool answers with SQL plus the Brain's reasons. Spreadsheets in M4, team databases in M8, informed by the benchmark of 20 December.

**D-063 Automatic source feeds.** Accepted 20 December 2026 (G19 option A): personal sources are registered once as feeds and ingested automatically through the intake queue, guard, sealing and governed writer, starting with the sources the user actually uses. Personal accounts only under D-042. Added to M3.

**D-064 A control panel for the whole system.** Stated 21 December 2026: a panel to see and configure every part of the Brain, growing by milestone. It starts as a local panel in M3 (feeds, intake guard and held items, review queue with signed approvals, scheduled runs, the session team and models, engines, health), adds policy settings in M5, runs hosted in M6 and gains team administration in M8. Every configuration change is a record published through the governed writer, signed where consequential; the panel never bypasses the writer.

**D-065 EmbeddingGemma 2 A/B test, later.** Stated 21 December 2026: following Fable's verdict (adopt after an A/B test on the benchmark), install llama.cpp and run the test in M3, with the adoption rule fixed in advance in docs/research/embeddinggemma-decision-2026-12-20.md.

**D-066 Absorb icm-architect as the shape of generated space workspaces.** Accepted 21 December 2026 (option B of the review): the store stays canonical; a workspace generator per space, session contracts with one check each, the walk test, folder-feed triage and three ported mechanisms, placed M2 to M8 as in docs/research/icm-architect-review-2026-12-20.md. The skill is not installed (as D-044).

**D-067 Port paper-orchestra's research pattern, not its code.** Accepted 21 December 2026 (option B): research plan records with refuting searches, verified intake, closed evidence packs, sentence-level support and monotonic acceptance, plus evaluation upgrades now (both-orders judging, must-have recall). Placed M2 to M5 as in docs/research/paper-orchestra-review-2026-12-20.md.

**D-068 Adopt Unity Catalog's design now, integrate at named milestones.** Accepted 21 December 2026 (option B): access vocabulary and patterns in the schema design (M2, M3), concept layer and exports aligned (M4), storage pattern as input to O-012 (M6), two-way integration (M8). The server is not run. See docs/research/unity-catalog-review-2026-12-20.md.

**D-069 First automatic feeds: Gmail and Calendar.** Stated 21 December 2026: feeds are set up in the control panel; Gmail and Calendar are fine to start with; Granola is not wanted. Personal accounts only (D-042).

**D-070 Unity Catalog's UI as a starting point for the Brain's UI.** Stated 21 December 2026: Unity Catalog's web UI (React 18, Ant Design, React Query; Apache-2.0) is reviewed before the M3 control panel is built, and its patterns or code are reused with attribution where they fit, for the control panel and the Brain's user interface generally. Refines D-064 and D-068; the earlier Unity Catalog review did not read the UI.

**D-071 A deep review of OB1.** Stated 21 December 2026: Open Brain was only surveyed on 28 September 2026 (its core server and the Agent Memory schema documentation, in docs/research/systems-landscape.md), and the 19 December blueprint research skipped it. A deep, code-level review of the current repository and its modules is added to M2, in the format of the 20 December reviews.

**D-072 A use-case alignment sprint is the next step.** Accepted 21 December 2026 (G20 option A): the Brain is a means to several ends, so its design is to be derived from named use cases. Before any new feature: a signed-off definition, audiences now and later, 10 to 15 ranked use cases with measurable good results, derived requirements and quality targets, traceability of every decision and component, unanchored work parked, the benchmark re-aimed and the deck rebuilt. The deck is not held back meanwhile: it already shows candidate use cases, marked as candidates.

**D-073 A root cause analysis of the first benchmark, with Fable.** Stated 21 December 2026: a next step, not now. A deep troubleshooting, together with Fable, of why the first full benchmark gave these results, and why the structured Brain did not clearly beat plain files and lost in some areas. It includes ablations that measure what each component adds over a simpler baseline. Scope widened the same day: the analysis also reviews the whole architecture against the simplicity principle (D-074), asking of every component whether it contributed. The user's working hypothesis, to be tested rather than assumed: the architecture is sound and the complexity added has not made results worse; the gap is in implementation and in how the components are tuned to work together.

**D-075 No benchmark maximising.** Stated 21 December 2026: improvements must generalise, not fit the test. Tuning uses a separate development set; the held-out questions are touched only to report; held-out questions are refreshed after they have informed changes; results on the agreed use cases, BEAM and the user's real tasks count alongside the benchmark; a change that helps the benchmark but has no reason to help real use is rejected.

**D-074 Simplicity principle: complexity must earn its place.** Stated 21 December 2026: start from the simplest thing that could work; every design decision names the simpler alternative and the evidence that it is not enough; each component's lift is measured against a baseline without it, with plain files as the permanent simple baseline; prefer removing to adding. Refines D-049 and D-052: ambition is about outcomes, not machinery. Written into CLAUDE.md so every session applies it.

**D-076 Publish through a separate public repository.** Accepted 21 December 2026 (G21 option A): this repository stays private as the working archive. A separate public repository is built from a cleaned export with a fresh history, licensed Apache-2.0 with a NOTICE file, scanned for secrets and identifying details, created private first and made public only when the user decides, possibly after the use-case sprint (D-072). An allowlist export script keeps the two from mixing. Creating the GitHub repository and making it public remain the user's steps to approve.

**D-077 Public repository details.** Stated 21 December 2026: the repository is named "the brain" (the-brain) on the user's personal GitHub account, never an organisation account; only a high-level roadmap is published, so BUILD_PLAN.md and the detailed ROADMAP.md stay private; the deck is not published in the repository; the private sample document stays out and its tests skip; the workflow snapshots and reference skills stay out for now; the code of conduct names the user as the contact, with their email address. Refines D-076.

**D-078 The definition (use-case sprint U1).** Accepted 21 December 2026 (U1 option A): "The Brain is my evidence-first memory for work and learning. It captures what I read, watch, discuss and decide, keeps it current and connected, and gives me and my AI assistants trustworthy answers and a head start on new work, each answer traceable to its source. It is built so it can grow into a team's, and then an organisation's, shared memory."

**D-079 Who it serves (use-case sprint U2).** Accepted 21 December 2026 (U2 option A, refined): the vision for the project and the repository is an organisational brain; today it is for the user's personal use only (D-042), with a team pilot (M8) and then the organisation as the path in the roadmap. Use cases are ranked for the user first; team and organisation use cases are collected and marked as vision.

**D-080 Six representative use cases, not the only ones (use-case sprint U3).** Accepted 21 December 2026: winning a large proposal or bid; delivering a large software or systems project, product management included; running a consulting or advisory engagement; long-running client and account relationships; onboarding a new hire; onboarding a new customer. They are organisational, end-to-end scenarios, not single actions. The system must meet their needs, but they illustrate, not bound, its purpose: the design must stay general and work for other use cases too (for example compliance, research programmes, incident learning, strategy, and one person's own working knowledge). Fable reviews design work for this line: shaped by the six, never fitted to only them.

## Proposed direction and open decisions

**O-001 Laptop and cloud replication.** Authority behaviour partly closed by D-022: controlled handoff and offline drafts selected. The desired near-immediate cloud continuation remains. Host, active replica implementation, durability acknowledgement and recovery targets are unresolved deployment choices. A writable replica is distinct from a backup.

**O-002 Estimate reuse.** Closed by D-019. Retained for question history.

**O-003 Project subset boundary.** Closed by D-021. Retained for question history.

**O-004 Missing historical rationale.** Closed by D-020. Retained for question history.

**O-005 Authority for spreadsheet changes.** Closed by D-018. Brain-authored artefacts are generated from canonical agent-friendly content. Imported originals remain preserved evidence; editing an exported artefact does not silently overwrite canonical state.

**O-006 Processing destinations.** Partly answered: answered for Anthropic by D-042 (personal material only); still open for every other processor (cloud converters, embedding APIs, Jev), decided per provider. Original question: Which sources may reach which cloud models or local processors? Existing GCP/Azure accounts and interest in ChatGPT/Claude do not settle every source-specific rule. No new processor or credential has been configured.

**O-007 Change authority.** Initial system-release policy closed by D-023 and personal review friction narrowed by D-024. Routine capture/drafting and deterministic validation are automatic; consequential ambiguity is reviewed. Detailed operation classes will be encoded and tested in the implementation plan without silently expanding accepted authority.

**O-008 Performance and recovery targets.** Establish acceptable search/enrichment lag, latency, review burden, cost, replication loss window, recovery time and degraded-mode behaviour from the first workload. No numeric commitments yet.

**O-012 Canonical storage at team scale.** Raised 20 December 2026: Git is durable and inspectable but lacks per-space access control and strains with many writers and large originals. Options: keep Git, Git plus a large-object store, or a hash-chained event log in Postgres behind the same governed writer. Decide at M6, re-check before M8, informed by the Unity Catalog review.

**O-009 Video capture depth and retention.** Determine permitted original-media retention and when captions/audio alone are sufficient versus requiring visual analysis. Proposed default: inspect available modalities, record coverage and escalate consequential gaps; never silently call incomplete capture complete.

**O-010 Knowledge entity model.** Raised 19 December 2026. Registers apply to some entity, but which? "Project type" is too narrow for organisational knowledge (a sales team holds more than projects). Open: what the entities are (for example functional areas, initiatives, clients, products, people), how they are defined, connected and nested, which register packs each entity type gets, and what layers sit above them. The user asked to reason at team level first, not the whole organisation. Mostly answered by D-039 and refined by D-047; still open: how a space's registers relate to those of its sub-spaces, and a worked example such as a sales team.

**O-011 Team-capable approvals.** Answered by D-051. Raised 20 December 2026 (G9): the user rejected a single-user Touch ID signing design because it does not consider working on the project as a team. Needed: approvals that are provably made by a named human, work for several people with roles and quorums per space, keep agents unable to approve, and survive key loss and member changes. Until answered, review attribution still uses the operating-system user name.

## Working defaults

**WD-001 Stable identities and versioned evidence.** Proposed across storage options so citations survive renames and new source versions. Exact representation and passage schemas remain design work.

**WD-002 Versioned context packages.** A Project receives orientation, selected knowledge and a manifest with stable IDs, revisions, access scope and freshness. Generated files and editable user notes have separate ownership.

**WD-003 Semantic change requests.** Proposed changes show structured before/after, rationale, evidence, affected dependants, checks and rollback/repair. Text diffs alone are insufficient for entity merges or estimate changes.

**WD-004 Required supporting context.** Material conclusions retrieve their definitions, decision basis, assumptions, qualifications and counterevidence before reuse. Traversal is task-directed and bounded; the system states missing basis or incomplete coverage.

**WD-005 Bounded automatic recovery.** Retry safe repeatable work, reconcile jobs and rebuild disposable indexes under standing rules. Do not infer permission for consequential semantic changes or production releases.

**WD-006 Central governance for every mutation.** The user proposes a custom MCP and deterministic enforcement layer. Recommendation: all client writes use one governed transaction service that atomically validates base revision, permitted paths, policy and source references while committing content plus change records. MCP, HTML and background jobs share it. Direct canonical file writes by ordinary agent workers are blocked or quarantined, not silently trusted.

**WD-007 Central policy with scoped Project context.** Projects inherit the Brain's current rules. A local manifest describes scope, versions and task context and references the central policy version; it cannot override global controls. Trusted governance is enforced server-side and at storage boundaries, not solely by instructions in files.

**WD-008 Deterministic artefact builds.** A targeted canonical change drives pinned templates/renderers. Validate semantic diffs and allowed downstream changes, then inspect generated content and layout. JSON alone is not a correctness guarantee; imported document fidelity and generated output fidelity remain separate checks.

**WD-009 Local M1 can precede cloud selection.** Build and test the governed canonical store, generated artefacts, evidence views, trace receipts and one supported local integration without selecting a new cloud service. Remote access and cloud continuation remain later deployment gates, not claims about this milestone.

## Other recorded decisions and questions

Recorded in the Brain without a D-, WD- or O-number. Listed here so this register stays complete; IDs are Brain record IDs.

Accepted, stated by the user:

- **dec-accept-decision-records-batch.** Accept the Brain records for D-005, D-008, D-018, D-019 and D-020 in one batch. 11 October 2026.
- **dec-commit-m1a-locally.** Commit M1a as one local commit with no remote (0f9849e). 11 October 2026.
- **dec-start-m1b.** Start M1b before the usefulness test was run. 11 October 2026.
- **dec-commit-m1b.** Commit M1b as one local commit (05d7f62), completing M1. 11 October 2026.
- **dec-arithmetic-in-code.** Keep arithmetic in deterministic code, not in models. 29 September 2026.
- **dec-grilling-mode.** Continue the design discussion in grilling mode without reopening settled decisions. 29 September 2026.
- **dec-no-tables-mobile-prose.** Write for the user in prose and lists, not tables, unless asked. 29 September 2026. Also the convention cnv-prose-not-tables-on-mobile.
- **dec-register-unopposed-recommendations.** Recommendations the user does not object to may be registered as revisable working defaults. 29 September 2026.
- **dec-blueprint-research.** Run a deep multi-agent research sweep for existing blueprints. 19 December 2026.
- **dec-entity-model-team-level-first.** Reason about the entity model at team level first (see O-010). 19 December 2026.

Working default:

- **dec-python-stack.** Python, without outside libraries, is the implementation stack for the local Brain. 10 October 2026.

Open questions:

- **qst-codex-transcript-sources-index.** Add the saved Codex transcript to the sources index? Raised 4 October 2026.
- **qst-claude-desktop-config.** Provide a Claude Desktop configuration for the local MCP server? Raised 10 October 2026.
- **qst-access-fields-now.** Add owner, access and sensitivity fields to records now? Raised 19 December 2026.
- **qst-databricks-project-identity.** Which Databricks project did the user see? Raised 19 December 2026.
- **qst-deletion-with-git.** How does deletion work with a Git store and full history? Raised 19 December 2026.
- **qst-embedding-source.** Where does semantic search get its embeddings? Raised 19 December 2026.
- **qst-first-generated-views.** Which generated human views come first? Raised 19 December 2026.
- **qst-mcp-access-identity.** Whose access do the MCP tools act with? Raised 19 December 2026.
- **qst-next-step-after-research.** Work through the raised decisions, or start the ingestion pipeline? Raised 19 December 2026; possibly answered in practice by D-041, awaiting confirmation.
- **qst-record-id-style.** Readable or opaque record IDs? Raised 19 December 2026.
- **qst-taxonomy-change-autonomy.** How much taxonomy change may happen without the user? Raised 19 December 2026.
- **qst-taxonomy-record-kind.** Is the taxonomy a store object or a record kind? Raised 19 December 2026.
- **qst-versioned-extractions.** Keep first extractions frozen and add versions when re-processing? Raised 19 December 2026.
