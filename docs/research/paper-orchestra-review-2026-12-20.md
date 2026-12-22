# PaperOrchestra: review for The Brain

20 December 2026. Research and proposals only. Nothing here is an accepted decision; [docs/decisions.md](../decisions.md) stays the authority. Nothing was cloned, installed or run. Nothing was recorded in the Brain.

## How this review was done

- Repository read through the GitHub API on 20 December 2026: `google-research/paper-orchestra`, Apache-2.0, created 1 May 2026, last push 9 December 2026, about 8,000 stars. The README says it is not an officially supported Google product.
- Read in full: `README.md`, `methods/paper_writer.py` (first 400 lines), `methods/agents/literature_review_agent.py`, `utils/scholar_utils.py`, `utils/prompt_utils.py` (the no-leakage prompt), and the prompts for the outline, literature review, section writing and content refinement agents.
- Read in part: `methods/agents/content_refinement_agent.py` (the review and accept loop), `autoraters/citation_f1.py`, `autoraters/agent_review.py`, `autoraters/sxs_paper_quality.py` (structure and key logic).
- Not read: the plotting agent, `utils/paper_banana_utils.py`, the Streamlit front end, the LaTeX templates, `autoraters/lit_review_quality.py`, and the paper (arXiv:2604.05018).
- The Brain side: `docs/curation/session-team.md`, `docs/research/blueprints/README.md`, `brain/statements/`, `brain/quotes.py`, the decision register and the benchmark README.

## 1. What it really is

### Verified facts

**Shape**

- A Python program that turns two files, an idea (`idea_dense.md` or `idea_sparse.md`) and an experimental log (`experimental_log.md`), plus a conference LaTeX template and guidelines, into a compiled PDF paper. (`methods/paper_writer.py`, `write_single_paper`)
- The default model is `gemini-3.1-pro-preview` for writing and reflection, and `gemini-3-flash-preview` with the Google Search tool for literature discovery. An OpenAI backend exists. (`paper_writer.py`, `literature_review_agent.py`, `utils/llm_backend_utils.py`)
- The dataset is not in the repository. (`README.md`)

**Orchestration**

- It is a fixed pipeline in code, not agents talking to each other. Four steps run in order, each reading and writing files in a working folder (`paper_writer.py`):
  1. Outline agent writes `outline.json`.
  2. Literature agent searches, verifies, builds `references.bib` and `citation_map.json`, writes the Introduction and Related Work, and rewrites the outline.
  3. Section writing agent fills the remaining sections into `raw_draft_paper.tex`.
  4. Content refinement agent runs up to three review and revise rounds and produces the final PDF.
- The whole sequence is retried up to three times on any exception. Batches run in a process pool with a resumable log (`paper_writing_log.json`).
- "Agents" are classes with one `run` method and one prompt each. The only shared state is the outline and the citation map.

**The plan artefact**

- `outline.json` has three parts: a plotting plan, an introduction and related-work plan, and a section plan. (`methods/prompts/outline_agent.py`)
- The related-work plan is written as hypotheses to investigate: for each cluster of prior methods, a "limitation hypothesis", narrow "limitation search queries", and a "bridge to our method".
- The section plan must carry a `citation_hints` entry for every dataset, metric, optimiser, baseline and architecture mentioned, each pointing to one canonical paper. The prompt forbids guessing authors.

**Citation handling**

- Discovery and verification are separate. A fast model with web search proposes candidates as title, year and reason (10 to 15 per exploratory task, exactly one per targeted hint). (`_discover_candidates`)
- Each candidate is then looked up in Semantic Scholar by title. It is kept only if a result's title matches with a fuzzy ratio above 70 (plus 10 for a matching year), it was published before the cut-off date, and it has an abstract. (`utils/scholar_utils.py`, `_enrich_and_register_paper`)
- Kept papers go into one registry, de-duplicated by normalised title. Citation keys and BibTeX are generated in code from Semantic Scholar's metadata, not by the model. (`_generate_key`, `_generate_bibtex`)
- The outline's `citation_hints` are replaced by `citation_candidates` (verified keys), so later writers see only papers that exist. (`_inject_citations_into_outline`)
- Writers are told to cite only keys in `citation_map.json`. (all three writer prompts)
- The literature writer is told it must cite at least 90% of the collected papers. (`min_cite_paper_count=int(len(papers) * 0.9)`)
- Two timeline rules: papers after the cut-off are concurrent work, not baselines; no claim of beating a paper unless the experimental log evaluates against it. (`literature_review_agent.py` prompt)

**Verification and refinement**

- The experimental log is declared ground truth for every number. This is a prompt instruction; this review found no code that checks numbers in the output against the log.
- Every prompt ends with a "strict knowledge isolation" block: use only the materials provided, do not recall published papers, do not invent authors. (`utils/prompt_utils.py`)
- Refinement is a hill climb against a simulated reviewer. The reviewer scores Originality, Quality, Clarity, Significance, Soundness, Presentation and Contribution (1 to 4) and Overall (1 to 10). (`autoraters/agent_review.py`)
- Accept rules (`content_refinement_agent.py`): Overall up, accept and continue; Overall down, stop and keep the previous version; Overall equal, accept only if the summed gains on the sub-axes are at least the summed drops. Each round's plan, scores before and after, deltas and outcome go into a worklog JSON.
- The refinement prompt tells the model to ignore reviewer requests for experiments that are not in the log, and also says: "Never explicitly state a limitation."

**Evaluation (the autoraters)**

- Citation F1 against the real paper's reference list, with each ground-truth reference labelled P0 (must-have: baselines, datasets, core methods, metrics) or P1 (good-to-have) by a model, and recall reported separately for each. (`autoraters/citation_f1.py`)
- Side-by-side paper quality judged twice with the two papers in both orders, then aggregated, with ties counted. (`autoraters/sxs_paper_quality.py`)

### Claims this review could not check

- Any quality result. The paper and dataset were not read, and nothing was run.
- That the plotting and diagram path works as described.

### Inferences

- **Its citation check proves existence, not support.** A cited paper is real and before the cut-off. Nothing checks that the paper says what the sentence claims; the writer sees only an abstract cut at 1,500 characters. The Brain's passage-level evidence and support check are stricter by design.
- **The 90% quota works against accuracy.** Forcing nearly every found paper into the text rewards citation stuffing. It is there to lift citation recall on their metric.
- **The search plan invites confirmation bias.** It states a limitation of prior work as a hypothesis and then searches for papers documenting that limitation. Nothing searches for evidence against it.
- **The refinement loop optimises for a reviewer model's score.** "Never explicitly state a limitation" is the visible result: the system learns what pleases the judge. The blueprint synthesis already warned that confident errors are shared by LLM judges.
- **Its strength is the shape, not the checks:** a plan as an editable artefact before expensive work, discovery separated from verification, a closed evidence list handed to writers, metadata built in code, and monotonic acceptance with a full worklog.

## 2. How it compares with the Brain

**Orchestration**

- PaperOrchestra: a fixed dataflow. No agent asks or challenges another. Reliable and cheap to reason about, with no judgement between steps.
- The Brain: a standing team of sessions that message and challenge each other, one publisher, an auditor licensed to disagree (session-team.md, D-037, D-046).
- Lesson: the two are for different work. Curation is open-ended and suits a team. Producing one deliverable (a research synthesis, a wiki page, a review like this one) is a repeatable production task and suits a fixed pipeline with a plan artefact. The Brain has the team and lacks the pipeline. The blueprint research of 19 December 2026 was run as seven parallel passes and a synthesis, by hand; that is this pipeline, unwritten.

**Roles**

- Their outline agent has no counterpart in the Brain. The researcher role gathers; nobody writes a plan of hypotheses, search directions and required evidence before the gathering.
- Their literature agent is the Brain's researcher plus intake, but the Brain's intake is stronger: sources enter through the governed writer with hashes, passages and authority tiers.
- Their refinement agent is closest to the auditor and to M5's reviewed change, with a simpler rule.

**Verification and citations**

- The Brain is ahead on depth: stable passage IDs, graded quote matching (`brain/quotes.py`), statements with verified quotes and code-derived supersession (`brain/statements/`), approvals that go stale when cited text changes (D-040).
- PaperOrchestra is ahead on one thing: a **closed evidence pack at write time**. The writer cannot cite outside `citation_map.json`. The Brain validates citations after writing; it does not hand the writer a fixed pack and reject anything outside it.
- Their cut-off rule is a clean form of time validity: a synthesis is written "as of" a date and later material is labelled as concurrent, not as background. The statement layer already orders readings in time; articles do not carry an as-of date.

**Evaluation**

- Judging each pair in both orders is a cheap control for position bias that the Brain's blind judging (benchmark README, D-054) does not state it uses.
- Must-have versus good-to-have recall is a better measure of a synthesis than a single score: did it cite the sources it could not do without?

## 3. The most ambitious sound use

### Part 1. A research pipeline inside the Brain (M3 for intake, M4 for writing)

Build the Brain's own orchestra for any question that needs outside or inside sources. Stages, each with one check:

1. **Plan.** A plan record per research question: hypotheses, what would confirm and what would refute each, search directions, and the must-have evidence list. Stored as a draft `question` with linked `assumption` records, so the plan itself is curated.
2. **Discover.** Parallel searches propose candidates with a reason. Unlike theirs, each hypothesis gets a refuting search as well as a confirming one (D-005, preserve disagreement).
3. **Verify and take in.** Each candidate is confirmed against an independent index, then enters through the intake queue, guard and governed writer as a source with an authority tier. Nothing is cited that is not a source.
4. **Evidence pack.** A closed list of passage IDs and statements for this question, with the as-of date.
5. **Write.** Section writers receive only the pack. The validator rejects any citation outside it, and the support check runs per sentence.
6. **Review loop.** Accept a revision only if the support rate does not fall and the rubric score does not fall; keep a worklog per round. Stating limitations is required, not forbidden.
7. **File back.** The result becomes a cited article, and its conclusions become draft records.

- **Value:** this is the engine for the compiled wiki (D-060) and for "good answers filed back as cited articles". It also makes research runs repeatable and auditable.
- **Needs:** a web search and paper-metadata processor, which is a new processor under O-006 and the user's decision. Without it the pipeline still works over material already in the store.
- **Risks:** web content carries injected instructions; the statement backend already runs models with no tools in an empty folder, and discovery must do the same. Hill climbing on a model judge drifts; the accept rule must lean on code checks (support, quotes, numbers) first and the rubric second.

### Part 2. Three checks to add to existing code (M3 to M5)

- **Closed-pack validation** for article and wiki writing (M4).
- **An answer-numbers check in code,** which PaperOrchestra leaves to a prompt: every figure in a generated article must trace to a cited cell, passage or a computed combination of them. Already proposed in the auto-ontology review; this is a second source for the same need (M4).
- **Monotonic acceptance with a worklog** as the rule for automatic fixes in M5: a change that lowers a protected measure is reverted, and every attempt is logged with scores before and after.

### Part 3. Evaluation upgrades (M2, now)

- Judge every blind comparison in both orders and report ties.
- Add must-have and good-to-have source recall to the weekly benchmark: for each question, which passages must an answer cite, and did it?
- Give benchmark answers an as-of date, so stale-but-once-true answers are scored correctly.

### Part 4. Write the Brain's own paper with it (after the benchmark, before open-source release)

- **What:** the Brain is to be published as an open-source research project. PaperOrchestra's inputs are exactly what the Brain will have: an idea document and an experimental log (the benchmark and BEAM results). Use the pipeline, or the Brain's port of it, to produce the first full draft, with every number traced to the benchmark artefacts.
- **Value:** a real, demanding test of Part 1, and a head start on the paper.
- **Needs:** either Gemini or OpenAI access (a new processor, the user's decision), or porting the prompts to the Claude Code and Codex CLIs that D-054 already allows. The licence (Apache-2.0) permits porting with attribution.
- **Risks:** a generated paper needs the user as author and final reviewer; its related-work section inherits the existence-only citation check unless the Brain's support check is applied.

## 4. Recommendation, in grilling format

**Context.** The Brain runs research and writes syntheses through a team of sessions and by hand. It has strong evidence checks and no production pipeline for a deliverable. PaperOrchestra is a working pipeline with weak evidence checks. D-060 makes a compiled wiki a must, and D-049 asks for the most ambitious sound option.

**Option A. Borrow the evaluation ideas only.** Both-orders judging and must-have recall. No pipeline.

**Option B (recommended). Port the pattern, not the code.** Parts 1 to 3: build the Brain's research pipeline with a plan record, refuting searches, verified intake, a closed evidence pack, sentence-level support, and monotonic acceptance; add the evaluation upgrades now. Then Part 4 as its first large test once benchmark results exist.

**Option C. Run PaperOrchestra as it is to draft the Brain's paper.** Install it, give it Gemini access, feed it the idea and results.

**Option D. Replace the session team with a fixed pipeline.**

**Why B.**
- D misreads the lesson. Curation needs challenge and judgement between agents; a fixed pipeline has none. The pipeline is an addition for deliverables.
- C is held back by two things that belong to the user: a new processor (Google or OpenAI, O-006) and an install (D-050 says installs are asked for separately). It also imports the weaknesses listed above.
- A leaves the main gap open: nothing in the Brain turns a question into a cited synthesis in a repeatable way.
- B takes their shape and keeps the Brain's checks, which are the stricter ones.

**Decisions B asks of the user**
- Which search and paper-metadata service the pipeline may use (O-006), or whether it starts on in-store material only.
- Whether a research plan is a new record kind or a `question` with linked assumptions. Recommended: the second, to avoid a new register type.
- Whether Part 4 should happen, and through which models.

## 5. What to record in the Brain

One line each. Nothing was recorded by this review.

**Research note**
- PaperOrchestra (Apache-2.0, read 20 December 2026) is a fixed four-stage pipeline from idea and experimental log to a LaTeX paper; its citation check proves a paper exists, not that it supports the sentence.

**Lessons**
- Separate discovery from verification: a search model proposes, an independent index confirms, code builds the metadata.
- Hand the writer a closed evidence pack and reject citations outside it.
- A citation quota rewards stuffing; measure must-have recall instead.
- Optimising against a model reviewer teaches the writer to hide limitations.
- A fixed pipeline suits a deliverable; a team suits curation.
- Search for refuting evidence for each hypothesis, not only confirming evidence.

**Questions**
- Which search and paper-metadata processors may the research pipeline use? (Under O-006.)
- Should articles and wiki pages carry an as-of date?
- Does blind judging in the benchmark already run both orders?

**Proposed decisions (for the user)**
- Build a research pipeline in the Brain on this pattern (Option B).
- Draft the Brain's research paper with that pipeline after benchmark results exist.

**Roadmap candidates**
- Research plan records with confirming and refuting searches (M3).
- Closed evidence pack and pack validation for article and wiki writing (M4).
- Monotonic acceptance with a worklog for automatic fixes (M5).
- Both-orders judging and must-have recall in the weekly benchmark (M2).

**Risks**
- Web discovery brings prompt injection into intake; discovery calls must run without tools.
- A model judge in the accept rule can drift from quality; code checks must come first.

**Dependency candidates**
- A paper-metadata index such as Semantic Scholar, only if the user approves it as a processor.

## Limits of this review

- The paper, the dataset, the plotting path and one autorater were not read.
- No quality claim in this review rests on a run; all weaknesses named are read from prompts and code.
- Star count and dates were read on 20 December 2026 and will change.
