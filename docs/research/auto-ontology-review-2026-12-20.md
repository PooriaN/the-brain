# NVIDIA Auto Ontology: second review for The Brain

20 December 2026. Research and proposal only. Nothing here is an accepted decision; [docs/decisions.md](../decisions.md) stays the authority. No software was cloned, installed or run. Nothing in the Brain store was changed.

## How this review was done

- Read through the GitHub API on 20 December 2026, at these commits:
  - `NVIDIA/auto-ontology` main `2c485bedaf3e` (Apache-2.0, version 1.5.0 in `pyproject.toml`, created 27 April 2026, 20,614 stars)
  - `NVIDIA/auto-ontology-eval` main `f590d1ccb0ba` (Apache-2.0)
  - `apache/ossie` main `f2510fd05a8a` and `apache/ossie-converters` main `cadb2f35e8bc` (Apache-2.0, incubating)
- About 180 source files were read or scanned, not only the README.
- The Brain was read in place: README status, ROADMAP, decisions D-001 to D-051, the register framework, the blueprint synthesis, `brain/schema.py`, `brain/service.py`, `brain/index.py`, `brain/semantic.py`, `brain/ingest/`, `brain/bench/` and the benchmark README. Nothing under `~/.brain-benchmark/` was opened.

Evidence labels:

- **Verified (code):** read in the source at the commits above.
- **Documented:** stated in the project's README or docs, not checked in code.
- **Claim:** a number or statement the project makes that this review could not check.
- **Inference:** my reading, not a fact.

## Verdict in short

The first review judged the repository by its README, and the README describes only half of the code.

- The half the README describes is a text-to-SQL product. For that half the first review holds: it is not a component for The Brain.
- The other half is `auto_ontology/conversations/`: a pipeline that turns transcripts into an evidence-cited graph of statements, then works out in code which statement replaced which, which pairs conflict, and what happened first. That is the Brain's missing synthesis layer (curation layer 3, the "automated synthesis" still open in M2, and most of M4), built and measured by someone else.
- So the answer changes from "four ideas worth borrowing" to "port one architecture, adopt one benchmark, and borrow about a dozen mechanisms", while still not running their stack.

## 1. What Auto Ontology is under the hood

### Verified facts

**Shape and stack**

- Four services: a Next.js web app and API gateway, a FastAPI backend (the answering agent), a FastAPI ingestion service (ingest and compilation), and a separate FastMCP server. (`docs/architecture.md`, `docker-compose.yml`, `mcp/`)
- One store: Postgres 17 with pgvector. The schema uses Postgres arrays, JSONB and GIN indexes, with 34 Alembic migrations. (`auto_ontology/dal/schema.py`, `auto_ontology/vdb/postgres.py`, `alembic/versions/`)
- About 50 Python dependencies, including LangChain, pandas, SQLAlchemy, sqlglot and eleven database drivers. Python 3.12 or 3.13. (`pyproject.toml`)
- Docker is the quickstart route, not a hard requirement. Postgres with pgvector is.

**The structured-data half (what the README sells)**

- Catalog ingest reads tables, columns, keys, views and query history from 13 engines, including DuckDB and SQLite. (`auto_ontology/connectors/`, `auto_ontology/ingestion_service/ingest.py`)
- Semantic compilation, per table: sample up to 1,000 rows with SQL, then a model proposes foreign keys, writes column descriptions and names the terms. (`auto_ontology/semantic/visit_enter.py`, `term_extractor.py`, `fk_suggester.py`)
- Semantic compilation, across tables: rules group copies of a schema into term families; an inferred foreign key is kept only if joining the two columns returns a row; SQL attributes are suggested from query history. (`auto_ontology/semantic/compile.py`, `semantic_fk.py`, `term_families.py`, `sql_attribute_suggester.py`)
- Data model: `term`, `column_attribute`, `sql_attribute`, `column__semantic_fk`, `custom_analysis`, plus zones, tags, rules, users and groups. (`auto_ontology/dal/schema.py`)
- Certification is a boolean flag per name, description or attribute. A certification also records the columns or SQL it was made against, and is marked incompatible when the live catalog drifts from them. (`dal/column_attribute_reviews.py`, `dal/sql_attribute_reviews.py`)
- Certification does not change retrieval: "It doesn't change how the agent retrieves." (`docs/architecture.md`)
- The answering agent is a ReAct loop. The model starts with no schema and picks one tool at a time: `retrieve`, `run_sql`, `submit`, optionally `grep`, `ask_user` and `predict`. Limits: 24 tool calls and 10 SQL runs per question. (`auto_ontology/retrieval/text_to_sql/react/loop.py`, `config.py`)
- The interesting part of the loop is its deterministic guards, none of which call a model:
  - table and column names are checked against the catalog, and tables against what `retrieve` showed (`react/run_sql.py`)
  - a join that multiplies the rows an aggregate adds up is sent back once (`react/fanout.py`)
  - an empty result has each filter probed on its own before "no rows" is accepted (`react/empty_result.py`)
  - an answer that cites numbers its own rows do not support is sent back (`react/answer_numbers.py`)
  - explicit requirements in the question (a top-N, a year, a share) must show in the SQL (`react/requirements.py`)
  - a worded answer is refused unless the right view was retrieved first (`react/information.py`)

**The conversation half (what the first review missed)**

- `auto_ontology/conversations/` holds about 400 KB of code with more than 100 commits between 24 November and 20 December 2026. It ingests chat transcripts and Slack exports. (`conversations/sources/chat.py`, `sources/slack.py`, `sources/app.py`)
- It builds a two-layer graph per transcript. (`conversations/semantic/__init__.py`, `pipeline.py`)
  - The **knowledge** layer: things, and relations between them in the transcript's own verbs (open vocabulary).
  - The **semantic** layer: how two statements stand to each other, in a closed vocabulary: `supersedes`, `contradicts`, `precedes`, `refines`, plus a stored `unrelated` verdict.
- Node kinds: `object` for a thing, and seven statement kinds: `fact`, `preference`, `event`, `state`, `target`, `proposed`, `request`. The last three mark statements about a value that was never the value (a goal, a suggestion, an ask), so they stay out of revision chains. (`conversations/semantic/extract.py`)
- Every node and edge carries evidence: the turn numbers the model cited, and a quote that must appear character for character in one of those turns. The code separates cited turns from quote-verified turns. (`extract.py`, `dal/schema.py` lines 748 to 900)
- A merged description keeps, piece by piece, the turns each part was written from. (`description_sources` in `dal/schema.py`)
- Statements carry a property key and a value. Two statements about one subject with one key and different values are two readings of one quantity by construction. (`extract.py`)
- Supersession and ordering are then computed, not judged: revisions by turn order, event order by date subtraction, and two different values in the same turn become `contradicts`. No model call. (`conversations/semantic/derive.py`)
- What cannot be computed is adjudicated per candidate pair by a model, with a stored reason. (`conversations/semantic/relate.py`)
- Passes around extraction, each with a measured reason in its docstring:
  - merge things named two ways, only within one type, never statements (`consolidate.py`, cosine threshold 0.90)
  - decide what each statement is about from a closed list of known things, after the whole transcript is read (`subjects.py`, `subject_agent.py`)
  - reconcile property keys with one model call, because similarity thresholds get it backwards (`keys.py`)
  - read each edge back against the turns it cites, with three verdicts: supported, unsupported, absent (`verify.py`)
  - add a retraction as its own statement when a speaker takes something back, only with a verbatim quote (`verify.py`, `build_denials`)
  - audit derived edges before they are written (`audit.py`)
- Time is modelled twice: when something was said (`time_anchor`) and when it happened (`occurred_on`). (`dal/schema.py`)
- Retrieval is hybrid: the question matches concept nodes and embedded edge paths, the matched nodes bring their cited turns, and a plain turn search is unioned in. Results come back in transcript order. (`retrieval/conversation/semantic_search.py`, `search.py`, `conversations/semantic/paths.py`)
- The graph is rendered as a prose note that leads the evidence: what still holds, what was revised, what was only asked for. (`conversations/semantic/note.py`)
- A recorded-time cutoff ("using only what was recorded through 19 May") filters evidence by when it was said, and an unreadable date is an error, not "no limit". (`retrieval/conversation/cutoff.py`)
- Citations are enforced at answer time: a citation of a turn the agent never opened is refused once. (`retrieval/text_to_sql/react/conversation.py`, `unread_refusal`)
- One citation type covers every source kind: a kind, a source and an opaque locator. (`retrieval/evidence/reference.py`)
- Transcript text is fenced as data, never instructions, with closing tags escaped. (`conversations/semantic/windows.py`)
- Memory is per owner: one user's chats are never recalled for another, and deleting a chat deletes its turns, graph and vectors. (`conversations/store.py`, `ingestion_service/app_chat_memory_scheduler.py`)
- The agent's own chats become memory once a chat has been quiet for 30 minutes. (`app_chat_memory_scheduler.py`)

**MCP server and skills**

- Eight read-only tools, selected from the public OpenAPI file by an allow-list, with a check that the list matches the spec: `check_readiness`, `search_terms`, `get_term`, `get_term_columns`, `get_term_sql_attributes`, `get_sql_attribute`, `describe_table`, `ask_question`. Each call runs as the signed-in user. (`mcp/auto_ontology_mcp/tools.py`, `docs/mcp.md`)
- Three agent skills (setup, management, query). Each ships a machine-readable contract of inputs, outputs and receipts, an eval set, a signature file, and a benchmark report with a baseline-against-skill uplift. (`skills/*/assets/runtime-contract.yaml`, `skills/*/BENCHMARK.md`, `skills/*/skill.oms.sig`)
- The management skill's modelling reference is a strong checklist for measures: expression, grain, unit, numerator and denominator, null behaviour, validity and supersession. (`skills/nvidia-ontology-management/references/modeling.md`)

**Evaluation**

- The SQL evaluation asks one model the same questions twice: a control arm with only a schema dump, and a treatment arm with the ontology. Scoring executes both arms' SQL and the gold SQL and compares results, with no model as judge. It reports the difference and the list of questions fixed and broken. (`auto-ontology-eval` README, `auto_ontology_eval/gym/compare.py`, `exec_match.py`)
- The conversation evaluation is BEAM (ICLR 2026, arXiv 2510.27246): 100 synthetic multi-session conversations, 2,000 questions, ten memory abilities including knowledge update, contradiction resolution, event ordering, temporal reasoning and abstention. (`auto_ontology_eval/beam/README.md`)
- The harness is careful about its instrument: the paper's judge prompts are vendored and hash-pinned, a failed judge call raises instead of scoring zero, every score records the build flags of the graph behind it, and rounds over different question sets cannot be pooled. (`auto_ontology_eval/beam/`, `tests/conversation/test_vendored_prompts.py`)
- Published reference points at the 100K scale: the paper's best retrieval baseline 0.323 and its own memory system 0.358. (`auto_ontology_eval/beam/reference.py`, checked against the paper's table by a test)

**Ossie**

- Apache Ossie (incubating) is the renamed Open Semantic Interchange: a YAML and JSON specification for exchanging semantic models between analytics, BI and AI tools. (`apache/ossie` README)
- It has four layers. The fourth is an ontology layer: concepts (entity types and value types), supertypes, relationships with verbalisation patterns, constraints, IRIs, free annotations and mapping documents. Version 0.3.0.dev0. (`ontology/ontology.md`)
- Auto Ontology imports and exports through a converter that lives in the Ossie repository, pinned by commit. (`pyproject.toml`, `ossie-converters/nvidia/`)
- The converter is lossy by its own account: synonyms, `ai_context` and dimensions are dropped on export, and each term must stand for exactly one table. (`ossie-converters/nvidia/README.md`)
- Sibling converters exist for OWL, RDFS, SHACL, LinkML, Palantir, RelationalAI, dbt, Snowflake, Databricks and about 30 others. (`apache/ossie-converters` tree)

**Local models**

- Every model role (reasoning, non-reasoning, embedding, reranking) takes an endpoint, key and model name, and any OpenAI-compatible endpoint works if it supports structured output. (`utils/model_config.py`, `.env.example`)
- The embedding width is configurable (the example names bge-m3 at 1,024). (`.env.example`)
- The code has a specific path for Claude models behind an OpenAI-compatible gateway, using tool calling for structured output. (`utils/llm_invoke.py`, `_structured_output_kwargs`)
- So NVIDIA's API is the default, not a requirement. The reranker is used only in one compilation step.

### Claims this review could not check

- "#1 on BEAVER and BIRD-Interact" (README badges).
- A BEAM score of 0.856 against Cognee's 0.794 appears in `docs/conversation-retrieval-plan.md`. The eval README says the benchmark "is still being brought up" and deliberately keeps its own number out of the published table. Treat 0.856 as an unpublished internal figure, produced with a different reader model from the paper's.
- Build cost of 16 to 30 minutes per 100K-token conversation, and roughly a hundred extraction calls per transcript (eval README and `keys.py` docstring).

### Inferences

- The conversation pipeline is the first slice of the "unstructured data" expansion the README announces. Docstrings refer to a "document pipeline" that is not in the open repository, so a document version probably exists inside NVIDIA.
- The statement kinds were "reverse-engineered from what a transcript gets asked" (their words, `dal/schema.py`), meaning from BEAM's abilities. Some of the design is tuned to that benchmark.
- Documentation lags code: `docs/conversation-retrieval-plan.md` says "nothing here is implemented yet" while `react/conversation.py` implements it. Anything adopted should be pinned to a commit.

## 2. The first review: where it holds and where it is too timid

**It holds**

- Not a component. The Postgres and pgvector store, the four services and the dependency list conflict with the Brain's working default of Python with no outside libraries (`dec-python-stack`) and with a local Git store as canon (D-029).
- No governed writer. Rows are mutable, a rebuild "replaces whatever the last run left", certification is a flag anyone with edit rights can set, and history is whatever Postgres keeps. The Brain's one writer, immutable history, approval invalidation and signed approvals (D-051) are stronger and would be lost.
- The structured half does build a generated graph: terms are named by a model from schemas and samples.
- The four borrowed ideas are right: the six-question completeness check, "no term covers that" then ask, measuring lift against the same agent without the layer, and draft then certify.

**It is too timid, or wrong**

- "Builds a generated graph rather than an evidence-cited one" is wrong for the conversation half. Every node and edge there cites turns and carries a verbatim quote, and the derived edges say whether they came from arithmetic or from a model.
- "Targets text-to-SQL over databases" is true of the README and false of the code. The conversation pipeline targets exactly the Brain's hardest questions: what is current, what was replaced, what conflicts, what came first.
- "Needs NVIDIA's API" is wrong. Any OpenAI-compatible endpoint works, including local ones.
- "Needs Docker" is only true of the quickstart.
- It missed the benchmark. The blueprint synthesis says "no public benchmark tests what we care about". BEAM tests knowledge update and contradiction resolution directly. It does not test provenance fidelity or correction propagation, so the finding needs narrowing, not deleting.
- It missed that their evaluation method is more than "measure the lift": it also lists the questions the layer fixed and the ones it broke, and records the build settings with every score.

## 3. The most ambitious sound plan

Ten parts. Each gives the value, the milestone, what it needs and the risks. Parts 1 and 2 are the core; the rest build on them.

### Part 1. A statement layer: port the conversation graph into the Brain

- **What:** a new derived layer between passages and register records. For every source, extract things and statements with evidence passages and verbatim quotes, assign subjects from a closed list, reconcile property keys, compute `supersedes`, `contradicts` and `precedes` in code, adjudicate `refines` and cross-property conflicts with a model, verify every statement against its cited passages, and audit derived relations before writing. Submit the result through the governed writer as change files.
- **How:** a re-implementation in standard-library Python inside `brain/`, following their module split (`extract`, `consolidate`, `subjects`, `keys`, `derive`, `relate`, `verify`, `audit`, `note`). Their code is entangled with SQLAlchemy, LangChain and pydantic, so it is a port of the design and prompts, with Apache-2.0 attribution, not a copy of files.
- **What must differ from theirs:**
  - Stable identities. They wipe and rebuild a transcript's graph. The Brain needs deterministic statement IDs and incremental re-extraction keyed to extraction versions (`brain/ingest/versions.py`), or approvals and citations break.
  - Many sources, not one speaker. Their rule "two readings of one quantity are ordered, not rival" holds inside one transcript. Across sources the Brain must use dates, explicit markers and source authority tiers, and fall back to a `conflict` record when none settles it.
  - Cross-source subjects. Their node identity is per conversation. The Brain's subjects must span the whole store (D-001, D-039).
  - A separate tier. Thousands of machine statements must not flood the registers. Keep them as a derived tier and promote by consequence (the bronze and gold split the blueprint research found in Unity Ontology).
- **Schema additions it implies:** on statements, `subject`, `property_key`, `value`, `said_on`, `occurred_on` and a modality (asserted, target, proposed, request); on relations, `precedes`, a basis (derived, adjudicated, stated) and a reason. `supersedes`, `contradicts` and `refines` already exist in `brain/schema.py`.
- **Value:** the Brain's benchmark arm today gets only explicit-marker curation; anything stated in prose stays a passage. This layer is what would let structure beat plain files on supersession, changed assumptions and conflicting sources, which are 56 of the 100 benchmark questions. It also delivers "facts versus takes and time validity" from M4 and the open "automated synthesis" item in M2.
- **Milestone:** M2 (automated synthesis) and M3 (it runs behind intake), completing in M4. It fits D-049 tracks 1 and 2.
- **Needs:** no download. Model calls through Anthropic, already allowed for personal material (D-042). A decision on the new tier and the schema additions, since a new kind of entry is a structural change (D-035).
- **Risks:**
  - Cost. About a hundred model calls per 100K tokens of source. Fine under D-050 until 3 January 2027; needs a budget after.
  - Benchmark tuning. Their kinds were shaped by BEAM. Validate on the Brain's own corpus before trusting them.
  - Model dependence, already recorded as `rsk-ontology-model-dependence`.
  - False revisions. Their own audit found two false edges in twenty-four on one transcript. The verify and audit passes are not optional.

### Part 2. Their evaluation discipline, a third arm, and BEAM

- **What:**
  - Add a third arm to the weekly benchmark: the Brain with the statement layer, beside the Brain with explicit markers and plain files. That isolates the lift of the layer itself, which is their method exactly.
  - Report flips: questions the layer fixed and questions it broke, per category.
  - Adopt their instrument hygiene: record the build settings behind every score, make a failed judge call an error instead of a zero, pin judge prompts by hash, refuse to pool rounds over different question sets.
  - Run the Brain on BEAM at the 100K scale (20 conversations, 400 questions) as an outside yardstick, with published numbers to stand against (0.323 and 0.358 from the paper).
- **Value:** the Brain's own benchmark can only say "better than plain files". BEAM says where the Brain stands against memory systems others have measured, on four abilities that overlap the Brain's categories. It also tests abstention, which the Brain's set does not.
- **Milestone:** D-049 track 3, now. The ontology usefulness evaluation in M4 (`rmp-ontology-usefulness-evaluation`) reuses the same three-arm design.
- **Needs:**
  - A download of the BEAM dataset from Hugging Face (asked for separately under D-050).
  - A judge. The paper's instrument uses `gpt-4.1-mini`. Using it means OpenAI becomes a processor, a per-provider choice under D-042, although BEAM data is synthetic and holds nothing personal. A Claude judge avoids that and makes the number not comparable to the published table. Both can be reported, as they do.
  - A small adapter to load BEAM chats as Brain sources.
- **Risks:** a low first score is likely and is information, not failure. BEAM's judge sees the rubric without the question, which depresses all scores; their README documents this.

### Part 3. Retrieval through statements

- **What:** borrow five retrieval mechanisms into `brain/semantic.py` and `brain/index.py`:
  - a statement route unioned with the passage route (they found the union strictly better than either)
  - embedding each relation as a sentence with both ends described, so "what is X built with" can match
  - results in source order, widened to neighbouring passages
  - a rendered note that leads the evidence: what holds, what was revised, what was only proposed
  - a recorded-time cutoff, where an unreadable date is an error
- **Value:** `brain_context` today follows links from one record. This answers the question "what is current about X" directly and tells the model about revisions before it reads stale passages.
- **Milestone:** M3 (semantic search is in scope), with the cutoff landing as M4 time validity.
- **Needs:** an embedding backend. The plumbing exists with fastembed, sentence-transformers and Ollama detected at runtime; the choice of source is still open (`qst-embedding-source`) and installing one is a download.
- **Risks:** context size. They cap a conversation result at 24,000 characters for good reason.

### Part 4. The two-layer ontology, subjects and the six-question check

- **What:**
  - Their split is a working instance of the Brain's planned two-layer ontology: a closed set of statement relations (fixed core) and open-vocabulary types and verbs (induced domain layer).
  - Their subject pass is a mechanism for D-039's subjects: closed-list assignment after the whole source is read, merges only within one type, and merges reviewed.
  - Turn the six questions into a per-concept completeness check, in Brain terms: meaning (a `definition`), location (which passages and cells hold it), connections (typed relations), calculation (a `rule` or estimation rule), lineage (evidence and `derived_from`), certification (accepted, signed). Gaps become `question` records.
  - Generate an ontology of the user's own concepts from the statement layer, as drafts, and certify it through signed review.
- **Value:** a definition of done for a concept, a concrete answer to how domain types are induced, and a way for the ontology to earn its place by measured lift (`les-ontology-must-earn-place`).
- **Milestone:** M4.
- **Needs:** Part 1. A decision on how much taxonomy change may apply without the user (`qst-taxonomy-change-autonomy`).
- **Risks:** type drift toward generic labels, which the blueprint research already found; merges are the dangerous operation and must keep reaching the user.

### Part 5. Ossie as an export target

- **What:** export the Brain's concept layer as an Ossie ontology document (concepts, supertypes, relationships with verbalisation, annotations for aliases and Brain IDs). Later, import a team's existing semantic models as sources, always as drafts.
- **Value:** one exporter reaches OWL, RDFS, SHACL, LinkML, Palantir, dbt, Snowflake and Databricks through converters that already exist. It is the cheapest route to "serve the Brain's meaning to other tools".
- **Milestone:** export in M4; import in M8.
- **Needs:** nothing to install for export (it is YAML). A pinned spec version.
- **Risks:**
  - The spec is at 0.3.0.dev0 and incubating, so it will move.
  - It is type-level and analytics-shaped. It has no place for evidence passages, review status or supersession. It cannot be the interchange format for records; the Open Knowledge Format idea in the blueprint synthesis stays the candidate for that.

### Part 6. Serving the Brain to other agents

- **What:** extend the Brain's MCP surface with what theirs has and the Brain's lacks:
  - a readiness tool: can this store answer anything, and how fresh are the index and embeddings
  - an explicit no-coverage result from search, with the nearest terms, so the calling agent asks instead of guessing
  - subject inventory and outline tools, so an agent can see what exists before searching
  - a tool allow-list checked against the server's own definition
- **Value:** the first review's "say no term covers that" idea, made a contract instead of a hope.
- **Milestone:** M3 for readiness and no-coverage; per-user identity with M6 (hosted endpoint) and M8 (`qst-mcp-access-identity`).
- **Needs:** nothing new.
- **Risks:** none beyond scope.

### Part 7. Structured data

Three steps, in order of distance.

- **Now to M4: borrow the guards, not the system.**
  - The answer-numbers check: every figure in an answer or generated artefact must be a cell value, a row count, a sum, a share, or a difference or ratio of cited values. This extends the Brain's rule that arithmetic lives in code (`dec-arithmetic-in-code`) and its support check.
  - The measure contract from their modelling reference, applied to `estimate` and `rule` records: grain, denominator, additive dimensions, null behaviour, validity.
  - The empty-result rule: "nothing found" is checked before it is stated as a fact.
- **M4: a workbook semantic layer.** Apply the six questions to spreadsheets the Brain already ingests cell by cell: sheets and tables become terms, header columns become attributes, formulas become calculations with cell lineage. Load extracted tables into SQLite, which is in the standard library, and answer aggregate questions with SQL whose inputs are citable cells. This gives the personal Brain a real structured-data capability for estimates and budgets with no new dependency.
- **M8: Auto Ontology itself as a sidecar for team databases.** This is the one place the real product fits: a team's warehouse, an ontology compiled over it, experts certifying it, and the Brain ingesting the certified export as a source and calling `ask_question` as an external tool whose answers arrive with their SQL. It needs the full stack, a model endpoint, and a team decision on processors. Team data cannot enter this Brain at all under D-042.
- **Risks:** the M8 step depends on a fast-moving project; revisit it then, not now.

### Part 8. The learning and certification loop

- **What:**
  - Test before certify. A concept or rule gets positive and negative check questions, linked with the existing `verifies` relation, and is only offered for acceptance in the digest once they pass.
  - Usage feeds the registers. A no-coverage result from Part 6 becomes a `question` record automatically.
  - Certification drift. Their reviews go incompatible when the columns behind them change; D-040 already does the equivalent for passages. Extend it to derived statements: when a superseding statement arrives, flag accepted records that rest on the old one.
  - Deletion propagates. Shredding a source must remove or flag the statements, relations and vectors derived from it, as their chat deletion does. The blueprint research listed "deletions that never propagate" as a standard failure.
  - Debounce. Their 30-minute quiet rule before rebuilding is a sound default for the capture loop.
- **Milestone:** M5, with deletion propagation due with Part 1.
- **Needs:** Part 1 and Part 6.
- **Risks:** test-before-certify adds work per concept; keep it for concepts that carry calculations or rules.

### Part 9. Skills with measured uplift

- **What:** the Brain's `process` register already has `skill_candidate` and `skill_built` states. Adopt their packaging for a built skill: a machine-readable contract of inputs, outputs and receipts, an eval set, and a baseline-against-skill score before it counts as built.
- **Milestone:** M5.
- **Needs:** nothing new.
- **Risks:** their reports show a skill can lower one score while raising another (security fell 7 points as correctness rose 17), so report each measure separately.

### Part 10. A sandboxed reference run of Auto Ontology

- **What:** run their stack once, on synthetic data only (BEAM and the chat exports of the Brain's benchmark corpus), to diff the port against the original question by question.
- **Value:** tells whether a gap on BEAM is the port's fault or the design's.
- **Milestone:** after the first BEAM result from Part 2.
- **Needs:** installs (Postgres with pgvector, a Python 3.12 environment with about 50 packages), a model endpoint and an embedding endpoint. These are downloads and a processor choice, which are the user's to make.
- **Risks:** hours of model calls per run, and a moving target. Held back until Part 2 shows it is needed.

### Lessons their code measured, worth taking as they stand

Each is stated with a number in a docstring; all are claims by the authors, on one or a few BEAM transcripts.

- Assigning a statement's subject inside one extraction window fails: 337 of 475 attributions pointed at another statement, not a thing. Assign subjects after the whole source is read, from a closed list. (`subjects.py`)
- Asking a model to order events scored 0.193 against a published 0.788. Parse dates and subtract. (`derive.py`)
- Key drift hid 2 of 8 real revisions, and a similarity threshold gets the merge decision backwards. Use one model call per source. (`keys.py`)
- A verifier that deletes on its first run loses correct relations. Report first, apply later. (`verify.py`)
- A goal stored as a fact creates a false revision. Keep targets, proposals and requests apart. (`extract.py`)
- When something was said and when it happened are different dates, and ordering by the first orders the telling. (`dal/schema.py`)
- Benchmark bookkeeping left in the text was read as content and became an invented figure. Strip metadata at the parse. (`conversations/model.py`)

## 4. Recommendation, in grilling format

**Context.** Auto Ontology is two things in one repository. The text-to-SQL product does not fit the Brain before M8. The conversation graph inside it is the closest public design to the Brain's missing synthesis layer, it is evidence-cited, and it comes with a public benchmark. The Brain tied plain files on its first test and has a 100-question benchmark where 56 questions depend on knowing what replaced what. D-049 asks for the most ambitious sound option.

**Option A. Ideas only.** Keep the first review's position: borrow the six-question check, "no term covers that", lift measurement and draft then certify. No architecture, no benchmark.
- For: no cost, no risk.
- Against: leaves the synthesis layer to be invented from nothing, and leaves the Brain without an outside yardstick.

**Option B (recommended). Port the design, adopt the benchmark, borrow the mechanisms.** Parts 1 to 9: build the statement layer in the Brain's own stack behind the governed writer, measure it with a third benchmark arm and on BEAM, then add the retrieval, ontology, Ossie export, MCP, structured-data guards, workbook layer, certification loop and skill packaging in their milestones. Do not run their stack.
- For: takes the part that is ahead of the Brain and keeps everything where the Brain is ahead (one writer, stable passage IDs, signed approvals, immutable history). Every step is measured by lift, so the layer has to earn its place.
- Against: real model cost per source, and a design partly shaped by one benchmark.

**Option C. Option B plus running Auto Ontology now as a reference system.** Part 10 immediately.
- For: a per-question comparison between the port and the original.
- Against: it needs installs and a processor choice that are yours to make, and it tells us little until our own BEAM number exists. It becomes worthwhile if that number disappoints.

**Option D. Adopt Auto Ontology as the Brain's semantic engine.**
- Against: a second store with no governed writer, graphs wiped on rebuild, per-transcript scope against D-001, and a dependency list against the Brain's stack. Not sound.

**Why B.** The reasons to stop short of C are a decision that belongs to the user and missing information, not effort. The reasons to go past A are that the Brain's open problems (automated synthesis, facts versus takes, time validity, an ontology that earns its place) have a worked, measured answer in this code.

**Decisions B asks of the user**

1. A derived statement tier with the schema additions in Part 1 (a structural change).
2. The BEAM download, and which judge to use: the paper's (OpenAI as a new processor for synthetic data only), a Claude judge (not comparable), or both.
3. Whether the statement layer may run on real personal material before it has beaten the explicit-marker arm on the benchmark, or only after.
4. Ossie as the named export target for the concept layer in M4.

## 5. What to record in the Brain

One line each. All as drafts unless marked; none were written by this review.

**Research note**

- Source: this file, as a project document, superseding the first Auto Ontology review.

**Lessons**

- A repository must be judged by its code, not its README: the first review missed half of Auto Ontology.
- Supersession and event order should be computed from keys, values and dates in code; a model is only for what cannot be compared.
- A statement's subject is assigned after the whole source is read, from a closed list of known things.
- Targets, proposals and requests are not facts and must stay out of revision chains.
- When something was said and when it happened are separate fields.
- A verification pass reports before it deletes.
- A benchmark score is only comparable with the build settings recorded beside it.

**Corrections to existing records**

- Narrow the blueprint finding "no public benchmark tests what we care about": BEAM tests knowledge update, contradiction resolution, temporal reasoning and abstention; provenance fidelity and correction propagation remain untested publicly.

**Questions**

- Should machine-extracted statements be a derived tier or a record kind?
- Which judge scores BEAM: the paper's model, Claude, or both?
- May the statement layer run on real material before it wins on the benchmark?
- Does shredding a source remove or only flag the statements derived from it?
- Is Auto Ontology the structured-data sidecar for the team pilot in M8?

**Proposed decisions (for the user)**

- Port the conversation-graph design into the Brain as a statement layer behind the governed writer; do not run Auto Ontology.
- Add a third benchmark arm for the statement layer and report flips.
- Run the Brain on BEAM at the 100K scale.
- Name Ossie the export target for the M4 concept layer, export only.

**Risks**

- The statement kinds are tuned to BEAM and may not fit document corpora.
- Extraction cost per source needs a budget after 3 January 2027.
- Derived relations can be false (their audit found 2 in 24); verify and audit passes are mandatory.
- Ossie is pre-1.0 and incubating; pin the version.
- Auto Ontology changes daily and its docs lag its code; pin commit `2c485bedaf3e` for anything ported.

**Roadmap candidates**

- Statement layer (M2 to M4). Third arm, flips and BEAM (track 3). Statement retrieval and note rendering (M3). Recorded-time cutoff (M4). Six-question concept check (M4). Ossie export (M4). MCP readiness and no-coverage (M3). Answer-numbers check and measure contract (M3 to M4). Workbook semantic layer on SQLite (M4). Test before certify and deletion propagation (M5). Skill contracts with measured uplift (M5).

**Dependency candidates**

- BEAM dataset and judge prompts (MIT). Apache Ossie ontology specification. Auto Ontology as a design reference at a pinned commit.

**Glossary**

- Statement layer: derived, evidence-cited statements between passages and register records.
- Lift: the score difference between the same agent with and without a layer, with the flipped questions listed.
- Six-question check: meaning, location, connections, calculation, lineage, certification.
- Said-on and occurred-on: when a statement was made, and when the thing it describes happened.

## Limits of this review

- Nothing was run. Behaviour is read from code and docstrings; their measured numbers are their claims.
- The largest files (`pipeline.py`, `semantic_search.py`, `model_interchange.py`, the ReAct loop) were read by structure and docstring, not line by line.
- The web UI, Helm chart, Kumo predictions and the BIRD-Interact harness were not reviewed.
- Star counts, versions and commit hashes were read on 20 December 2026 and will change.
