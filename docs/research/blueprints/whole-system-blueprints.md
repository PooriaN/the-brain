# Whole-system blueprints: LLM wikis, agent memory layers and company brains

Research date: 19 December 2026. Status: research evidence and proposals, not an accepted decision. Nothing here changes [docs/decisions.md](../../decisions.md), the store or the code. No found software was installed, cloned or run.

This report extends [systems-landscape.md](../systems-landscape.md) (28 September 2026) and [x-discussion.md](../x-discussion.md). It covers end-to-end blueprints for the whole concept. Sibling reports in this folder go deeper on single elements: [ingestion-pipeline.md](ingestion-pipeline.md), [ontology-induction-and-governance.md](ontology-induction-and-governance.md), [information-architecture.md](information-architecture.md), [confidence-and-escalation.md](confidence-and-escalation.md), [organisational-knowledge.md](organisational-knowledge.md) and [github-building-blocks.md](github-building-blocks.md). Nate B Jones' OB1 is covered in organisational-knowledge.md and the September landscape, so it appears here only in the catalogue.

## Method and evidence labels

- About 70 repositories were screened through `gh search repos` and `gh api` (stars, last push, licence read on 19 December 2026). 40 were opened at README level or deeper. 17 were read at file level: schemas, prompts, validators, write paths.
- About 45 guidance documents, specs, papers and practitioner reports were opened. Four parallel research passes collected notes; this report consolidates them.
- X search through the read-only CLI worked for one batch of queries, then returned HTTP 429 for the rest of the day. X coverage is therefore a small sample.

Labels:

- **[Code]** the file was read in the repository on 19 December 2026. This verifies what the code says, not that it behaves that way at runtime.
- **[Doc]** the maintainer's own spec, design doc or README. Not checked in code.
- **[Claim]** vendor marketing, self-reported numbers, paper abstracts read without the full text, or practitioner anecdotes.
- **[Inference]** our reasoning for The Brain, not a statement by any source.

Stars are reported as a popularity signal only. Several projects gained tens of thousands of stars in months; none of that says anything about correctness.

## Summary of findings

1. **The Karpathy LLM Wiki pattern became the de facto blueprint in 2026, and almost every implementation builds the same thing.** The common shape is `raw/` (immutable) plus `wiki/` plus a schema file plus `index.md` plus `log.md`, with page types source, entity, concept, comparison, query and overview. The gist itself has one revision (4 April 2026) and says nothing about claim-level provenance, typing, concurrency or write governance. [Code and Doc across 15 implementations]
2. **Typing is page-level almost everywhere.** Only three LLM-wiki projects keep claim records (claude-obsidian, vouch, swarmvault). No project surveyed has arguments, assumptions, requirements, estimates or rules as record types. The Brain's typed-record layer is ahead of the field, and therefore unproven by anyone else. [Code]
3. **No surveyed project has stable passage IDs.** Provenance ranges from a page-level `sources:` list (most projects, including the most-starred nashsu/llm_wiki) to line-range footnotes, verbatim-value checks, and vouch's `{locator, quote, span hash}` evidence records. The Brain's passage ID plus source hash design is the strongest seen; vouch's quote and span-hash fields are worth adding as a re-check path. [Code and Doc]
4. **Every serious project moved governance out of prompts and into code.** claude-obsidian (17k stars) has a 5,500-line transaction core with `expected_hashes`, a durable journal, plan approval hashes and a claim-ledger validator. Its docstring records that its page-type vocabulary had drifted across four places before being declared once in code. [Code]
5. **Two independent projects converged on The Brain's write model.** claude-obsidian (single orchestrator applies draft bundles from read-only workers) and vouch (agents only propose; mechanically verifiable claims auto-approve; the rest queue; pending items are invisible to retrieval). Neither publishes quality results on a real corpus. [Code; vouch Doc]
6. **The biggest memory library stopped overwriting facts.** mem0 OSS v3 is add-only: `add()` returns only ADD events and changes are recorded in the new memory's text. Graphiti 1.0.1 (17 December 2026) invalidates rather than deletes, with two time axes. Cognee added an opt-in hash-chained provenance ledger with source quotes and offsets. The industry is moving toward The Brain's preserve-and-supersede stance. [Code]
7. **The most complete open governance model is in an organisational harness, not an LLM wiki.** AgentBull/open-ankole (derived from GBrain) splits claims into bitemporal **Facts** and attributed **Takes** with resolution and Brier calibration, puts an `audience_scope` on every claim, uses append-only page versions with expected-hash writes, and sends every schema suggestion and entity merge to an operator. [Code and design doc]
8. **Google published a formal spec of the pattern.** The Open Knowledge Format (OKF v0.2, July 2026) defines keyed footnotes into `sources[].id`, separates `generated {by, at}` from `verified [{by, at}]`, derives trust tiers from that (only `human:` actors count as human-reviewed), and deliberately stores no credibility score. Several projects already import or export it. [Doc]
9. **Vendor guidance now matches The Brain closely.** Anthropic's "components of agent memory" (6 November 2026) reports that several agents writing one shared page kept 41 of 57 facts while one page per contract with verbatim quotes kept 57 of 57, and that wiki plus search beat either alone. Microsoft's "governed memory state" blueprint says "extraction is not authorization" and checks every write deterministically. [Doc, numbers checked against page HTML]
10. **The academic signal in late 2026 favours preserving disagreement and enforcing provenance.** Surfacing the ranked conflict set beat picking a winner (+0.34 F1, attack success 22 to 7 of 122). Provenance labels shown to the model but not enforced still let planted items drive wrong actions in two of six models; runtime-enforced labels drove that to zero at a 3 to 14 point autonomy cost. [Claim, abstracts]
11. **Practitioner failure reports are consistent.** Deletions never propagate, index files break between a few hundred and a few thousand pages, tags explode (662 tags after three months in one report), pages keyed to volatile code paths die, and the "file answers back" step that makes the pattern compound rarely runs (once in four months at mediforce, which retired its wiki). [Doc and Claim]
12. **No benchmark measures what The Brain cares about.** LoCoMo and LongMemEval do not test supersession, provenance fidelity or correction propagation; one public audit found 99 of 1,540 LoCoMo answers wrong; judge choice alone moves scores 2 to 8 points. Every headline vendor score is self-reported and mutually disputed. [Claim]
13. **Organisational blueprints all attach permissions to records.** Onyx, TencentDB Agent Memory, open-ankole, Graphiti 1.0, Notion, Dust and Microsoft all scope at the record or document level. The Brain's single local repo has no per-record scope yet; this is a pressure point before the organisational phase, not a defect in M1. [Code and Doc]
14. **Nobody solves the whole problem.** No surveyed system combines passage-level provenance, typed reasoning records, governed single-writer commits, correction propagation to dependants, per-record access scope and a published evaluation on real material. Each piece exists somewhere; the composition does not.

## The top 10, compared

Selection criterion: closeness to The Brain's whole-system design (preserved evidence, typed records, governed writes, review, maintained synthesis), not popularity. Each entry uses the same headings.

### 1. Karpathy LLM Wiki gist (the reference pattern)

- **Source:** https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f. One revision, 4 April 2026. About 1,190 comments.
- **What it is:** an idea file, not software. Three layers (immutable raw sources, LLM-maintained wiki, schema file) and three operations (ingest, query, lint), plus `index.md` and an append-only `log.md`.
- **Ingestion, ontology, IA, review:** sources admitted individually with human involvement; no ontology beyond page conventions; flat wiki with an index; review is "possibly with humans in the loop reviewing updates" for business use.
- **Maturity and evidence:** the author reports the index approach works "at moderate scale (~100 sources, ~hundreds of pages)". No benchmark. [Doc]
- **Notable comments [Claim]:** index files break past a few hundred to a few thousand pages; "persistent errors" and "false coherence" accumulate; last-write-wins destroys context with several writers; concept deduplication is "the hardest part"; one commenter (duct-tape-and-markdown/freelance) stores a source hash per proposition and marks it stale on mismatch, which is The Brain's design.
- **Copy:** source and synthesis separation; ingest, query and lint as named operations; the append-only log.
- **Avoid:** relying on an index file for retrieval; treating saved answers as evidence.
- **Contradicts our design:** no. The Brain is a hardened version that fills its gaps (claim provenance, typed records, write governance, concurrency).

### 2. AgriciDaniel/claude-obsidian

- **Source:** https://github.com/AgriciDaniel/claude-obsidian. 17,217 stars, last push 17 December 2026, MIT.
- **What it is:** a Claude Code plugin with a Python core over an Obsidian vault. Skills for ingest, query, lint, save, research and folding.
- **Architecture [Code]:** `inbox/` (never auto-deleted); `.raw/` content-addressed by SHA-256 with `.raw/.manifest.json`; `wiki/{sources,entities,concepts,questions,canvases}`; `wiki/hot.md` (bounded recent context); `wiki/meta/ledgers/{source-ledger.json, claim-ledger.json}`; `.vault-meta/` for locks and journals.
- **Write path [Code, `transaction.py`]:** one logical mutation is one bundle with `operation_id`, `expected_hashes` per path (null means must not exist), declared sha256 per write, a durable journal, atomic per-file replace, deterministic rollback and `transaction recover`. `inspect` returns an `approval_sha256` binding plan, vault identity and bytes; `apply --approved-plan-sha256` refuses if anything changed. Parallel workers only return draft packets; one orchestrator applies. The docstring states that multi-file updates cannot be truly atomic on common filesystems.
- **Ontology [Code, `page_schema.py`]:** `PAGE_TYPES` and `PAGE_STATUSES` declared once, with a test that docs and code agree. Statuses include provisional, contested, superseded and deprecated.
- **Claim ledger [Code, `ledgers.py`]:** sources carry `authority` (official, primary, secondary, community, synthetic, unknown), `independence_key` and refresh dates. Claims carry `risk`, `assessment`, `confidence`, evidence `{source_id, relation: supports | contradicts | context, locator}`. The validator enforces that an accepted claim needs fresh, active, non-synthetic support; a high-risk accepted claim needs two independent sources; accepted claims with contradicting evidence need adjudication notes; "do not silently select a winner".
- **Evaluation [Code]:** offline retrieval eval with labelled queries including negative cases, adversarial prompt fixtures, about 113 test files. "Configured" is distinguished from "verified".
- **Gap:** evidence locators are free text; no passage IDs; Git is an optional checkpoint, not the commit mechanism.
- **Copy:** the ledger rules as validator code; `authority` and `independence_key` on sources; one code declaration of record types with a doc-parity test; plan approval hashes for human-reviewed changes; read-only lint whose repairs are separate proposals.
- **Avoid:** free-text locators.
- **Contradicts our design:** it chose a journaled transaction over Git and says so honestly. Our "atomic Git commit" is atomic at the ref update; working-tree writes before it are not. The Brain should state that limit and keep its crash-recovery test.

### 3. vouchdev/vouch

- **Source:** https://github.com/vouchdev/vouch. 69 stars, last push 23 August 2026, MIT. PyPI `vouch-kb`.
- **What it is:** a knowledge base where agents propose and a gate decides, with MCP, a JSONL tool server, a CLI and a web console.
- **Data model [Doc, SPEC.md]:** a Source id is the sha256 of captured bytes. Evidence is `{id, source_id, locator (L10-L20, t=00:14:23, #sec-3), quote, hash of quoted span}`. A Claim is one sentence with `type` (fact, decision, preference, workflow, observation, question, warning), `status` (working, actionable, stable, contested, superseded, archived, redacted), non-empty `evidence[]`, `supersedes`, `superseded_by`, `contradicts`, `scope`, `approved_by`.
- **Governance [Doc]:** an uncited claim is a validation error; supersession is directional and acyclic; contradiction is symmetric; proposals can only create, never mutate; mutations go through audited lifecycle methods; the approver must differ from the proposer; `proposed/` is gitignored and `decided/` committed; an append-only audit log.
- **Review [Doc]:** claims whose quote verifies at a byte offset in the source auto-approve by default; everything else waits. Pending items cannot be retrieved. Compiled topic pages are drafted only from approved claims and every citation is checked mechanically.
- **Maturity:** small, incubated by a crypto subnet that invites "mining" retrieval strategies. Spec read, code not read.
- **Copy:** quote plus span-hash on evidence; mechanical citation check as a precondition for acceptance; auto-approve what is mechanically verifiable and queue the rest; keep pending records out of retrieval.
- **Avoid:** making every change wait for a second human in personal use.
- **Contradicts our design:** no. It is the clearest existing implementation of "review only consequential ambiguity" with a mechanical rule for what skips review.

### 4. atomicstrata/llm-wiki-compiler

- **Source:** https://github.com/atomicstrata/llm-wiki-compiler. 2,334 stars, last push 19 December 2026, MIT. v1.6.0.
- **What it is:** a compiler CLI, SDK, MCP server and local viewer. Sources in, typed wiki pages out, in a two-phase compile (extract concepts across all changed sources, then generate) so merges are order-independent.
- **Source contract [Doc]:** required `title`, `source` (stable URI such as `repo@sha:path`), `ingestedAt`; SHA-256 per file for incremental compile.
- **Provenance [Doc]:** paragraph `^[file.md]` and claim `^[file.md:42-58]` line-range citations; lint errors on missing files or impossible ranges. Fragile if a source is re-extracted.
- **Ontology [Doc]:** optional `.llmwiki/profile.json` declares entity types, field contracts, typed relations with endpoint roles, lifecycle state machines and gated states that require evidence fields. "Enforced by the runtime, not left as prompt conventions"; invalid writes fail closed. Templates are signed and contain config only.
- **Review [Doc]:** pages auto-held when confidence, contradiction, schema or provenance rules trip; approval re-plans against the current profile; connector candidates pin a draft content hash so the approved body is the reviewed body.
- **Evaluation [Code tree, Doc]:** `llmwiki eval` reports citation coverage and claim-level citation rate; `scripts/evidence-benchmark/` compares wiki-only, wiki-plus-source and direct-source arms and classifies failures as compile_miss, selection_miss or answer_miss. Synthetic fixture only. The README says its proof command "does not verify how large a wiki you can build".
- **Copy:** the failure taxonomy for our own evaluation; config-declared record types with runtime enforcement; draft content hash pinning on approvals.
- **Avoid:** line numbers as the only locator.
- **Contradicts our design:** no.

### 5. AgentBull/open-ankole (GBrain-derived company brain)

- **Source:** https://github.com/AgentBull/open-ankole. 235 stars, last push 16 December 2026, Apache-2.0. Claims production use.
- **What it is:** a self-hosted agent harness for Slack, Teams and Lark with a shared company brain. Elixir control plane, Rust kernel, Postgres.
- **Knowledge unit [Code, `claim.ex`]:** a Claim is a **Fact** or a **Take**, with disjoint field families enforced by a database check. Facts are bitemporal (`valid_from`, `valid_until`, `expired_at`), have a closed kind list, confidence on a 0.05 grid and `superseded_by`. Takes are predictions or judgements with a holder, weight and a resolution lifecycle feeding per-holder Brier calibration.
- **Storage [Design doc]:** pages with append-only versions carrying author and content hash; chunks, claims, timelines, typed links, aliases, contradictions, schema packs, schema suggestions and merge suggestions.
- **Ontology [Design doc]:** schema packs (general plus industry) materialise into tables; agents consult a vocabulary before inventing names; a background "dreaming" phase proposes schema promotions; **an operator decides**. Merge suggestions never auto-merge.
- **Permissions [Design doc]:** every claim and markdown audience block has `audience_scope` = world, group or principal, checked twice: can the asker reach it, and can everyone who will see the reply reach it.
- **Concurrency [Design doc]:** writes carry an expected content hash; relearning a source expires the previous revision's facts in the same transaction; failed extraction rolls back so the source fingerprint does not advance.
- **Review:** facts enter without human approval; contradictions open triage rows; schema and merges need an operator.
- **Copy:** the Fact and Take split (our estimates and assumptions are Takes with a holder and a later resolution); expiring a source's facts in the same transaction as its re-ingest; the two-boundary access check; operator queue for schema and merges.
- **Avoid:** a heavy runtime for the personal phase.
- **Contradicts our design:** it attaches access scope to every claim; The Brain does not yet. Decide this before the organisational phase.

### 6. getzep/graphiti (and the Zep service)

- **Source:** https://github.com/getzep/graphiti. 33.7k stars, last push 18 December 2026, Apache-2.0. Version 1.0.1 released 17 December 2026.
- **What it is:** a framework for temporal knowledge graphs over Neo4j, FalkorDB or Neptune.
- **Units [Code, `nodes.py`, `edges.py`]:** `EpisodicNode` holds raw episode content and a reference time. `EntityEdge` is the fact: `fact` sentence, `episodes` (supporting episode ids), `valid_at` and `invalid_at` (world time), `created_at` and `expired_at` (system time), typed attributes.
- **Conflict logic [Code]:** an LLM flags duplicates and contradictions; a deterministic rule then sets the old edge's `invalid_at` to the new `valid_at` and stamps `expired_at`. Nothing is deleted. The contradiction prompt is now conservative: recency, progress updates or activity facts never contradict an ownership fact; a changed qualifier (engineer to senior engineer) does.
- **Ontology [Doc]:** prescribed Pydantic entity and edge types with hierarchies, or learned untyped.
- **Access:** 1.0 makes `group_id` mandatory on every read and write; tenancy and access control are left to the user.
- **Gaps:** provenance stops at the whole episode, not a passage; entity summaries are rewritten in place without history; no human review hook.
- **Copy:** two time axes on records; invalidate-not-delete; the contradiction prompt's examples as test fixtures for our own conflict detection.
- **Avoid:** episode-level provenance; silently rewritten summaries.
- **Contradicts our design:** no.

### 7. topoteretes/cognee

- **Source:** https://github.com/topoteretes/cognee. 34.1k stars, last push 19 December 2026, Apache-2.0.
- **What it is:** an agent memory SDK: add, cognify (chunk and extract to graph plus vectors), search, plus an `improve()` self-improvement loop.
- **New since September [Code]:** an opt-in provenance ledger in W3C PROV-O style with `source_quote`, `source_location`, `supersedes`, `previous_version_id`, `valid_from`, `valid_until`, `invalidated` and a hash chain, with HMAC-signed chain heads written outside the database so a rewritten database is detectable. An edge-evidence table links each graph edge to the chunk that produced it.
- **Conflict review [Code]:** `improve()` writes `FactConflict` records `{about, attribute, kind: time_varying | fixed, current[], superseded[], conflicting[]}`. Its validator rejects any id the model was not shown. Facts are classified, not deleted.
- **Ontology [Code]:** OWL or RDF via rdflib, with fuzzy matching of extracted names to classes; or a user Pydantic graph model; otherwise LLM-induced.
- **Access [Code]:** both tenant capabilities and dataset permissions are a union of grants with no deny. This settles the September open question.
- **Gaps:** the ledger is off by default; graph nodes are still upserted by identity merge.
- **Copy:** the conflict record shape, where `fixed` attributes with two values route to human review and `time_varying` ones supersede; reject model output naming ids it was not shown; external anchoring of the audit chain as a later hardening.
- **Avoid:** union-only access if redaction is ever needed.
- **Contradicts our design:** no.

### 8. basicmachines-co/basic-memory

- **Source:** https://github.com/basicmachines-co/basic-memory. 5.0k stars, last push 18 December 2026, AGPL-3.0 (copy designs, not code).
- **What it is:** local Markdown knowledge base, SQLite or Postgres index and MCP server, with a hosted option. The closest file-first design to The Brain.
- **Format [Doc]:** frontmatter with a stable `permalink` that survives moves; observations `- [category] content #tag (context)`; relations `- relation_type [[Target]]`; optional Picoschema validation in `warn` or `strict` mode.
- **Locks [Doc]:** `locked: true` makes API and MCP writes fail with HTTP 423. Agents can lock but cannot unlock; only a vouched human can, and only in a save that changes nothing else.
- **Citations [Doc]:** the agent supplies only a page locator; trusted code builds the link. A page map with code-point offsets and a SHA-256 of the extracted text is checked before a span resolves; rewritten text is rejected.
- **Conflict recovery [Doc]:** writes check the expected checksum; on an external change it refuses, keeps both versions and leaves the merge to a person.
- **Copy:** agent-cannot-unlock locks for accepted decisions; system-built citations from agent-supplied locators; span resolution verified against a named extraction revision; refuse-and-keep-both.
- **Avoid:** the AGPL code itself if The Brain might be hosted for others.
- **Contradicts our design:** no. It independently validates the expected-revision writer.

### 9. TencentCloud/TencentDB-Agent-Memory

- **Source:** https://github.com/TencentCloud/TencentDB-Agent-Memory. 31.5k stars (since April 2026), last push 19 December 2026, MIT per LICENSE file.
- **What it is:** a team-level memory hub with four asset types: Chat Memory, Skill, LLM-Wiki (explicitly Karpathy-inspired) and Code-Graph.
- **Layers [Doc]:** L0 conversation, L1 atoms (facts, preferences, constraints, events), L2 scenarios, L3 persona.
- **L1 record [Code]:** `type` (persona, episodic, instruction, work_fact, work_task, work_method, work_artifact), `source_message_ids`, `version`, merge timestamps, team, user and agent ids.
- **Conflict logic [Code]:** an LLM decides store, skip, update or merge; merge targets are **deleted and replaced**. One good rule: a late-arriving older memory may not update a newer one.
- **Governance [Code, `sqlite-init.sql`]:** assets carry owner, status (default draft), version, visibility (private, team, restricted, agent; new chat memory and skills private by default), and an ACL table with allow and deny effects. Wiki writes go through a path-guarded file-block protocol; pages can be locked.
- **Decision gate [Code]:** persona changes are classified by a decision provider, Jev by default, into conflict, boundary_change, new_rule, reinforcement or none. This is a third-party production use of Jev as a typed gate, relevant to [jev-and-task-routing.md](../jev-and-task-routing.md).
- **Evaluation:** PersonaMem 48% to 76%. [Claim]
- **Copy:** draft status, owner, private-by-default visibility and deny-capable ACL for the organisational phase; the out-of-order arrival rule; the path-guarded file protocol; typed change classification as an escalation trigger.
- **Avoid:** delete-and-replace merges; LLM-invented priority numbers.
- **Contradicts our design:** its merges destroy evidence. Ours must not.

### 10. Letta (now letta-ai/letta-code)

- **Source:** https://github.com/letta-ai/letta (25.8k stars, last push 18 October 2026, server retired to an archive branch) and https://github.com/letta-ai/letta-code (4.0k stars, last push 19 December 2026). Apache-2.0.
- **What it is:** agent-owned memory as a Git repo of Markdown ("MemFS"), with `system/` always in context, `reference/` read on demand and `skills/`.
- **Constraints [Code]:** a Git hook enforces depth (2), file size (20,000 characters) and core memory size (65,536 characters).
- **Background reflection [Code]:** a subagent reads transcripts, prioritises corrections over preferences over new facts, edits files and commits with trailers `Generated-By: Reflection` and `Agent-ID`; no change means no commit. Its contradiction rule is "resolve contradictions in favor of the latest evidence".
- **Gaps:** no typed records, no passage links; Git keeps the old text but there is no queryable supersession link or reason.
- **Copy:** commit trailers naming the generator, model and inputs; hook-enforced structural limits; "no change, no commit"; the always-loaded versus on-demand split.
- **Avoid:** latest-wins.
- **Contradicts our design:** no. It confirms Git as a memory substrate; The Brain's differentiator is typed supersession, not history retention.

## Reference blueprints that are specs or guidance, not software

These shape the whole design but are not implementations.

- **Google Open Knowledge Format (OKF) v0.2** (GoogleCloudPlatform/knowledge-catalog `okf/SPEC.md`, July 2026). Keyed footnotes into `sources[].id` ("because agents constantly rewrite these documents"); `generated {by, at}` versus `verified [{by, at}]`; trust tiers unverified, machine-confirmed, human-reviewed; actor names `<producer>/<version>`, `human:<id>`, `process:<id>`; `status` draft, stable or deprecated; `stale_after`; no stored credibility score. [Doc] Implication: a cheap export target for the HTML view, and a ready vocabulary for who generated versus who verified a record.
- **Anthropic, "The components of agent memory"** (Lance Martin, 6 November 2026). Four layers: transcripts as ground truth, in-session notes, representations such as wikis, small injected context; "dreaming" as an offline pass that checks notes against transcripts. Multi-writer shared page kept 41 of 57 facts; one page per contract with verbatim quotes kept 57 of 57. On about 350k files, wiki alone 48% of criteria, search alone 53%, both 61%. One wiki grew larger than its raw files and "effectively abstracted nothing". [Doc, key numbers checked against page HTML]
- **Anthropic, "Effective context engineering for AI agents"** (29 September 2025). Compaction, structured note-taking, sub-agents, just-in-time references. [Doc] Implication: MCP tools should return record and passage IDs with fetch on demand, not page dumps.
- **Microsoft, "Architecting Governed Memory State for Production AI Agents"** (Abhishek Kumar, 29 October 2026). "Extraction is not authorization"; deterministic write admission on scope, type, consent, sensitivity and lifecycle; admission reason in a separate audit record; procedural memory only from evaluated runs or human review; shadow mode before enabling writes; remember, forget, inspect and correct; evaluate isolation, lifecycle, conflict, poisoning and utility. [Doc] The closest vendor blueprint to The Brain's governed writer.
- **Google/Kaggle, "Context Engineering: Sessions, Memory"** (Milam and Gulli, November 2025). Trust by source type and freshness; many-to-many source to memory lineage; regenerate memories from remaining valid sources when one is revoked; confidence rises with corroboration and falls with age and contradiction. [Doc, full text read]
- **OpenAI cookbook, personalization with long-term memory notes** (January 2026). Session staging then background promotion; precedence rules between sources; checks for invented facts and instruction-shaped notes; explicitly "not a security boundary". [Doc]
- **LangGraph memory concepts.** Semantic, episodic, procedural; profile versus collection; hot-path versus background writes. [Doc]
- **Cline Memory Bank.** Six fixed files read at the start of every task. [Doc] Implication: an anti-pattern at The Brain's scale (read everything every time).
- **Position and systems papers 2026 [Claim, abstracts]:** "Substrate Before Synthesis" (arXiv 2612.28614) keeps observations verbatim with Facts, derived Abstractions, attributed Perspectives and Goals, nearly The Brain's own model, and finds session summaries no better than direct fact search. "Knowledge-Centric Information Systems" (arXiv 2607.02609) maps ETL, CDC, lineage and medallion layers onto knowledge. "llm-wiki-memory-template" (arXiv 2607.24759) argues append-only with visible walk-backs. HomeWiki (arXiv 2612.21549) finds a wiki matched a knowledge graph at 7.1% of the build calls, mostly by "telling the agent where to look". TOKI (arXiv 2606.06240) treats contradiction resolution as concurrency control and argues the judge's decision must be logged for replay.

## Long-tail catalogue

One line each. Stars and push dates from `gh api` on 19 December 2026 unless noted.

LLM-wiki implementations:

- nashsu/llm_wiki, 22.3k, desktop app; app (not model) maintains index and overview; page-level sources only; merge rejected if body shrinks below 70%. https://github.com/nashsu/llm_wiki
- lucasastorian/llmwiki, 1.8k, MCP plus viewer; per-claim footnotes with page numbers; staleness propagation misses citing pages. https://github.com/lucasastorian/llmwiki
- nvk/llm-wiki, 1.6k, skill plugin; `verified` date only a human can set; volatility-scaled freshness score. https://github.com/nvk/llm-wiki
- swarmclawai/swarmvault, 746, records a `schemaHash` on each compiled page; deterministic promotion gates for LLM-proposed concepts. https://github.com/swarmclawai/swarmvault
- kiwifs/kiwifs, 862, BSL 1.1; Git commit per write, ETag equals blob hash, `If-Match` returns 409. https://github.com/kiwifs/kiwifs
- inkeep/openknowledge, 5.0k, GPL-3.0; CRDT co-editing between human and agent (wrong model for evidence). https://github.com/inkeep/openknowledge
- SamurAIGPT/llm-wiki-agent, 3.8k, prompt-only gist instantiation. https://github.com/SamurAIGPT/llm-wiki-agent
- Astro-Han/karpathy-llm-wiki, 2.9k, "locate before you write"; `check_evidence.py` greps literal values in raw sources; "No material" ingest outcome. https://github.com/Astro-Han/karpathy-llm-wiki
- Ar9av/obsidian-wiki, 4.0k, sentence-level extracted, inferred and ambiguous markers; staged writes for risky pages; dry-run source removal. https://github.com/Ar9av/obsidian-wiki
- yuezhiai/jonex, 2.2k, enterprise platform with OWL axioms in Postgres (heavy end). https://github.com/yuezhiai/jonex
- breferrari/obsidian-mind, 5.6k, self-reports that agents made zero vault calls without a repo instruction; prohibitions in MCP `instructions` propagate. https://github.com/breferrari/obsidian-mind
- eugeniughelbur/obsidian-second-brain, 5.7k, rewrites pages and auto-reconciles contradictions (opposite philosophy); freshness lint "timeless, dated or pointer". https://github.com/eugeniughelbur/obsidian-second-brain
- NicholasSpisak/second-brain, 810, stale since April; per-source human confirmation. https://github.com/NicholasSpisak/second-brain
- NousResearch/hermes-agent llm-wiki skill, opt-in typed graph mode that starts from 5 to 10 competency questions. https://github.com/NousResearch/hermes-agent
- xoai/sage-wiki, 667, evidenced ontology triples; query outputs quarantined until verified. [Claim] https://github.com/xoai/sage-wiki
- axoviq-ai/synthadoc, 2.0k, AGPL, compilation engine with 12 agents. [Claim] https://github.com/axoviq-ai/synthadoc
- zosmaai/pi-llm-wiki, 647, OKF output. [Claim] https://github.com/zosmaai/pi-llm-wiki
- kytmanov/obsidian-llm-wiki-local, 862, fully local Ollama variant. [Claim] https://github.com/kytmanov/obsidian-llm-wiki-local
- GD4AI/obsidian-llm-wiki, 907, Obsidian plugin. [Claim] https://github.com/GD4AI/obsidian-llm-wiki
- sdyckjq-lab/llm-wiki-skill, 2.6k, Chinese-language skill. [Claim] https://github.com/sdyckjq-lab/llm-wiki-skill
- Lyra-stellAI/BYO-LLM-WIKI, 265, contextual RAG plus typed layered graph. [Claim] https://github.com/Lyra-stellAI/BYO-LLM-WIKI
- synpulse8-opensource/pulse8-ai-cortex-knowledge-vault, 16, git-native vault with typed nodes. [Claim] https://github.com/synpulse8-opensource/pulse8-ai-cortex-knowledge-vault
- Evanciel/stellavault, 8, hybrid search and decay reranking. [Claim] https://github.com/Evanciel/stellavault
- phasespace-labs/palinode, 46, deterministic executor between LLM and files. [Claim] https://github.com/phasespace-labs/palinode
- duct-tape-and-markdown/freelance, 10, proposition-level source hashes. [Claim] https://github.com/duct-tape-and-markdown/freelance
- mpazik/Binder, 41, transaction log plus SQLite rendered to Markdown. [Claim] https://github.com/mpazik/Binder
- halleylabs/quicky-wiki, 24, claim lifecycle created, reinforced, challenged, superseded. [Claim] https://github.com/halleylabs/quicky-wiki
- gavischneider/awesome-llm-wiki, 335, curated list (not read in depth). https://github.com/gavischneider/awesome-llm-wiki
- tobi/qmd, 32.1k, local search engine Karpathy names; used by several wikis. https://github.com/tobi/qmd

Agent memory platforms:

- mem0ai/mem0, 70.7k, OSS v3 is add-only; graph memory removed from OSS; still no source pointer or validity times. https://github.com/mem0ai/mem0
- volcengine/OpenViking, 43.8k, AGPL; memory types declared in YAML with a per-field merge rule (immutable, replace, patch, sum, link_merge); explicit `no_conversation_source` flag. https://github.com/volcengine/OpenViking
- EverMind-AI/EverOS, 14.1k, Markdown authoritative with indexes rebuilt through a crash-safe change queue; `do_not_record` list; `pending` traits need repetition before promotion. https://github.com/EverMind-AI/EverOS
- MemTensor/MemOS, 12.7k, version history with revision reason; unresolved conflicts delete the older record. https://github.com/MemTensor/MemOS
- supermemoryai/supermemory, 32.2k, engine not public; "derives" relation stores inferences as facts. https://github.com/supermemoryai/supermemory
- MemoriLabs/Memori, 18.7k, little architectural detail public. https://github.com/MemoriLabs/Memori
- NevaMind-AI/memU, 14.7k, install flow asks the agent to fetch and follow a remote SKILL.md (avoid). https://github.com/NevaMind-AI/memU
- memvid/memvid, 17.5k, single-file memory; little governance. https://github.com/memvid/memvid
- campfirein/byterover-cli (formerly Cipher), 4.9k, portable memory for coding agents. [Claim] https://github.com/campfirein/byterover-cli
- AVIDS2/memorix, 1.0k, cross-agent memory over MCP. [Claim] https://github.com/AVIDS2/memorix
- phenomenoner/openclaw-mem, 28, trust tiers, `file_line` provenance, include and exclude receipts, plan, checkpoint, apply, receipt, rollback. https://github.com/phenomenoner/openclaw-mem
- getzep/zep, 5.1k, examples only; managed service closed source. https://github.com/getzep/zep
- microsoft/graphrag, 37.1k; HKUDS/LightRAG, 41.2k; OSU-NLP-Group/HippoRAG, 4.2k: retrieval research references, not knowledge governance. https://github.com/microsoft/graphrag https://github.com/HKUDS/LightRAG https://github.com/OSU-NLP-Group/HippoRAG
- agiresearch/A-mem, 1.2k, memory evolution rewrites old notes in place (avoid). https://github.com/agiresearch/A-mem
- gannonh/memento-mcp, 427, knowledge graph memory over MCP. https://github.com/gannonh/memento-mcp

Company brains and organisational knowledge:

- supermemoryai/company-brain, 1.2k, discontinued Slack product open-sourced; model-invented tag keys; no write review. https://github.com/supermemoryai/company-brain
- agno-agi/scout, 761, navigates live sources instead of indexing; auto-commits wiki updates without review. https://github.com/agno-agi/scout
- getnao/sylph, 229, Markdown plus skills; `_drafts/` to `_published/` with a human owner approving. https://github.com/getnao/sylph
- kombohq/company-brain, 31, syncs SaaS tools into Git as Markdown; strong security doc (sandbox network off, refuse public repos). https://github.com/kombohq/company-brain
- caelstewart/company-brain, 11, alpha; facts with `evidence` (quote, offsets, extractor), inherited `visibility`, validity times. https://github.com/caelstewart/company-brain
- ahmetvural79/Vitrus-Archive, 14, deterministic gap detection (missing, contradiction, stale, single-point, uncited); fail-closed ACL. https://github.com/ahmetvural79/Vitrus-Archive
- kvsdileep/company-brain-starter-kit, 31, "No source, no entry. No entry, no answer."; a five-question trap test; `failures.md` of 16 sourced failures. https://github.com/kvsdileep/company-brain-starter-kit
- onyx-dot-app/onyx, 33.9k, now "the context layer"; per-document user, group and external access lists; no claim layer. https://github.com/onyx-dot-app/onyx
- khoj-ai/khoj, 38.5k, AGPL, hashed chunk entries keyed to file path. https://github.com/khoj-ai/khoj
- Mintplex-Labs/anything-llm, 69.4k, workspaces and editable memories. https://github.com/Mintplex-Labs/anything-llm
- The-Vibe-Company/quivr, 39.7k, pivoted from second-brain chat to search and monitoring over content streams. https://github.com/The-Vibe-Company/quivr
- reorproject/reor, 8.5k, last code push May 2025; effectively dormant. https://github.com/reorproject/reor
- NateBJones-Projects/OB1, 4.8k, modular Open Brain; see organisational-knowledge.md. https://github.com/NateBJones-Projects/OB1
- HelpCode-ai/anythingmcp, 886, AGPL, MCP gateway with connectors. [Claim] https://github.com/HelpCode-ai/anythingmcp
- Vendor architectures [Doc, vendor]: Glean (ML-built knowledge graph, no human review because humans may not read customer data), Dust (Spaces plus Groups, agent and human permission layers), Notion AI (acts as you), Atlassian Teamwork Graph (fixed object types, permissions carried through, MCP), Microsoft semantic index (security trimming), Hebbia Matrix (editable verification grid). URLs in the source list.

## Patterns that recur across blueprints

1. **Three layers, named consistently.** Immutable raw evidence, a curated or compiled layer, and a small always-loaded layer (Karpathy, Anthropic, Letta `system/`, MemGPT, claude-obsidian `hot.md`, TencentDB L0 to L3, Knowledge-Centric IS medallion layers).
2. **Files authoritative, indexes disposable.** EverOS, basic-memory, Vitrus, kombohq, claude-obsidian, kiwifs and Letta treat Markdown or JSON as truth and rebuild search indexes. The strongest also test the rebuild.
3. **The model drafts, code commits.** Path-guarded file-block protocols (nashsu, TencentDB), draft packets to one orchestrator (claude-obsidian), propose-only APIs (vouch), and "extraction is not authorization" (Microsoft).
4. **Expected-hash or expected-revision writes.** claude-obsidian, kiwifs, basic-memory, open-ankole. Everyone who has multiple writers ends up here.
5. **Supersede and invalidate instead of delete.** Graphiti, Cognee, open-ankole, vouch, obsidian-mind and now mem0. Delete-and-replace survives in TencentDB L1 and MemOS edge cases, and both are criticised.
6. **Two time axes.** World validity and system recording (Graphiti, open-ankole, caelstewart, Cognee ledger).
7. **Separate who generated from who verified.** OKF `generated` versus `verified`, nvk's human-only `verified`, basic-memory's agent-cannot-unlock, claude-obsidian's configured versus verified.
8. **Contradictions as first-class records.** Cognee `FactConflict`, open-ankole triage rows, vouch symmetric `contradicts`, nashsu REVIEW blocks, Octomind's `> CONFLICT:` convention. Papers now show surfacing beats resolving.
9. **Mechanical gates decide what humans see.** vouch auto-approves receipt-verified claims; Ar9av stages only low-confidence or contradictory pages; atomicstrata auto-holds on rule trips; swarmvault promotes concepts by deterministic thresholds.
10. **Ontology proposed by the model, approved by an operator.** open-ankole schema suggestions, Hermes competency questions, swarmvault candidates, sage-wiki entity-resolution proposals. Fully automatic ontologies (Glean) only appear where human review is legally impossible.
11. **Declare record types once, in code or config.** claude-obsidian `page_schema.py`, atomicstrata `profile.json`, OpenViking YAML templates with per-field merge rules, open-ankole schema packs.
12. **Lint as a standing operation.** Deterministic structural checks on every commit, semantic checks on a schedule (webvise 20-check linter, Vitrus gap analysis, Taktile weekly lint).
13. **Scope on records for organisations.** Visibility or audience fields per record, private by default, checked at read and at disclosure.

## Gaps nobody solves

1. **Passage-level provenance that survives re-extraction.** Line ranges break; episode-level links are too coarse; only basic-memory verifies spans against a named extraction revision, and only for PDFs.
2. **Correction propagation to dependants.** lucasastorian marks only wiki-linked pages stale, not citing pages; mediforce reports "deletions never propagate"; Google's whitepaper describes regenerating memories from remaining sources but no implementation was found. Papers (MemSurgeon) show repair must trace groups of derived copies.
3. **Typed reasoning records.** Arguments, assumptions, requirements, estimates and rules with rationale exist nowhere in shipped code. open-ankole's Takes and Substrate Before Synthesis' Perspectives are the nearest.
4. **Reliable extraction of rich types.** No project publishes extraction precision and recall for its record types on a real corpus.
5. **Evaluation on real material.** Every quality figure is synthetic, self-reported or on conversational benchmarks that do not test supersession, provenance or correction.
6. **Verified forgetting in a Git store.** The security survey (arXiv 2604.16548) names verified forgetting as a gap; no Git-backed system offers erasure beyond history rewriting.
7. **Compounding in practice.** The "file answers back" loop rarely runs (mediforce once in four months; obsidian-mind reports captures four times heavier than consultations and intention-triggered behaviour decays).
8. **Scale of navigation.** Index files fail at hundreds to thousands of pages; nobody has published how a typed-record store stays navigable for humans at organisational size.
9. **Shared-source drift.** For live organisational sources, only Taktile re-validates at query time and only open-ankole expires facts on re-ingest; neither is evaluated.
10. **Poisoning versus freshness.** Research shows outdated-memory fixes and poisoning defences need opposite write rules; no system has a tested policy for both.

## Recommendations for The Brain

Proposals only. Each would need the normal decision process. Ordered by when they matter.

### Keep (the field now validates these)

1. Preserved originals with hashes and passage IDs. Stronger than anything surveyed.
2. One governed writer with expected-revision checks. Independently built by claude-obsidian, kiwifs, basic-memory and open-ankole.
3. Supersede, never overwrite or delete. Now the direction of mem0, Graphiti and Cognee.
4. Human review only for consequential ambiguity, provided a mechanical rule decides what skips review (see 7).
5. Wiki view plus passage search, never the wiki alone (Anthropic's numbers, Substrate Before Synthesis).

### Add soon (M2 scope, small)

6. **Evidence fields `quote` and `quote_hash` alongside `passage_id`** (vouch). A citation can then be re-verified if passage boundaries ever change.
7. **A mechanical auto-accept rule.** Accept when every cited quote verifies against its source passage and no validator trips; queue the rest; keep queued records out of default retrieval (vouch, Ar9av, atomicstrata).
8. **Validator rules from claude-obsidian's ledger,** adapted: an accepted record needs non-synthetic support; a high-risk record needs two independent sources by `independence_key`; an accepted record with contradicting evidence needs an adjudication note.
9. **Contradiction records,** with Cognee's `time_varying` versus `fixed` distinction deciding routing: a fixed attribute with two values goes to review; a time-varying one supersedes. Surface conflicts at read time.
10. **Commit trailers recording the writer's decision:** model, policy version, input record and passage IDs, verdict and reason (Letta trailers, TOKI, Microsoft admission audit).
11. **Stale marking through citation edges.** When a source or passage hash changes, mark every record citing it stale, not only linked pages (the lucasastorian gap).
12. **Our own evaluation set** built from the trap test (questions that must be answered with a citation and questions that must be refused), atomicstrata's compile, selection and answer miss taxonomy, Graphiti's contradiction examples and planted-injection cases. Pin and log the judge model. Do not select components by LoCoMo or LongMemEval.

### Consider later

13. **Two time axes on records** (world validity and system recording). Git commit time can serve as the system axis; world validity is a field.
14. **The Fact and Take distinction.** Estimates, assumptions and forecasts as Takes with a holder and a later resolution, enabling calibration against outcomes.
15. **OKF-compatible export** of the HTML view, with `generated` versus `verified` and actor naming.
16. **Agent-cannot-unlock locks** on accepted decisions and rules (basic-memory).
17. **Per-field merge semantics** declared with each record type (OpenViking).

### Decide before the organisational phase

18. **Record-level scope.** Every organisational blueprint attaches access scope to records and checks it at read and disclosure. Choose between scope fields enforced by the MCP server and a filtered HTML view, or one repository per scope. Retrofitting later means re-scoping every record.
19. **Whose access the MCP tools use.** Asker's own access (Notion, Onyx, Microsoft, supermemory) or agent-inherited access (Dust). These lead to different architectures.
20. **Deletion strategy for Git.** History rewriting, per-scope encryption, or keeping sensitive sources outside Git.

### Avoid

- Letting the model write aggregate files (index, overview); nashsu removed this deliberately.
- Model-invented tags, tables or vocabularies without an operator gate.
- CRDT or last-write-wins concurrency for evidence.
- Line numbers as the only locator.
- Confidence floats with no defined meaning; OKF deliberately stores none.
- Governance that lives only in prompts or AGENTS.md prose.
- Bulk import on day one.
- Storing inferences, session summaries or tool output as evidence.

### Pressure points on the current design

- **Type count.** The Brain's record types are richer than anything shipped, and no one shows LLMs extract them reliably. Measure extraction per type before adding more; consider Hermes-style competency questions as the gate for new types.
- **Atomicity wording.** State that the Git ref update is atomic and working-tree writes are recovered by the crash test, as claude-obsidian does.
- **Review cost.** Enforced provenance costs autonomy (3 to 14 points in one paper). Measure the review rate rather than assume it stays low.
- **Compounding.** Plan for the file-back loop to be triggered by events, not intentions, and require consultation results to appear in plans (obsidian-mind's finding).

## Notes on contradictions with our design

None of the surveyed evidence contradicts the core design. The real tensions are:

- Some popular systems take the opposite stance on purpose: obsidian-second-brain rewrites pages and auto-reconciles; Letta resolves in favour of the latest evidence; TencentDB deletes merged records; Glean forbids human review. These are documented choices for different goals, not evidence against ours.
- vouch and the starter kit require a human to confirm everything durable; The Brain commits automatically. The bridge is a visible status (unverified, accepted, superseded) and a mechanical auto-accept rule.
- claude-obsidian chose a journal over Git as the transaction mechanism.
- Every organisational system has per-record access; The Brain does not yet.

## Sources

All accessed 19 December 2026 unless stated. Repository metadata from `gh api`.

Primary blueprint and spec:

- Karpathy, LLM Wiki gist: https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f
- Google Open Knowledge Format spec: https://github.com/GoogleCloudPlatform/knowledge-catalog (path `okf/SPEC.md`)
- Google Cloud blog on OKF: https://cloud.google.com/blog/products/data-analytics/how-the-open-knowledge-format-can-improve-data-sharing
- Anthropic, The components of agent memory: https://anthropic.com/engineering/components-of-agent-memory
- Anthropic, Effective context engineering for AI agents: https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
- Microsoft Tech Community, Architecting Governed Memory State for Production AI Agents with Microsoft Foundry (29 October 2026), found via Microsoft Tech Community search
- Google/Kaggle, Context Engineering: Sessions, Memory whitepaper: https://www.kaggle.com/whitepaper-context-engineering-sessions-and-memory
- OpenAI cookbook, context personalization: https://developers.openai.com/cookbook/examples/agents_sdk/context_personalization
- LangChain memory concepts: https://docs.langchain.com/oss/python/concepts/memory
- Cline Memory Bank: https://docs.cline.bot/prompting/cline-memory-bank

Repositories deep-dived (see catalogue for the rest):

- https://github.com/AgriciDaniel/claude-obsidian
- https://github.com/vouchdev/vouch
- https://github.com/atomicstrata/llm-wiki-compiler
- https://github.com/AgentBull/open-ankole
- https://github.com/getzep/graphiti
- https://github.com/topoteretes/cognee
- https://github.com/basicmachines-co/basic-memory
- https://github.com/TencentCloud/TencentDB-Agent-Memory
- https://github.com/letta-ai/letta and https://github.com/letta-ai/letta-code
- https://github.com/nashsu/llm_wiki
- https://github.com/lucasastorian/llmwiki
- https://github.com/mem0ai/mem0
- https://github.com/volcengine/OpenViking
- https://github.com/EverMind-AI/EverOS
- https://github.com/MemTensor/MemOS
- https://github.com/kvsdileep/company-brain-starter-kit
- https://github.com/phenomenoner/openclaw-mem

Vendor architecture writeups:

- Dust permissions: https://dust.tt/blog/permissions-in-the-age-of-ai-driven-companies
- Hebbia Matrix: https://www.hebbia.com/blog/introducing-matrix-the-interface-to-agi
- Glean, Notion AI, Atlassian Teamwork Graph and Microsoft 365 Copilot semantic index: vendor documentation pages (URLs in the research notes; vendor claims only)

Practitioner reports:

- mediforce ADR-0017, retire the LLM-maintained wiki: https://mediforce.ai/adr/0017-retire-llm-maintained-wiki
- webvise, three-month LLM wiki report: https://www.webvise.io/en/blog/llm-wiki-3-month-report
- HQ, lessons from 1,300 company brains: https://hqforwork.com/blog/lessons-from-1300-company-brains
- The Nuanced Perspective, company brain without engineers: https://thenuancedperspective.substack.com/p/we-built-a-company-brain-without
- Octomind, LLM wiki versus agent memory (12 October 2026): https://octomind.run/blog/llm-wiki-vs-agent-memory
- Cornell innovation hub, building a wiki LLM: https://innovationhub.ai.cornell.edu/articles/teaching-an-ai-to-remember-what-i-learned-building-a-wiki-llm
- mpt.solutions, 43% of sampled pages wrong: https://www.mpt.solutions/154-dead-links-fixed-43-percent-of-sampled-pages-still-wrong/ (cited by the starter kit, not opened)
- Gabe Zen, company brain that runs a company: https://gabezen.com/blog/company-brain-that-runs-a-company (cited by the starter kit, not opened)

X posts (read-only search, one batch before rate limiting; practitioner anecdote):

- @fhlcreative, company brain starting from approved evidence (31 August 2026): https://x.com/i/status/2094218336943186417
- @VIAassociates, agent rewrites the present, files the past, asks before changing what matters (18 December 2026): https://x.com/i/status/2133898323291415015
- @Matthewohmygosh, shared agent brain and memory rot (16 December 2026): https://x.com/i/status/2133177152875135392
- @VictorMolla14, knowledge infrastructure for the whole company (25 November 2026): https://x.com/i/status/2125500953461690396
- @livelikebruce, personal variant of the LLM wiki (5 August 2026): https://x.com/i/status/2085108541749379535
- Zettelkasten raw-DAG plus compiled LLM wiki design (21 September 2026): https://x.com/i/status/2101933479042896276
- @svskywalker, governing about 20 vaults and 3,000 wiki pages (19 December 2026, article not opened): https://x.com/i/status/2134180518459539470
- Marktechpost on TencentDB Agent Memory v2.0 (7 August 2026): https://x.com/i/status/2085847268767523052

Papers (arXiv; abstracts read unless stated):

- Memory in the Age of AI Agents, 2512.13564: https://arxiv.org/abs/2512.13564
- A Survey of Agent Memory in the Second Half, 2602.06052: https://arxiv.org/abs/2602.06052
- Rethinking Memory in LLM based Agents, 2505.00675: https://arxiv.org/abs/2505.00675
- From Human Memory to AI Memory, 2504.15965: https://arxiv.org/abs/2504.15965
- A Survey on Long-Term Memory Security in LLM Agents, 2604.16548: https://arxiv.org/abs/2604.16548
- MemGPT, 2310.08560 (full text): https://arxiv.org/abs/2310.08560
- Generative Agents, 2304.03442 (full text): https://arxiv.org/abs/2304.03442
- A-MEM, 2502.12110: https://arxiv.org/abs/2502.12110
- Mem0, 2504.19413: https://arxiv.org/abs/2504.19413
- Zep, 2501.13956: https://arxiv.org/abs/2501.13956
- MemOS, 2507.03724: https://arxiv.org/abs/2507.03724
- TOKI, 2606.06240: https://arxiv.org/abs/2606.06240
- Substrate Before Synthesis, 2612.28614: https://arxiv.org/abs/2612.28614
- Knowledge-Centric Information Systems, 2607.02609: https://arxiv.org/abs/2607.02609
- llm-wiki-memory-template, 2607.24759: https://arxiv.org/abs/2607.24759
- HomeWiki controlled evaluation, 2612.21549: https://arxiv.org/abs/2612.21549
- Streaming Knowledge Compilation, 2606.09877: https://arxiv.org/abs/2606.09877
- Ask, Forget, Repair, 2611.36401: https://arxiv.org/abs/2611.36401
- Surfacing Disagreement Beats Resolving It, 2611.22461: https://arxiv.org/abs/2611.22461
- Accept Changes, Reject Attacks, 2610.41056: https://arxiv.org/abs/2610.41056
- MemSurgeon, 2612.13381: https://arxiv.org/abs/2612.13381
- MemForm, 2610.14431: https://arxiv.org/abs/2610.14431
- Epistemic Guard, 2611.27095: https://arxiv.org/abs/2611.27095
- ATANT v1.1, 2604.10981: https://arxiv.org/abs/2604.10981
- LoCoMo, 2402.17753: https://arxiv.org/abs/2402.17753
- LongMemEval, 2410.10813: https://arxiv.org/abs/2410.10813

Benchmark critiques:

- Penfield Labs LoCoMo audit: https://penfieldlabs.substack.com/p/we-audited-locomo-64-of-the-answer
- dev.to critique of memory benchmarks: https://dev.to/valesys/critical-flaws-in-long-term-memory-benchmarks-addressing-unreliable-and-uninterpretable-results-1o05
- mem0 benchmarks page (vendor): https://mem0.ai/library/agent-memory/ai-memory-benchmarks-in-2026

## Limits

- Code reading verifies what the code says, not runtime behaviour. Nothing was run.
- Several papers were read at abstract level only; their numbers are labelled [Claim].
- X coverage is one batch of searches before rate limiting.
- Not assessed: AutoWiki-skill, the gavischneider awesome list in depth, Sana, Vertex Memory Bank sub-pages, Letta's benchmark post (blocked to the fetcher).
- Licences to check before reusing any code: nashsu, jonex and Hermes report NOASSERTION; kiwifs is BSL 1.1; basic-memory, OpenViking and khoj are AGPL-3.0.
