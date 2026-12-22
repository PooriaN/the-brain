# Track 3 benchmark: Brain versus plain files

This benchmark asks a fixed question: at a scale where reading everything is impossible, does the Brain help a model answer questions about changing work records better than the same model with the files and a good search tool?

The first usefulness test (docs/evaluation/usefulness-2026-12-19/) was a tie, 109 against 111 out of 120. Two lessons shaped this benchmark:

- The corpus was small enough to read whole, so structure could not matter.
- Six of the ten questions were contaminated, because the session transcript that wrote them was itself a source.

## What it measures

- A synthetic organisation with 10 programmes, about 520 documents and about 925,000 words (roughly 1.2 million tokens). That is more than one model context can hold.
- Document types:
  - meeting notes
  - decision memos
  - team chat exports
  - programme plans in three versions
  - component specifications, some revised
  - steering committee minutes
  - service agreement summaries
  - CSV registers: assumption log snapshots, budget tracker, component register, resourcing plan
- Every document carries a "SYNTHETIC BENCHMARK DOCUMENT" banner.
- The ground truth is built in:
  - Decisions are later superseded, by a memo, a meeting-note marker or only a chat message.
  - Assumptions are revised. Late revisions appear only in meeting prose, after the assumption log stopped.
  - Two sources disagree, some resolved later and some never.
  - Dependencies are added and removed over time, and some components are renamed.
  - The reason for a decision often sits in a different document from the decision itself.
- Older documents keep restating the values that were true when they were written. Stale answers are therefore plentiful, just as in a real archive.
- There are 100 held-out questions, each with a reference answer and a rubric:
  - supersession: 22
  - changed assumptions: 18
  - dependencies: 18
  - conflicting sources: 16
  - why questions: 16
  - plain lookups as a control: 10

## The two arms

- **Arm A, the Brain:** the model gets only the Brain MCP server, pointed at a separate benchmark store. It can use the read tools only: search, get, context, read passages, dependents and status. It has no file tools, and the tools that write to the Brain are denied.
- **Arm B, plain files:** the model gets Read, Grep and Glob over a plain copy of the corpus. It has no Brain, and reads of the benchmark store, the held-out folder and this repository are denied.
- Both arms use the same model and the same prompt, apart from one paragraph describing their access.
- Both run headless through `claude -p` with:
  - `--strict-mcp-config`
  - `--no-session-persistence`
  - `--setting-sources local`
  - `--permission-mode dontAsk`
  - a spending cap on every call

- Before any question is asked, one cheap probe per arm checks the tool list that the CLI reports. Arm A must have only the six read tools, and arm B only Read, Grep and Glob. If either is wrong, the run aborts. Every answer is checked the same way.
- Writes are blocked twice for arm A: the write tools are denied, and the server runs under a writer id that is not the store's authority.
- Known confound: the Brain's search and context results label synthetic material as "not real knowledge", while arm B sees only the banner at the top of each file. Both prompts tell the model to treat the records as real. The smoke test showed no hedging in either arm. If a full run shows the Brain arm hedging, read its scores with that in mind.

## How much curation the Brain arm gets

The Brain arm gets explicit-marker curation, which is honest but not generous. The loader (brain/bench/loader.py) reads only the corpus files, never the ground truth or the questions. A test checks that the loader imports neither. It creates records only where a document states something in a structured way that a curator would capture without interpretation:

- decision memos: decision, topic, rationale, and "Supersedes"
- "Actions and decisions" bullets beginning with:
  - Decision:
  - Assumption updated:
  - Dependency added:
  - Dependency removed:
  - Renamed:
  - Confirmed:
- assumption log rows, with a new superseding version when a later log shows a different value
- component register rows, and the "Depends on" lists in specifications

Anything stated only in prose stays as searchable passages, the same text arm B can grep. That covers a change announced in chat, a reason given in steering minutes, two sources quietly disagreeing, and an assumption revised in discussion without a marker. So the benchmark measures structure plus retrieval, not a curator who already knows the answers. Every record cites the passage that states it.

The Brain has no CSV extractor yet. The loader therefore converts each CSV into Markdown with one block per row before adding it, and says so in the source note. Arm B gets the raw CSV.

## Scoring

- A blind judge (also `claude -p`, with no tools) scores each answer separately against its rubric.
- Each rubric has three kinds of criteria:
  - must criteria, such as the current value
  - should criteria, such as the history or the sources
  - must-not criteria, such as presenting a superseded value as current
- The judge returns a verdict per criterion. The score is computed in code:
  - must counts twice, should once
  - met counts 1, partial 0.5
  - each violation subtracts a quarter of the maximum
  - the total is scaled to 0 to 10
- "Fully correct" means every must criterion is met and nothing was violated.
- The judge never sees which arm wrote an answer:
  - Answers are judged one at a time, under random labels, in random order.
  - Passage IDs, record IDs, file paths, tool names and the word "Brain" are redacted first.
  - The label key is stored encrypted, apart from the summary.

## Leak prevention

The capture hook imports every session transcript in this project into the Brain. The benchmark is only valid if no working session ever sees a held-out question. The safeguards:

- Everything generated lives under ~/.brain-benchmark/, outside the repository:
  - corpus/
  - heldout/
  - store/
  - cache/
  - runs/
  - results/
- The seed that determines the organisation and its facts is random and kept only inside the encrypted bundle. The generator code in this repository shows the kinds of questions, but not the facts or the questions themselves.
- The held-out bundle (seed, questions, reference answers, rubrics) is encrypted as follows:
  - AES-256-CTR through `openssl enc`, with a fresh IV per write
  - an HMAC-SHA256 tag, verified before decryption
  - a 32-byte master key in the macOS login Keychain (service the-brain-benchmark, account heldout)
- Only the runner decrypts, in memory. Plaintext goes through pipes and never touches disk.
- Model answers and judge verdicts are encrypted too (runs/<stamp>/details.enc).
- Benchmark sessions run from ~/.brain-benchmark/runs/<stamp>/ with session persistence off, so they leave no transcripts in this project's folder.
- They point at ~/.brain-benchmark/store, never at the real store/.
- The CLI prints counts, categories, scores, costs and times only. Never run a command that prints the bundle or details.
- Files written to the repository are only the scores-only summaries: docs/evaluation/benchmark/results-<stamp>.md.

Known limit: a working session that deliberately read the generator code and the corpus under ~/.brain-benchmark/ could guess the kinds of questions. It could not see the questions or the reference answers without the Keychain key.

## Commands

Run everything with the Homebrew Python from the repository root.

- One-off setup, already done on 20 December 2026: `/opt/homebrew/bin/python3 -m brain.bench generate`
  - This writes the corpus, creates the Keychain key and seals the held-out set.
  - Running it again refuses unless you add `--force`. That would replace the held-out set and break comparison with earlier runs.
- Show sizes and category counts: `/opt/homebrew/bin/python3 -m brain.bench status`
- Build or reuse the benchmark store: `/opt/homebrew/bin/python3 -m brain.bench build-store`
  - It rebuilds automatically when the corpus or the Brain code changes.
  - A full build takes roughly 15 to 30 minutes, because every source is its own governed commit.
- Check the set-up without spending anything: `/opt/homebrew/bin/python3 -m brain.bench run --dry-run`
- Smoke test: `/opt/homebrew/bin/python3 -m brain.bench run --limit 2 --no-repo-summary`
- Weekly full run: `/opt/homebrew/bin/python3 -m brain.bench run`

Useful options for `run`:

- `--model` and `--judge-model` (default sonnet for both)
- `--workers` (default 4)
- `--answer-budget` and `--judge-budget` (USD caps per call)
- `--category` (repeatable)
- `--rebuild-store`

## Running it weekly

- Keep the held-out set fixed, so week-on-week scores are comparable while the Brain changes.
- A weekly run:
  1. rebuilds the store if the Brain code changed
  2. answers 100 questions with each arm (200 answer calls)
  3. makes 200 judge calls
  4. writes ~/.brain-benchmark/results/<stamp>.json
  5. writes the scores-only summary into this folder
- Commit the summary if you want the trend in git.
- The run needs the login Keychain to be unlocked. Run it from a logged-in session, not a bare cron job.
- Expected cost per weekly run with Sonnet answering and judging: roughly $10 to $25.
  - This is extrapolated from the 2-question smoke test on 20 December 2026. That run cost $0.24 in total, including the two probes, and took 40 seconds wall time with 4 workers.
  - Per question, the Brain arm cost about $0.03, the plain-files arm about $0.05, and the two blind judgements about $0.03.
  - Expect harder dependency and conflict questions to need more turns, and therefore to cost more. Each run records its actual cost; read the first full result before trusting this range.
  - The hard ceiling is set by the per-call caps: 100 x (2 x $2.00 + 2 x $0.50) = $500. The answer cap is deliberately generous, so that it does not cut short the plain-files arm on its hardest searches.

## Arm C: Auto Ontology's conversation pipeline (D-053)

Arm C runs NVIDIA Auto Ontology's conversation pipeline locally as a rival to the Brain. It ingests the same corpus, builds its own statement graph and answers through its own agent. The same blind judges score it.

What runs where:

- Their code sits outside the repository, at the commits the review read:
  - ~/.brain-reference/auto-ontology at 2c485bed
  - ~/.brain-reference/auto-ontology-eval at f590d1cc
- Their dependencies are installed only in ~/.brain-reference/venv (Python 3.13, through uv). The Brain never imports their code.
- brain/bench/arm_c_worker.py runs in that interpreter. It takes one JSON request in and gives one JSON reply out, and logs to the run folder, never the terminal.
- Their store is a separate database, auto_ontology_ref, on the Brain's own Postgres (port 5433). The database `brain` and the Postgres on port 5432 are never touched.
- The worker gets every POSTGRES_* variable explicitly. When answering it logs warnings only, so question text cannot reach a log file. A count-only check after the smoke test found no question text in its logs or in auto_ontology_ref.
- Their schema comes from their own Alembic migrations.

How models are reached (D-054):

- Their code expects OpenAI-compatible endpoints. brain/bench/shim.py is a small local server that provides them:
  - It binds to 127.0.0.1 only and needs a random bearer token.
  - It never logs request bodies.
- A chat request is turned into one prompt for `claude -p` (default) or `codex exec`. Both run with no tools, no MCP servers and no session persistence.
- Tool calls and structured output are emulated: the prompt lists the tools or the JSON Schema and asks for one JSON object back.
- A reply that does not parse is retried once, then returned as an error. It is never turned into an answer.
- Embeddings come from the Brain's local fastembed model, BAAI/bge-small-en-v1.5 (384 dimensions):
  - one persistent worker under the .venv-extras interpreter (brain/bench/embed_worker.py) serves them
  - it runs offline: a model missing from the cache fails instead of downloading
  - queries and passages use the model's query and passage encodings
  - the width is probed at start and passed to their code as EMBED_DIMENSIONS
  - their vector tables of another width are dropped (in auto_ontology_ref only) before the next ingest
  - the old hashed bag-of-words embedding remains only as an explicit fallback (`--hashed-embeddings` on `overnight`)
  - the Brain arm has no neural embedding today, so this confound now counts against arm A
- A ledger records calls, seconds, tokens and dollars per phase (ingest, build, answer).

How the corpus becomes conversations:

- Their pipeline reads transcripts, not documents.
- Each programme becomes one transcript: every document in date order, one session per document.
  - A session opens by naming the document, its type and its date. The date is the turn's time anchor.
  - The document text follows in turns of at most 4,000 characters.
- Steering minutes and the CSV registers span programmes, so they form one more "organisation" transcript.
- Keeping each programme in one transcript matters. Their derive step works out supersession only within a transcript.
- Each transcript has about 540,000 characters, close to one BEAM 100K conversation, the scale their build is tuned for.
- All 11 transcripts share one scope, so the agent searches the whole corpus.

Answering:

- Their ReAct agent answers with conversation search on, called exactly as their BEAM harness calls it.
- It gets the same question prompt as arms A and B, apart from the paragraph that describes access.
- The answer model is the same Claude model as arms A and B.

Judging (D-054):

- Two judges score every answer of every arm:
  - the Claude CLI judge used by arms A and B
  - a Codex CLI judge with the same prompt
- The Codex judge runs read-only, ignores the user's Codex config and is refused if it ran any command.
- The redactions are widened for arm C's citation style (turn numbers, session numbers, scope names, "transcript"). They apply to every arm alike.
- Agreement is reported as three figures:
  - the share of criterion verdicts that match
  - agreement on "fully correct"
  - the mean score difference
- A judge reply holding two JSON objects is read as its last complete verdict. The weekly runner uses the same parser.

Commands (Homebrew Python, repository root):

- One-off setup, already done on 20 December 2026: `/opt/homebrew/bin/python3 -m brain.bench arm-c --setup`
- Check the plan without spending: `/opt/homebrew/bin/python3 -m brain.bench arm-c --programme Alder --limit 3 --dry-run`
- Smoke test (one programme slice, three questions): `/opt/homebrew/bin/python3 -m brain.bench arm-c --programme Alder --limit 3 --max-docs 8 --build-model haiku`
- Full three-arm run: `/opt/homebrew/bin/python3 -m brain.bench arm-c --limit 0`
- Answer again from the graph already built: add `--reuse-graph`

Useful options:

- `--arms` (default A,B,C)
- `--judges` (default claude,codex)
- `--build-backend` and `--build-model` for the graph build
- `--no-verify` and `--no-subject-agent` to switch off build passes. Their 100K numbers were built with both on.
- `--repo-summary`

Arms A and B in an arm C run use a private copy of the Brain store (~/.brain-benchmark/armc-store), so this command never rebuilds the weekly store.

Known limits:

- Their feature-flag table lives in the web app's schema, which is not installed, so every flag reads as unset and takes its default. The log shows a harmless error for this.
- Fixed on 20 December 2026: the weekly runner's `parse_judgement` failed when a judge wrote two JSON objects (one of 18 judgements in the arm C smoke test). Every runner now takes the last complete verdict.

### Arm C smoke test, 20 December 2026

- Setup:
  - Alder programme only, first 8 of its documents (74,000 characters), no organisation transcript
  - 3 questions: lookup, assumption, supersession
  - Graph built with haiku, verify and subject agent on. Answers by sonnet.
- Result: every path worked end to end (ingest, graph build, agent answers, both judges) for all three arms.
- Mean scores out of 10, Claude judge then Codex judge:
  - Brain: 10.0 (2 scored; 1 judgement unparseable) and 6.67
  - plain files: 9.17 and 10.0
  - Auto Ontology: 3.33 and 3.33
- Arm C's low score proves nothing. Its graph held 8 of the programme's 48 documents, so the later documents that carry supersessions were missing.
- Judge agreement on 8 answers judged by both: 92.9% of criterion verdicts, 100% on fully correct, mean difference 0.31 points. Nine answers are too few to read much into.
- Cost and time:
  - Arm C graph build: 133 calls, $0.24, about 18 minutes
  - Arm C answers: 14 calls, $0.61
  - Arms A and B answers: $0.25
  - Claude judge: $0.10. Codex judge: 184,000 tokens (subscription, no dollar figure).
  - Wall time: 17.5 minutes

### Estimated cost of a full three-arm run

- The figures are extrapolated from the two smoke tests. Treat them as orders of magnitude.
- The two smoke builds used different settings, so their call counts are not comparable:
  - Track 3 slice, subject agent on: 133 calls for about 8 extraction windows (about 17 calls a window).
  - BEAM conversation 1, subject agent off: 159 calls for 57 windows (about 3 a window).
- With the subject agent on (NVIDIA's protocol), a programme transcript of about 45 windows needs roughly 750 calls. All 11 need roughly 8,000.
- Graph build with haiku: about $15 to $30 and roughly 20 hours, because transcripts are built one after another.
- Graph build with sonnet: roughly three times the haiku cost per call, about $50 to $80.
- 8,000 CLI calls will press against the shared subscription usage limit. Plan the build over several sessions or nights.
- If the limit is hit mid-build, the shim returns errors and their code may still write a partial graph. Check the build-phase error count in the result; a build with errors is not a valid graph.
- Answers for 100 questions:
  - arm C about $20 (about $0.20 a question)
  - arms A and B about $8
- Judges: Claude about $3 to $5. Codex about 6 million tokens.
- Total: about $50 with a haiku build, about $110 with a sonnet build. The graph is built once and reused (`--reuse-graph`) for later answer runs.

## BEAM (D-053, D-054)

BEAM (ICLR 2026, arXiv 2510.27246) is an outside yardstick: long multi-session conversations probed on ten memory abilities, including knowledge update and contradiction resolution.

Data:

- Hugging Face dataset Mohammadta/BEAM (CC BY-SA 4.0), at the revision NVIDIA's harness pins (3205395e).
- The 100K scale: 20 conversations, 400 questions, 1,051 rubric nuggets, two questions per ability per conversation, 13 MB on disk.
- It lives in ~/.brain-benchmark/beam/100K/, outside the repository.
- BEAM is public, but its questions get the held-out rule: never printed and never written to the repository, because the capture hook would import them.

Arms:

- Arm A, the Brain:
  - One separate Brain store per conversation, with one source per session and passages only. BEAM has no explicit markers, so the Brain gets no curated records.
  - It answers through the Brain MCP read tools with the same tool guard as Track 3.
- Arm C, Auto Ontology:
  - Exactly their harness: one scope per conversation, their chat source and their graph build.
  - Their agent answers the bare question.

Scoring follows the paper's protocol as NVIDIA ported it:

- BEAM's own judge prompts are vendored verbatim in brain/bench/beam_prompts.py under their MIT licence and pinned by SHA-256.
- Each nugget is judged on its own and scored 0, 0.5 or 1:
  - first with the paper's prompt, which does not show the question
  - then again with the question shown, recorded separately
- A failed or unparseable judge reply raises. It never scores zero.
- Event ordering is also scored as Kendall tau-b over aligned events.
- Abilities are averaged per conversation, then across conversations.
- Two headline figures are reported:
  - `overall` uses nuggets for every ability
  - `overall_paper_metric` uses tau for event ordering

Not comparable with published scores:

- The judges are the Claude and Codex CLIs with current models, not the paper's gpt-4.1-mini (D-054).
- The paper's published references, 0.323 for RAG and 0.358 for LIGHT at 100K, are context only.
- Re-judging the same answers with a different judge moved NVIDIA's score by 0.035, so expect differences at least that large.

Commands:

- Download, already done on 20 December 2026: `/opt/homebrew/bin/python3 -m brain.bench beam fetch`
- Counts: `/opt/homebrew/bin/python3 -m brain.bench beam status`
- Smoke test: `/opt/homebrew/bin/python3 -m brain.bench beam run --conversation 1 --ability knowledge_update --ability contradiction_resolution --limit 3 --build-model haiku --no-subject-agent`
- Full run (all 20 conversations, both arms, both judges): `/opt/homebrew/bin/python3 -m brain.bench beam run`

### BEAM smoke test, 20 December 2026

- Setup:
  - Conversation 1, 3 questions (2 contradiction resolution, 1 knowledge update)
  - Arm C graph built with haiku, verify on, subject agent off: 159 calls, $0.52, about 25 minutes
  - Answers by sonnet
- Every path worked end to end.
- Scores, nuggets without the question, Claude judge then Codex judge:
  - Brain: 0.125 and 0.781
  - Auto Ontology: 0.938 and 0.906
- With the question shown:
  - Brain: 0.188 and 0.281
  - Auto Ontology: 0.906 and 0.656
- Judge agreement on nugget verdicts: 56% for the Brain's answers, 67% for Auto Ontology's.
  - The Brain's answers split the judges widely when the question was hidden, which is the protocol defect NVIDIA documents.
  - Three questions are anecdote, not a result.
- Cost and time:
  - Answers: Brain $0.14, Auto Ontology $0.28
  - Claude judge: 36 calls, $0.44. Codex judge: 36 calls, 756,000 tokens.
  - Wall time: 32 minutes

### Estimated cost of a full BEAM run

- Arm C graph builds for 20 conversations of about 57 windows each:
  - subject agent off, haiku (as in the smoke test): about 3,200 calls, $10, 8 to 9 hours. Not NVIDIA's protocol.
  - subject agent on (their protocol), at the Track 3 rate of about 17 calls a window: roughly 19,000 calls. That is about $35 to $60 with haiku or $110 to $190 with sonnet, and well over a day of wall time.
- Answers for 400 questions:
  - Brain about $18
  - Auto Ontology about $36
- Judges, about 5,000 calls each:
  - Claude about $60
  - Codex about 100 million tokens
- Total: about $125 with the protocol switched off and haiku, up to about $300 under their protocol with sonnet.
- The build call count is the binding constraint on a shared usage limit.
- Add `--no-question-pass` to halve judge calls if only the paper-comparable figure is needed.

## Overnight run: everything, unattended

`/opt/homebrew/bin/python3 -m brain.bench overnight` runs four stages in order:

1. Rebuild arm C's private Brain store if its corpus or code stamp is stale.
2. Build arm C's graph over the whole corpus: 11 transcripts, verify and subject agent on.
3. The full three-arm benchmark: 100 questions, arms A, B and C, Claude and Codex judges.
4. BEAM in full: 100K scale, 20 conversations, 400 questions, arms A and C. Arm C is built with NVIDIA's protocol (verify and subject agent on). Both judges, with and without the question.

Resuming:

- Every finished transcript build, answer and judgement is a sealed checkpoint under ~/.brain-benchmark/runs/<name>/state/.
- A restart skips finished stages and items. It resumes the latest unfinished `*-overnight` run unless `--fresh` is given.
- A failed answer (timeout, crash, unknown error) is asked again, up to three times, then kept as failed. An answer that hit its own spending cap is kept.
- A pidfile (~/.brain-benchmark/overnight.pid) stops a second copy.
- A killed arm C ingest leaves their upload lease for an hour; a restart within that hour fails the ingest and needs another start later.

Usage limits:

- A Claude or Codex CLI call that hits a usage limit is not recorded as an error.
- The run waits until the limit resets and retries. The reset time is read from the message where possible; otherwise it backs off 5, 10, 20, then 30 minutes at a time.
- Waiting is capped at 12 hours in total over all sessions of a run (`--limit-cap-hours`). When the cap is spent, the run stops with status "paused". Start it again, with a higher cap if needed, to continue.
- Every wait is logged, times only, in results/<name>/usage-limits.jsonl.
- Their LLM client timeout is raised above the cap, so arm C's builds survive a wait.

Output, counts and scores only:

- ~/.brain-benchmark/results/<name>/: progress.json, run.log, usage-limits.jsonl, track3.json, beam.json, summary.json and summary.md
- docs/evaluation/benchmark/results-<name>.md: the scores-only summary
- Answers, judgements and labels stay sealed in ~/.brain-benchmark/runs/<name>/.

Commands (start from outside the repository):

- Check prerequisites without spending or changing anything: `/opt/homebrew/bin/python3 -m brain.bench overnight --dry-run`
- Start detached: `cd ~/.brain-benchmark && PYTHONPATH="$REPO" nohup caffeinate -i /opt/homebrew/bin/python3 -m brain.bench overnight < /dev/null > ~/.brain-benchmark/overnight.out 2>&1 &`
- Follow it: `tail -f ~/.brain-benchmark/results/*-overnight/run.log`

Defaults: sonnet answers, judges and builds; `--build-model haiku` makes the builds about three times cheaper. BEAM graphs are built three at a time (`--beam-build-workers`).

## Files

- brain/bench/world.py: seeded ground truth and document schedule
- brain/bench/corpus.py: renders documents and checks every fact is stated where it was placed
- brain/bench/questions.py: questions, reference answers and rubrics
- brain/bench/crypto.py: sealing, plus the Keychain key store
- brain/bench/loader.py: builds the benchmark store through the real Brain service
- brain/bench/runner.py: both arms, the blind judge, scoring and summaries
- brain/bench/cli.py: the `python3 -m brain.bench` entry point
- tests/test_benchmark.py: generator, encryption round trip, loader, scoring and the runner with fake CLI backends
- brain/bench/clis.py: plain text calls through the Claude Code and Codex CLIs
- brain/bench/shim.py: the local OpenAI-compatible endpoint over those CLIs, with local neural embeddings
- brain/bench/arm_c.py: arm C (corpus to transcripts, pipeline orchestration), both judges, agreement, the three-arm run
- brain/bench/arm_c_worker.py: runs inside ~/.brain-reference/venv and calls Auto Ontology's code
- brain/bench/beam.py: BEAM download, Brain loader, scorer and run
- brain/bench/beam_prompts.py: BEAM's judge prompts, vendored verbatim (MIT)
- brain/bench/embed_worker.py: the persistent fastembed worker behind the shim's embeddings
- brain/bench/overnight.py: the resumable overnight run
- tests/test_bench_arm_c.py and tests/test_beam.py: the shim, arm C, judges and BEAM with fake backends
- tests/test_bench_overnight.py: embeddings, usage-limit waits, the judgement parser and the overnight run with fakes
