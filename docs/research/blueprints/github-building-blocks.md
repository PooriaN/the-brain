# GitHub building blocks: a trench sweep

19 December 2026. Research record, not a decision. It surveys open-source code for the individual building blocks of The Brain, so later choices can borrow from real implementations rather than README claims.

Method: `gh search repos`, `gh api repos/...` for metadata, and `gh api repos/.../contents/...` to read files. Nothing was cloned, installed or run. Stars, last push and licence figures were read from the GitHub API on 19 December 2026.

Markers used on every repo entry:

- **verified: read `path`** means the file was opened and the borrowed idea was seen in the code.
- **claim: README** means the statement comes from the repo's own documentation and was not checked in code.
- **not read** means only the tree listing or metadata was seen.

## Summary

- The closest relatives to The Brain are not the famous memory servers. They are small, opinionated projects that already treat Git, provenance and review as first-class: `danielmarbach/mnemonic` (a semantic Git commit per memory write), `atomicstrata/llm-wiki-compiler` (review staging, citation validation under a mutation lock, extraction snapshots keyed by source hash) and `basicmachines-co/basic-memory` (an accepted-content concept, and an author taken from the trusted runtime boundary rather than from editable frontmatter).
- The official MCP memory server (`modelcontextprotocol/servers/src/memory`) has no provenance at all: an entity is a name, a type and a list of observation strings. Its value to us is its careful cross-process file-lock protocol, not its data model.
- For source-grounded extraction, `google/langextract` is the strongest borrowable piece. It aligns every extracted string back to character offsets in the source with graded statuses (exact, lesser, fuzzy), using only the standard library's `difflib`. That is a direct upgrade path for our boolean quote check.
- Citation verification splits into two layers that no single repo covers well. Layer 1 asks whether the quote exists in the passage (langextract, arguebuf). Layer 2 asks whether the passage supports the claim (ALCE citation recall and precision, MiniCheck, RAGAS, DeepEval). `llm-wiki-compiler` states the gap plainly: link validity is not factual support.
- Claim extraction is well served: Claimify (unofficial implementation), SAFE from Google DeepMind and GraphRAG's claim prompt. Argument mining with LLMs is thin on GitHub. The useful pieces are a data model (`arguebuf` with Support, Attack, Rephrase, Preference schemes and offset-anchored references) and older pre-LLM pipelines.
- For semantic search under our stdlib-only constraint, the honest finding is that **the standard library cannot produce embeddings**. It can store and compare them. `simonw/llm` shows the pure-stdlib storage pattern: float32 blobs packed with `struct`, a content hash that skips re-embedding, and cosine similarity registered as a SQLite function. `sqlite-vec` is not stdlib-compatible. It needs `enable_load_extension`, which macOS `/usr/bin/python3` lacks. It is also pre-v1, and its hybrid-search guide is an empty file.
- On fusion, two well-tested formulas exist. qmd uses RRF with k=60 plus a top-rank bonus. basic-memory uses `max(v, f) + 0.3 * min(v, f)` over max-normalised BM25. Both are a few lines of stdlib Python.
- On evaluation, the frameworks agree on one shape: decompose the answer into statements, judge each against context, and aggregate. They disagree on what "faithful" means. RAGAS requires entailment. DeepEval passes anything not contradicted, and counts "borderline" as passing by default. TruLens fixed a bug where a judge parse failure (a -1 sentinel) was averaged in as a verdict. That is a direct lesson for our eval set.

## 1. MCP servers for knowledge and memory with write governance or provenance

- **modelcontextprotocol/servers, `src/memory`**: https://github.com/modelcontextprotocol/servers. 93,009 stars, pushed 2026-12-18, licence NOASSERTION at repo level, TypeScript.
  - Verified: read `src/memory/index.ts` (2,518 lines). The data model is `Entity {name, entityType, observations: string[]}` and `Relation {from, to, relationType}` in JSONL, with no source, author or time fields.
  - Borrow: the cross-process lock protocol commented at lines 381 to 410. It uses an O_EXCL lock file plus a second O_EXCL "guard" file that orders stale-lock breaking and release, and it renames suspect locks aside. The test list (`atomic-save`, `external-destruction`, `file-lock`, `guard-clearing`) is a useful checklist for our own crash tests.
  - Risk: no provenance model. Do not borrow its schema.
- **basicmachines-co/basic-memory**: https://github.com/basicmachines-co/basic-memory. 5,018 stars, pushed 2026-12-18, AGPL-3.0, Python.
  - Verified: read `src/basic_memory/alembic/versions/0049_record_note_change_author.py`. Its docstring explains why the change journal keeps the author supplied by the runtime boundary, and why reading it from a note's frontmatter "would trust content that anyone can edit". The same principle applies to our actor fields on MCP writes.
  - Verified: read `src/basic_memory/alembic/versions/0050_observation_source_hash.py` (per-observation `source_hash` for incremental publication) and `src/basic_memory/api/v2/routers/accepted_content_router.py` (a read path that returns only accepted note content).
  - Verified: read `src/basic_memory/repository/search_reader.py` `fuse()` and `src/basic_memory/repository/hybrid_ranking.py`. See area 8.
  - Risk: AGPL. Borrow ideas only, not code. Heavy dependency stack (SQLAlchemy, Alembic, FastEmbed with ONNX).
- **danielmarbach/mnemonic**: https://github.com/danielmarbach/mnemonic. 33 stars, pushed 2026-12-18, Apache-2.0, TypeScript.
  - Verified: read `src/helpers/git-commit.ts`. Every mutating tool writes a structured commit body (note id and title, project, scope, tags, relationship, mode). Protected-branch policy can block or ask before committing.
  - Claim: README. Embeddings and projections are local and gitignored, so the Git history holds only canonical notes. Its MCP `instructions` in the initialize response tell clients to recall before remember, and to relate after remember.
  - Borrow: the structured commit body (we already commit per operation; a machine-readable body makes `git log` an audit view), and the split between committed canonical files and uncommitted derived vectors.
  - Risk: tiny community, single maintainer.
- **getzep/graphiti**: https://github.com/getzep/graphiti. 33,677 stars, pushed 2026-12-18, Apache-2.0, Python.
  - Verified: read `graphiti_core/edges.py`. `EntityEdge` carries `episodes` (ids of the source episodes that support the fact), `valid_at` and `invalid_at` (when the fact held in the world), `expired_at` (when the system marked it invalid, which is transaction time) and `reference_time`.
  - Verified: read `graphiti_core/utils/maintenance/temporal_edge_utils.py`. Regex rules stop future-tense promises ("will", "plans to", "scheduled to") from getting their deadline treated as an invalidation date.
  - Verified: skimmed `graphiti_core/utils/maintenance/edge_operations.py`. `resolve_extracted_edges` returns resolved, invalidated and new edges, and can record which new edge invalidated which old one.
  - Borrow: bitemporal fact validity, and "invalidated by" links instead of overwrites. Both map onto our supersession and approval-invalidation semantics.
  - Risk: needs a graph database (Neo4j, FalkorDB or Kuzu) and LLM calls on every ingest.
- **mem0ai/mem0**: https://github.com/mem0ai/mem0. 70,705 stars, pushed 2026-12-16, Apache-2.0, Python.
  - Verified: read `mem0/memory/storage.py` (a SQLite `history` table with `old_memory`, `new_memory`, `event`, `is_deleted`, `actor_id`) and the `DEFAULT_UPDATE_MEMORY_PROMPT` in `mem0/configs/prompts.py`, where an LLM picks ADD, UPDATE, DELETE or NONE against existing memories.
  - Borrow: the four-way decision vocabulary as a classifier for proposed changes against existing records.
  - Risk: the LLM applies the decision directly, with no review step. That is the opposite of our governed path.
- **doobidoo/mcp-memory-service**: https://github.com/doobidoo/mcp-memory-service. 2,216 stars, pushed 2026-12-19, Apache-2.0, Python. Not read.

## 2. Knowledge graphs from documents, with citations back to source spans

- **google/langextract**: https://github.com/google/langextract. 39,738 stars, pushed 2026-12-16, Apache-2.0, Python.
  - Verified: read `langextract/resolver.py` (1,445 lines) and `langextract/core/data.py`. Each extraction gets a `CharInterval(start_pos, end_pos)` and an `AlignmentStatus` of `MATCH_EXACT`, `MATCH_GREATER`, `MATCH_LESSER` or `MATCH_FUZZY`.
  - Exact alignment comes first (token dynamic programming, with `difflib` as a legacy option). The fuzzy fallback slides a window over source tokens, prefilters with token-count overlap, then scores with `difflib.SequenceMatcher`. It accepts a fuzzy match only when at least 0.75 of the extraction's tokens match (`_FUZZY_ALIGNMENT_MIN_THRESHOLD`) and the matched-token density is at least 1/3 (`_FUZZY_ALIGNMENT_MIN_DENSITY`).
  - Borrow: graded alignment status plus char offsets for every quote. This is all stdlib and can be ported.
  - Risk: low for the algorithm. The extraction side assumes Gemini or OpenAI providers.
- **microsoft/graphrag**: https://github.com/microsoft/graphrag. 37,147 stars, pushed 2026-12-14, MIT, Python.
  - Verified: read `packages/graphrag/graphrag/data_model/covariate.py`. A claim is a `Covariate` with `subject_id`, `covariate_type="claim"` and `text_unit_ids`, which link it to the source chunks it appears in.
  - Verified: read `packages/graphrag/graphrag/prompts/index/extract_claims.py`. Each claim has subject, object, type, status (TRUE, FALSE or SUSPECTED), a date range, a description, and "Claim Source Text: all quotes from the original text".
  - Borrow: the claim status triple, and making source quotes a required output field.
  - Risk: provenance is at chunk level (`text_unit_ids`), not character spans. Indexing is expensive.
- **HKUDS/LightRAG**: https://github.com/HKUDS/LightRAG. 41,227 stars, pushed 2026-12-18, MIT, Python.
  - Verified: read `lightrag/constants.py`. Entities and relations hold `source_id` lists of chunk keys joined by `<SEP>`, capped at 200 per entity with KEEP or FIFO policy. `RELATION_NO_EVIDENCE_SOURCE_IDS = {"manual_creation", "UNKNOWN"}` marks relations that have no evidence.
  - Verified: grep of `lightrag/operate.py` showed `source_id=chunk_key` set at extraction time.
  - Borrow: an explicit sentinel for "no evidence", which matches our explicit missing-rationale rule.
  - Risk: provenance lists get silently truncated at the cap.
- **topoteretes/cognee**: https://github.com/topoteretes/cognee. 34,079 stars, Apache-2.0. Not read.
- **neo4j-labs/llm-graph-builder**: https://github.com/neo4j-labs/llm-graph-builder. 5,347 stars, Apache-2.0. Not read.

## 3. Claim extraction and argument mining with LLMs

- **deshwalmahesh/claimify** (unofficial implementation of Microsoft's Claimify paper): https://github.com/deshwalmahesh/claimify. 21 stars, pushed 2025-08-25, **no licence**, Python.
  - Verified: read `src/claimify.py`. It runs a per-sentence pipeline of Selection, Disambiguation and Decomposition, and each stage gets its own window of preceding and following sentences (`_create_context`). A sentence can exit at Selection as "no verifiable claims" or at Disambiguation as unresolvable.
  - Borrow: the three stages as the shape for our record-proposal step. An ambiguous sentence should become a gap, not a guessed claim.
  - Risk: no licence, so borrow the design only. Microsoft's own code was not found (`microsoft/claimify` returns 404).
- **google-deepmind/long-form-factuality (SAFE)**: https://github.com/google-deepmind/long-form-factuality. 699 stars, pushed 2026-06-18, licence NOASSERTION, Python.
  - Verified: read `eval/safe/rate_atomic_fact.py` (Supported or Not Supported, with an answer in square brackets). Grepped `eval/safe/classify_relevance.py`, whose `_REVISE_FORMAT` prompt rewrites an atomic fact so vague references become full entity names.
  - Borrow: the "make self-contained" revision step before verification. A record must read correctly without its neighbours.
  - Risk: verification uses Serper web search, which is wrong for a closed corpus. Replace it with our passages.
- **shmsw25/FActScore**: https://github.com/shmsw25/FActScore. 464 stars, pushed 2025-04-13, MIT. Not read beyond metadata. It is the original atomic-fact decomposition benchmark.
- **Libr-AI/OpenFactVerification (Loki)**: https://github.com/Libr-AI/OpenFactVerification. 1,170 stars, pushed 2024-10-03, MIT.
  - Verified: tree listing only. It shows a `factcheck/core/` pipeline of `Decompose`, `CheckWorthy`, `QueryGenerator`, `Retriever` and `ClaimVerify`, with a Claude prompt variant.
  - Risk: stale (no push since October 2024).
- **recap-utr/arguebuf-python**: https://github.com/recap-utr/arguebuf-python. 11 stars, pushed 2026-12-14, MIT, Python.
  - Verified: read `src/arguebuf/model/node.py` and `src/arguebuf/model/reference.py`. `AtomNode` (a claim or premise) has `text`, `reference` and `participant`. `SchemeNode` relations are typed Support, Attack, Rephrase or Preference. `Reference(text, resource, offset)` has a `span(source)` method that returns the offsets only if the text is actually found at that offset.
  - Borrow: typed argument relations and offset-anchored references whose validity is checked, not assumed.
  - Risk: tiny community. The format is academic (it interoperates with AIF and OVA).
- **recap-utr/argument-graph-mining**: https://github.com/recap-utr/argument-graph-mining. 28 stars, Apache-2.0.
  - Verified: read `README.md` and the tree. It is a pre-LLM pipeline (pickled stacking classifiers, logistic regression) that turns text into argument graphs. It is useful as a reference for pipeline stages, not as code.
- **argdown/argdown**: https://github.com/argdown/argdown. 1,067 stars, pushed 2026-12-16, MIT, TypeScript. Not read. It is a plain-text argument-map syntax and a candidate human-readable format.
- Finding: argument mining with modern LLMs has no strong open implementation on GitHub. The older UKPLab repos (for example `UKPLab/acl2017-neural_end2end_am`) are from before LLMs. `UKPLab/acl2024-argument-mining` does not exist (404).

## 4. Citation verification and attribution checking

- **princeton-nlp/ALCE**: https://github.com/princeton-nlp/ALCE. 535 stars, pushed 2024-10-09, MIT, Python.
  - Verified: read `eval.py` `compute_autoais` (lines 301 to 430).
  - Citation recall: for each answer sentence, the cited passages are joined and an NLI model (`google/t5_xxl_true_nli_mixture`) checks entailment. A sentence with no citation, or with an out-of-range citation, scores 0.
  - Citation precision: for a sentence with several citations, each cited passage is tested. A passage counts as over-citation when it does not entail the sentence alone and the remaining citations still entail it without it.
  - Borrow: the recall and leave-one-out precision definitions, applied to our record evidence lists.
  - Risk: the reference NLI model is T5-XXL, so swap in an LLM judge. The repo is stale.
- **Liyan06/MiniCheck**: https://github.com/Liyan06/MiniCheck. 234 stars, pushed 2025-08-27, Apache-2.0 for the code, Python.
  - Verified: read `minicheck/utils.py`. The system prompt asks whether a claim is "substantiated by the document", answered Yes or No, with a `Document: ... Claim: ...` user prompt.
  - Verified: read `minicheck/inference.py`. Long documents are split into sentence chunks, each chunk is scored, and the result is the maximum support probability across chunks.
  - Borrow: the minimal judge prompt, and max-over-chunks aggregation for long passages.
  - Risk: the licence of the `Bespoke-MiniCheck-7B` weights is unverified. The README grep found no licence text.
- **KRLabsOrg/LettuceDetect**: https://github.com/KRLabsOrg/LettuceDetect. 626 stars, pushed 2026-12-17, MIT, Python.
  - Verified: read `lettucedetect/detectors/llm.py`. An LLM judge returns hallucinated spans of the answer with optional confidence, reasoning and taxonomy category. There is an option to re-verify each span against the source and discard the ones it cannot confirm, and spans are projected to character offsets.
  - Borrow: span-level (not sentence-level) unsupported-content reports. That fits a reviewer UI that highlights the unsupported words.
- **yuh-zha/AlignScore**: https://github.com/yuh-zha/AlignScore. 180 stars, last push 2024-03-11, MIT. Not read. Stale.
- **vectara/hallucination-leaderboard**: https://github.com/vectara/hallucination-leaderboard. 3,338 stars, Apache-2.0. Not read. Useful for choosing a judge model.
- **atomicstrata/llm-wiki-compiler** (also in area 6). Verified: read `ARCHITECTURE.md`. Its publication rules re-validate citations under the mutation lock, and it says explicitly that "Citation resolution establishes link validity, not factual support." This is exactly the limit of our F-015 structural proxy.

## 5. Git-backed and event-sourced knowledge stores

- **dolthub/dolt**: https://github.com/dolthub/dolt. 25,163 stars, pushed 2026-12-19, Apache-2.0, Go.
  - Verified: read `go/libraries/doltcore/sqle/dtables/diff_table.go`. Per-table diff system tables expose `from_commit`, `to_commit`, commit dates and `diff_type` across all commits reachable from HEAD, plus the working root.
  - Borrow: the query shape for "what changed in this record type between revisions". We could produce the same view from Git for our site and review pages.
  - Risk: a server and a binary dependency. It replaces our plain-file store rather than complementing it.
- **terminusdb/terminusdb**: https://github.com/terminusdb/terminusdb. 3,506 stars, pushed 2026-12-15, Apache-2.0, Prolog and Rust.
  - Verified: read `docs/MCP_UAT_PLAN.md`. TerminusDB now ships an MCP server with schema writes, document writes, semantic search through an optional indexer, export and import. Its agent user-acceptance runbook makes the agent use only the MCP surface, write every error verbatim into a `friction` field at the moment it happens, and treat clear refusals as passes.
  - Borrow: this runbook format for our own usefulness test of the Brain MCP tools. Friction is the signal.
  - Risk: a heavy runtime and a niche query language.
- **xtdb/xtdb**: https://github.com/xtdb/xtdb. 3,122 stars, pushed 2026-12-16, MPL-2.0, Clojure.
  - Claim: README. An immutable bitemporal SQL database, with system time plus valid time following SQL:2011.
  - Borrow: vocabulary only. It is the same split as Graphiti's `expired_at` against `invalid_at`.
- **gollum/gollum-lib**: https://github.com/gollum/gollum-lib. 181 stars, pushed 2026-04-20, MIT, Ruby. The main app, https://github.com/gollum/gollum, has 14,366 stars, pushed 2025-11-24, MIT.
  - Verified: read `lib/gollum-lib/committer.rb`. Writes build a Git index from the parent commit's tree, then commit against the wiki ref, without needing a checked-out working tree. Working-directory updates are optional.
  - Borrow: confirmation that our "commit from an index built on the base revision" approach is the established git-wiki pattern.
- **replikativ/datahike** (https://github.com/replikativ/datahike, 1,891 stars, EPL-1.0) and **mirage/irmin** (https://github.com/mirage/irmin, 1,975 stars, ISC). Not read. Both are Datomic-style or Git-like stores in Clojure and OCaml. They are not practical for a stdlib Python core.

## 6. LLM-maintained wikis, auto-linking and backlinks

- **atomicstrata/llm-wiki-compiler**: https://github.com/atomicstrata/llm-wiki-compiler. 2,334 stars, pushed 2026-12-19, MIT, TypeScript.
  - Verified: read `SOURCES_CONTRACT.md`. It is a stable input contract for `sources/`: one markdown file per source with required `title`, `source` (a stable URI used for re-ingest idempotency) and `ingestedAt`. The SHA-256 of the entire file drives incremental compiles.
  - Verified: read `ARCHITECTURE.md`. CLI, MCP and SDK share one set of compiler services. Extraction snapshots are reused only when source hashes, concept ownership, provider and model, and prompt contracts all match. Review staging requires fresh validation, an unchanged answer body and a recorded target-page precondition before approval.
  - Borrow: the extraction-snapshot reuse key (source hash plus model plus prompt version). It would make re-ingest cheap and reproducible. The documented "producer contract" is also a model for how the ingestion pipeline should hand material to the governed service.
  - Risk: young, fast-moving and large.
- **SamurAIGPT/llm-wiki-agent**: https://github.com/SamurAIGPT/llm-wiki-agent. 3,800 stars, pushed 2026-12-14, MIT, Python.
  - Verified: read `.claude/commands/wiki-lint.md`. Structural checks cover orphan pages, broken wikilinks, and names mentioned in three or more pages that have no page of their own. Semantic checks cover contradictions between pages, stale summaries after newer sources, and data gaps with suggested sources. Every run is appended to `wiki/log.md`.
  - Borrow: the "mentioned in 3+ pages without a page" heuristic for proposing new entity records, and the contradiction and stale-summary lint as a scheduled review job.
  - Risk: no governance. The agent edits files directly.
- **zk-org/zk**: https://github.com/zk-org/zk. 2,950 stars, pushed 2026-12-17, GPL-3.0, Go.
  - Verified: read `internal/adapter/sqlite/db.go`. A `links` table holds `source_id`, a nullable `target_id` (null means unresolved, and is set to null on delete), `href`, `rels`, `type`, `snippet`, `snippet_start` and `snippet_end`, with FTS5 over the notes and a `resolved_links` view.
  - Borrow: a derived backlinks table in our SQLite index, with the surrounding snippet and its offsets, and with broken links stored rather than dropped.
  - Risk: GPL. Borrow the schema idea only.
- **nashsu/llm_wiki** (https://github.com/nashsu/llm_wiki, 22,340 stars, licence "other"), **Ar9av/obsidian-wiki** (4,035 stars, MIT), **AgriciDaniel/claude-obsidian** (17,217 stars, MIT), **foambubble/foam** (17,541 stars, NOASSERTION), **silverbulletmd/silverbullet** (6,830 stars, MIT) and **khoj-ai/khoj** (38,488 stars, AGPL-3.0). Not read beyond tree listings. Ar9av/obsidian-wiki has a `cross-linker` and a `tag-taxonomy` skill, which may be worth a later look for ontology work.

## 7. Evaluation harnesses for RAG and knowledge faithfulness

- **vibrantlabsai/ragas** (formerly explodinggradients/ragas; the old URL now redirects): https://github.com/vibrantlabsai/ragas. 16,638 stars, pushed 2026-11-14, Apache-2.0, Python.
  - Verified: read `src/ragas/metrics/_faithfulness.py`. Step 1 breaks each answer sentence into standalone statements with no pronouns. Step 2 gives each statement a verdict of 1 if it "can be directly inferred" from the context. The score is faithful statements divided by all statements.
  - Borrow: the two prompts as the baseline for an answer-faithfulness check.
- **confident-ai/deepeval**: https://github.com/confident-ai/deepeval. 20,334 stars, pushed 2026-12-15, Apache-2.0, Python.
  - Verified: read `deepeval/metrics/faithfulness/templates/generate_verdicts.txt` and `_calculate_score` in `deepeval/metrics/faithfulness/faithfulness.py`. A verdict is yes, no or borderline depending on whether the claim contradicts the context. Borderline passes unless `penalize_ambiguous_claims` is set.
  - Lesson: "not contradicted" is weaker than "supported". For the Brain, use the entailment framing (RAGAS or MiniCheck) and treat borderline as a gap.
- **truera/trulens**: https://github.com/truera/trulens. 3,725 stars, pushed 2026-12-18, MIT, Python.
  - Verified: read `tests/unit/test_groundedness_score_aggregation.py`. Groundedness used to average the judge's -1 "could not parse" sentinel into the score. The test now pins the aggregation to statements the judge actually graded.
  - Borrow: record judge failures as a separate count, never as a score.
- **stanford-futuredata/ARES**: https://github.com/stanford-futuredata/ARES. 742 stars, pushed 2025-03-28, Apache-2.0.
  - Claim: README. It uses Prediction-Powered Inference: a judge scores many cases, and a small human-labelled set (at least 50, ideally several hundred) corrects the judge's bias and gives confidence intervals.
  - Borrow: the statistical idea. Our user-labelled usefulness answers can calibrate an automated judge, rather than replace it.
- **UKGovernmentBEIS/inspect_ai**: https://github.com/UKGovernmentBEIS/inspect_ai. 3,573 stars, pushed 2026-12-18, MIT, Python.
  - Verified: grep of `src/inspect_ai/scorer/_model.py`. `model_graded_fact` and `model_graded_qa` parse `GRADE: C` (correct) or `GRADE: P` (partial) from the judge, with optional partial credit.
  - Borrow: the dataset, solver, scorer and log structure, if our `evals/` set outgrows the hand-written runner.
  - Risk: a dependency-heavy framework. It conflicts with the stdlib-only core, so keep it as an outside harness.
- **promptfoo/promptfoo**: https://github.com/promptfoo/promptfoo. 28,616 stars, MIT, TypeScript. Not read.

## 8. Local hybrid search with SQLite

- **simonw/llm**: https://github.com/simonw/llm. 12,974 stars, pushed 2026-12-14, Apache-2.0, Python.
  - Verified: read `llm/embeddings.py`, `llm/embeddings_migrations.py` and `llm/__init__.py`. Embeddings are stored as little-endian float32 blobs (`struct.pack("<" + "f"*n)`) in an ordinary SQLite table, with a content hash per row. Re-embedding is skipped when `(id, content_hash)` already exists. Similarity search registers a Python cosine function with `register_function` and runs `order by score desc limit n`. This is a brute-force scan.
  - Borrow: the whole storage pattern. It is pure stdlib and fits our rebuildable index keyed to one revision.
  - Risk: linear scan cost. That is fine at our scale (tens to low thousands of passages), but needs re-assessment at tens of thousands.
- **tobi/qmd**: https://github.com/tobi/qmd. 32,136 stars, pushed 2026-12-19, MIT, TypeScript.
  - Verified: read `reciprocalRankFusion` in `src/store.ts` (around lines 6060 to 6106). The score is the sum over lists of `weight / (k + rank + 1)` with k=60, plus a top-rank bonus of +0.05 for rank 1 and +0.02 for ranks 2 to 3 in any list.
  - Claim: README. Typed query expansion sends `lex` sub-queries to FTS and `vec` or `hyde` sub-queries to vectors, and the original query counts twice. After LLM reranking, a position-aware blend trusts retrieval more at the top (75% retrieval for ranks 1 to 3, 40% for 11 and beyond). It needs Homebrew SQLite on macOS for extension support.
  - Borrow: RRF with the top-rank bonus, and the `explain` trace of each list's contribution (the `RRFScoreTrace` type) so a search result can show why it ranked.
- **basicmachines-co/basic-memory** (AGPL, see area 1).
  - Verified: read `fuse()` in `src/basic_memory/repository/search_reader.py`. BM25 scores are max-normalised to [0, 1] (absolute values, because SQLite bm25 is negative) and gated by a threshold. Vector similarity is used as-is, without re-normalisation, so a mediocre result set is not inflated. The fused score is `max(v, f) + 0.3 * min(v, f)`, keyed on `(type, id)` because row ids collide across row types.
  - Verified: read `src/basic_memory/repository/sqlite_vec_index.py`. It loads sqlite-vec via `enable_load_extension` and fails with a reinstall message if that is missing.
  - Borrow: the `(type, id)` key (our index mixes passages, records and articles) and the decision not to re-normalise vector scores. The idea is borrowable but the code is not, because of AGPL.
- **neuml/txtai**: https://github.com/neuml/txtai. 13,856 stars, pushed 2026-12-19, Apache-2.0, Python.
  - Verified: read `src/python/txtai/embeddings/search/base.py` and `hybrid.py`. Fusion is chosen by score type: log-odds for Bayesian BM25, a convex weighted sum for normalised scores, and RRF for unnormalised scores. The default weight is 0.5. Each side is over-fetched at 10 times the limit before fusion. Note that its `rrfk` defaults to 0, not 60.
- **lancedb/lancedb**: https://github.com/lancedb/lancedb. 12,104 stars, pushed 2026-12-19, Apache-2.0, Rust and Python.
  - Verified: read `python/python/lancedb/rerankers/rrf.py`. It is `RRFReranker(K=60)`, with `1 / (K + rank)` per list.
  - Risk: a separate storage engine. It is not SQLite and not stdlib.
- **asg017/sqlite-vec**: https://github.com/asg017/sqlite-vec. 8,311 stars, last push 2026-05-18, Apache-2.0, C.
  - Verified: the README says it is pre-v1 and to expect breaking changes. The latest stable release is v0.1.9 (2026-03-31), followed only by v0.1.10 alpha prereleases. `site/guides/hybrid-search.md` exists but is 0 bytes.
  - Verified locally (our environment, not their code): `/opt/homebrew/bin/python3` (3.15.2, SQLite 3.54.1) has `enable_load_extension`, while macOS `/usr/bin/python3` (3.9.6) does not.
  - Risk: needs a compiled extension (pip or binary), so it breaks the stdlib-only rule. Its development pace has slowed.
- **xhluca/bm25s** (https://github.com/xhluca/bm25s, 1,857 stars, MIT) and **MinishLab/model2vec** (https://github.com/MinishLab/model2vec, 2,321 stars, MIT).
  - Verified: read `model2vec/model.py` `_encode_helper`. Encoding is a token-id lookup into an embedding matrix, optionally scaled by per-token weights, then pooled. No transformer runs at query time.
  - Claim: a stdlib port is plausible, using a safetensors header parse, `struct` and a pure-Python tokenizer. This was **not verified**. The tokenizer is the hard part, and both libraries depend on numpy.

## Shortlist: the 10 most borrowable ideas

1. **Graded quote alignment with char offsets** (stdlib `difflib`). Statuses exact, lesser and fuzzy, with a 0.75 token threshold and 1/3 density. Read: `google/langextract` `langextract/resolver.py`, `langextract/core/data.py`.
2. **Pure-stdlib embedding storage and search.** Float32 blobs, a content-hash skip and `register_function` cosine. Read: `simonw/llm` `llm/embeddings.py`, `llm/__init__.py`, `llm/embeddings_migrations.py`.
3. **RRF k=60 with top-rank bonus and per-list explain traces.** Read: `tobi/qmd` `src/store.ts` (`reciprocalRankFusion`, `RRFScoreTrace`).
4. **Score fusion keyed on (type, id), without re-normalising vector scores.** Read: `basicmachines-co/basic-memory` `src/basic_memory/repository/search_reader.py` (idea only, AGPL).
5. **Citation recall plus leave-one-out citation precision.** Read: `princeton-nlp/ALCE` `eval.py` (`compute_autoais`).
6. **Minimal entailment judge prompt and max-over-chunks support.** Read: `Liyan06/MiniCheck` `minicheck/utils.py`, `minicheck/inference.py`.
7. **Bitemporal facts with "invalidated by" links and future-tense guards.** Read: `getzep/graphiti` `graphiti_core/edges.py`, `graphiti_core/utils/maintenance/temporal_edge_utils.py`.
8. **Extraction-snapshot reuse keyed by source hash, model and prompt contract, plus a documented source input contract.** Read: `atomicstrata/llm-wiki-compiler` `ARCHITECTURE.md`, `SOURCES_CONTRACT.md`.
9. **Trusted actor from the runtime boundary, never from editable content.** Read: `basicmachines-co/basic-memory` `src/basic_memory/alembic/versions/0049_record_note_change_author.py`.
10. **Judge failures counted separately, never averaged in as scores.** Read: `truera/trulens` `tests/unit/test_groundedness_score_aggregation.py`.

Runners-up: the backlinks table with snippet offsets and nullable targets (`zk-org/zk` `internal/adapter/sqlite/db.go`), the agent UAT runbook with a verbatim friction field (`terminusdb/terminusdb` `docs/MCP_UAT_PLAN.md`), structured Git commit bodies (`danielmarbach/mnemonic` `src/helpers/git-commit.ts`), Claimify's three stages (`deshwalmahesh/claimify` `src/claimify.py`, design only because there is no licence), and arguebuf's offset-checked references and Support or Attack schemes (`recap-utr/arguebuf-python` `src/arguebuf/model/reference.py`, `node.py`).

## Candidates for our next steps

These are suggestions for discussion. None is a decision.

**Local hybrid semantic search, compatible with stdlib Python plus SQLite**

- Storage and scoring can be pure stdlib. Add an `embeddings` table to the derived index with `(type, id, content_hash, model, dim, vector BLOB)`. Pack vectors with `struct`. Score cosine through `sqlite3.Connection.create_function`. Skip unchanged content by hash, as `simonw/llm` does. The index stays derived and rebuildable from one revision, as now.
- Fuse with RRF (k=60, top-rank bonus) over the existing FTS5 list and the vector list. Key on `(type, id)`. Keep a per-result trace of each list's rank so `search` can explain itself. If calibrated scores are wanted later, basic-memory's `max + 0.3 * min` is the alternative to test.
- **The gap is producing embeddings, not storing them.** Options, all needing a decision:
  - Call an embedding API over `urllib`. That is stdlib, but sending passages to a provider is a professional-data processor choice, which is a separate gate. Whether OpenRouter (the preferred provider under D-026) offers an embeddings endpoint suitable for this was not checked here.
  - A local model. This means a non-stdlib dependency (FastEmbed, model2vec or sqlite-vec), or an unverified stdlib port of a static model.
  - A no-vector stopgap: LLM query expansion into lexical variants that run against the existing FTS5 index, like qmd's typed `lex` route. This tests whether the misses are vocabulary misses before any embedding infrastructure is built.
- Avoid sqlite-vec for now. It needs `enable_load_extension` (missing from the macOS system Python), it is pre-v1, and brute force is sufficient at the current size.

**Citation verification**

- Layer 1 (quote exists). Replace the boolean `_PassageCache.check` substring test in `brain/service.py` with langextract-style graded alignment. Store the status and char offsets on each evidence item. Exact passes. Fuzzy passes with a warning shown to the reviewer. Anything else fails. This is all stdlib.
- Layer 2 (quote supports the claim). Add an LLM entailment check per evidence item, using the MiniCheck-style yes or no prompt, at review time or in `eval` rather than on every write. Report ALCE-style citation recall and precision per record. Treat borderline and judge failures as explicit gaps, never as passes, following the TruLens lesson.
- Make the self-containment rule explicit when proposing records (SAFE's revise step, Claimify's disambiguation). An ambiguous sentence becomes a gap, not a guessed claim.

**Evaluation**

- Run the usefulness test with a TerminusDB-style runbook: Brain MCP tools only, with friction recorded verbatim at the moment it happens.
- Later, use the user's labelled answers to calibrate an automated faithfulness judge (the ARES and PPI idea). Do not use the judge alone.

## Sources

All accessed 19 December 2026 through the GitHub API (`gh api`). Stars, last-push dates and licences are as returned on that date.

- https://github.com/modelcontextprotocol/servers/blob/main/src/memory/index.ts
- https://github.com/basicmachines-co/basic-memory (files: `src/basic_memory/repository/search_reader.py`, `hybrid_ranking.py`, `sqlite_vec_index.py`, `alembic/versions/0049_record_note_change_author.py`, `0050_observation_source_hash.py`, `api/v2/routers/accepted_content_router.py`, `docs/semantic-search.md`, `tests/repository/test_hybrid_fusion.py`)
- https://github.com/danielmarbach/mnemonic (files: `src/helpers/git-commit.ts`, `README.md`)
- https://github.com/getzep/graphiti (files: `graphiti_core/edges.py`, `graphiti_core/utils/maintenance/temporal_edge_utils.py`, `edge_operations.py`)
- https://github.com/mem0ai/mem0 (files: `mem0/memory/storage.py`, `mem0/configs/prompts.py`)
- https://github.com/doobidoo/mcp-memory-service
- https://github.com/google/langextract (files: `langextract/resolver.py`, `langextract/core/data.py`)
- https://github.com/microsoft/graphrag (files: `packages/graphrag/graphrag/data_model/covariate.py`, `prompts/index/extract_claims.py`)
- https://github.com/HKUDS/LightRAG (files: `lightrag/constants.py`, `lightrag/operate.py`)
- https://github.com/topoteretes/cognee
- https://github.com/neo4j-labs/llm-graph-builder
- https://github.com/deshwalmahesh/claimify (file: `src/claimify.py`)
- https://github.com/google-deepmind/long-form-factuality (files: `eval/safe/rate_atomic_fact.py`, `eval/safe/classify_relevance.py`)
- https://github.com/shmsw25/FActScore
- https://github.com/Libr-AI/OpenFactVerification
- https://github.com/recap-utr/arguebuf-python (files: `src/arguebuf/model/node.py`, `src/arguebuf/model/reference.py`)
- https://github.com/recap-utr/argument-graph-mining (file: `README.md`)
- https://github.com/argdown/argdown
- https://github.com/UKPLab/acl2017-neural_end2end_am
- https://github.com/princeton-nlp/ALCE (file: `eval.py`)
- https://github.com/Liyan06/MiniCheck (files: `minicheck/utils.py`, `minicheck/inference.py`, `README.md`)
- https://github.com/KRLabsOrg/LettuceDetect (file: `lettucedetect/detectors/llm.py`)
- https://github.com/yuh-zha/AlignScore
- https://github.com/vectara/hallucination-leaderboard
- https://github.com/dolthub/dolt (file: `go/libraries/doltcore/sqle/dtables/diff_table.go`)
- https://github.com/terminusdb/terminusdb (file: `docs/MCP_UAT_PLAN.md`)
- https://github.com/xtdb/xtdb (README)
- https://github.com/gollum/gollum and https://github.com/gollum/gollum-lib (file: `lib/gollum-lib/committer.rb`)
- https://github.com/replikativ/datahike
- https://github.com/mirage/irmin
- https://github.com/atomicstrata/llm-wiki-compiler (files: `ARCHITECTURE.md`, `SOURCES_CONTRACT.md`)
- https://github.com/SamurAIGPT/llm-wiki-agent (file: `.claude/commands/wiki-lint.md`)
- https://github.com/zk-org/zk (file: `internal/adapter/sqlite/db.go`)
- https://github.com/nashsu/llm_wiki, https://github.com/Ar9av/obsidian-wiki, https://github.com/AgriciDaniel/claude-obsidian, https://github.com/foambubble/foam, https://github.com/silverbulletmd/silverbullet, https://github.com/khoj-ai/khoj
- https://github.com/vibrantlabsai/ragas (file: `src/ragas/metrics/_faithfulness.py`)
- https://github.com/confident-ai/deepeval (files: `deepeval/metrics/faithfulness/faithfulness.py`, `templates/generate_verdicts.txt`)
- https://github.com/truera/trulens (file: `tests/unit/test_groundedness_score_aggregation.py`)
- https://github.com/stanford-futuredata/ARES (README)
- https://github.com/UKGovernmentBEIS/inspect_ai (file: `src/inspect_ai/scorer/_model.py`)
- https://github.com/promptfoo/promptfoo
- https://github.com/simonw/llm (files: `llm/embeddings.py`, `llm/embeddings_migrations.py`, `llm/__init__.py`)
- https://github.com/tobi/qmd (files: `src/store.ts`, `README.md`, `DESIGN.md`)
- https://github.com/neuml/txtai (files: `src/python/txtai/embeddings/search/base.py`, `hybrid.py`)
- https://github.com/lancedb/lancedb (file: `python/python/lancedb/rerankers/rrf.py`)
- https://github.com/asg017/sqlite-vec (README, releases, `site/guides/hybrid-search.md`)
- https://github.com/xhluca/bm25s (README)
- https://github.com/MinishLab/model2vec (files: `model2vec/model.py`, `README.md`)

Not found (HTTP 404 on 19 December 2026): `microsoft/claimify`, `UKPLab/acl2024-argument-mining`, `whyhow-ai/knowledge-table`.
