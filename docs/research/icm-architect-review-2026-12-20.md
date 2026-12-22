# icm-architect: review for The Brain

20 December 2026. Research and proposals only. Nothing here is an accepted decision; [docs/decisions.md](../decisions.md) stays the authority. Nothing was cloned, installed or run. Nothing was recorded in the Brain.

## How this review was done

- Repository read through the GitHub API on 20 December 2026: `RinDig/icm-architect`, default branch `main`, last push 24 October 2026, MIT licence, about 14,000 stars.
- Read in full: `README.md`, `SKILL.md`, `references/core.md`, `references/forms.md`, `references/system-map.md`, `references/bundle-from-sources.md`, and the templates `context-map-schema.md`, `context-map-node.md`, `claim.md`, `bundle-schema.md`, `source.md`.
- Read in part: the docstrings and first 60 lines of `scripts/quotes.py` and `scripts/links.py`.
- Not read: `scripts/viz.py`, `scripts/index.py`, the remaining templates, and the paper the method cites (arXiv:2603.16021).
- The Brain side: `brain/schema.py`, `brain/vault.py`, `brain/project.py`, `brain/signing.py`, `store/records/spc-the-brain.json`, the decision register, the register framework and the blueprint synthesis.

## The user's question, answered first

Should the Brain adopt this, given that the folder structure for spaces was one of the key open topics?
**Short answer: interesting to absorb, not to adopt as storage. And the record says something a little different from the memory.**

What the Brain's record actually holds (verified):

- **Spaces are records, not folders.** `space` is a record kind with prefix `spc-` (`brain/schema.py`, `KIND_PREFIX`). A space needs only a `title` and a `space_type`, and has two states, `active` and `archived`.
- **Membership is a field.** Any record may carry `space: "spc-..."`, and the validator checks only that it starts with `spc-`. The vault export turns that field into a `part_of` link (`brain/vault.py`).
- **One space exists.** `store/records/spc-the-brain.json`, type `software_product`, with a `packs` list (`universal_core`, `arc42_software`). Its own qualification reads: "What a space is in general is still open (O-010); this is the first instance."
- **The store is flat by kind and has no folder per space.** `store/` holds `records/`, `sources/`, `articles/`, `changes/`, `artefacts/` and the statement tier. The only place a space appears in code besides the schema is the approval quorum per space (`brain/signing.py`, `required_approvals`).
- **Folders already exist as generated views, grouped by kind, not by space.** The Obsidian export writes `Decisions/`, `Risks/`, `Spaces/` and so on (`brain/vault.py`, `FOLDERS`). Project working sets are generated folders with a manifest (`brain/project.py`).
- **The standing recommendation is against folders as the place knowledge lives.** The blueprint synthesis of 19 December 2026 says identity must be separate from location: keep the canonical store fixed and generate the folders humans browse. D-034 says Obsidian and the HTML site are generated graph views.

So the key topic was the **spaces and subjects model** (D-039, D-047), and the browsable structure was to be **generated**. No decision or open question in the register is about a folder structure for spaces as storage.

What is still open (O-010, and gaps this review found in the code):

- How a space's registers relate to those of its sub-spaces (a proposal exists from 19 December 2026, not a decision).
- A worked example, such as a sales team.
- Not modelled at all yet: a parent link between spaces (nesting is accepted in D-039 but the schema has no field or rule for it), a `subject` kind, a registry of space types and the packs each selects, and agents attached to spaces.
- `qst-first-generated-views` (which generated human views come first) is still open and is the question icm-architect speaks to most directly.

Where the memory is right: the shape of what a person or an agent opens when they enter a space is unsettled, and icm-architect is a worked, opinionated answer to exactly that.

## 1. What it really is

### Verified facts

- **It is a skill, not software.** One `SKILL.md` (13 KB), four reference documents, 14 Markdown templates and four standard-library Python scripts. There is no server, package or test suite. (`README.md`, tree)
- **The method.** "ICM" (Interpretable Context Methodology) replaces orchestration code with folder structure: numbered folders carry order, hierarchy scopes context, plain Markdown files carry state. (`SKILL.md`)
- **Ten invariants** (`SKILL.md`), the ones that matter here:
  - one folder, one job
  - a small entry file, `AGENTS.md`, under about 60 lines, that routes and holds no content
  - every working folder has a contract, `CONTEXT.md`: inputs as exact paths, a numbered process, outputs, and exactly one check
  - factory (stable reference) kept apart from product (per-run output)
  - every step ends at a check by a person, a script or a small model; a non-human check writes `check.md` with `pass` or `fail: <why>`
  - load only what the step needs, under about 8,000 tokens
  - one home per fact; generated indexes are never hand-edited
  - status lives on disk
  - a new unit of work is a copy of a template
- **Three primitives:** sequence (numbered steps), shelf (a folder of same-shaped files), catalog (a small file that points down). (`SKILL.md`)
- **Five forms** (`references/forms.md`):
  - Pipeline: a production line of stages.
  - Record library: the unit is a record with a status line; a template is the schema.
  - Knowledge bundle: layered notes with typed frontmatter (`type`, `layer`, `access_tier`, `strength`), always-load first, evidence last.
  - Context map: an organisation as a graph, with a closed set of node types (team, job, process, data-asset, governance, pattern) and scored process nodes (`ai-level`, `value`, `pain`, `consumes`, `produces`). A pattern needs three independent occurrences. (`assets/templates/context-map-schema.md`, `context-map-node.md`)
  - System map: a tree someone will edit, as object cards, process cards and a change-impact index, each card with "Hits" and "Does not hit". Universes: live, leftover, ghost. (`references/system-map.md`)
- **Two modes.** Build (from a described process) and Restructure (inventory, classify every file as catalog, contract, factory, product or dead, find what points at each file, propose a migration map, copy, verify, then remove). (`SKILL.md`)
- **The walk test.** An agent with no memory must orient, act and report status from the files alone, within the entry file plus two reads. (`SKILL.md`)
- **Quote checking.** `scripts/quotes.py` fails a quote not found near its cited timestamp or page, a cut that drops a negation, an uncited bullet under "In their words", and any keep-out phrase outside the raw sources. (`scripts/quotes.py` docstring, `references/bundle-from-sources.md`)
- **Its own limits, stated.** "Real-time multi-agent collaboration, high-concurrency multi-user serving, and automated mid-pipeline branching genuinely need framework code." (`SKILL.md`, Guardrails)

### Claims this review could not check

- That the forms are "drawn from production workspaces, not theory" (`references/forms.md`).
- The 8,000-token figure and the comparison with 30,000 to 50,000-token prompts (`references/core.md`).
- Anything in the paper.

### Inferences

- ICM and the Brain disagree on one thing only, and it is fundamental: where truth lives. ICM says state is files in folders, edited by people and agents. The Brain says state is typed records behind one governed writer, and folders are projections. Everything else in ICM is compatible with the Brain.
- ICM has no identity separate from path, no revision check, no approval, no evidence model beyond quotes, and no access control beyond an `access_tier` label. Adopted as storage it would undo D-029, D-034, D-048 and D-051.
- Read as a specification for generated views and for agent contracts, it fills gaps the Brain has not designed.

## 2. The most ambitious sound use

Treat ICM as the **output format and the contract format**, never the store. Six parts.

### Part 1. A space workspace generator (M2, finishing in M4)

- **What:** for every space, generate an ICM workspace from the store: an `AGENTS.md` catalog, a `CONTEXT.md` describing the space type and its packs, one shelf per register with a generated `_index.md` (one line per record with its state), nested folders for sub-spaces, and links to shared subjects. One generator replaces and generalises `brain/vault.py` and `brain/project.py`.
- **Why it is the right version:** it answers `qst-first-generated-views`, gives D-039 nesting a visible form, and gives every agent a cold-start path of three reads instead of a search. It is also the natural skeleton for the compiled wiki (D-060): the wiki pages become the shelves.
- **Needs:** a parent link between spaces (a decision, see section 3), a `subject` kind, and a space-type registry. The generator itself is deterministic code over a snapshot.
- **Risks:** a generated tree that people edit by hand. Mitigation already exists in `brain/project.py`: a manifest with file hashes, and notes that return as sources, not as knowledge.

### Part 2. Space types as ICM forms, and the sales-team worked example (M2 for the model, M8 for real use)

- **What:** make "space type selects packs" (D-039) concrete by mapping space types to forms. A team space gets the Context map pack: jobs, processes with value and pain scores, data assets with a source of truth and sensitivity, governance notes, patterns. An initiative such as a deal is a Record library entry inside the team. A research effort is a Knowledge bundle. A codebase gets the System map.
- **Why:** O-010 asks for a worked example such as a sales team, and the Context map is one, with a closed node-type list and a scoring frontmatter that already exists. Its rule that a pattern needs three independent occurrences is the same rule the Brain uses for vertical movement (a lesson recurring three times becomes a candidate rule, session-team.md).
- **Needs:** new register kinds are a commitment that reaches the user (D-035). Proposal: `process` already exists; add `data_asset` only when a team space needs it.
- **Risks:** importing a consulting vocabulary (ai-level, pain) the user never asked for. Keep it as an optional pack.

### Part 3. Contracts and checks for the session team (M2)

- **What:** give each standing session (D-046) a contract in the ICM shape: exact inputs, a short numbered process, outputs, and exactly one named check. `curation-inbox/<session>/` is already a product folder; the auditor's verdict becomes a `check.md` beside each change file, first line `pass` or `fail: <why>`.
- **Why:** session-team.md describes roles in prose. A contract makes each role auditable and makes "load only what the step needs" enforceable, which is D-057's cost rule made concrete.
- **Needs:** nothing new.
- **Risks:** none beyond the effort.

### Part 4. The walk test as an auditor check and a benchmark probe (M2)

- **What:** a scripted cold walk over each generated space workspace: can a fresh agent say where it is, what the open questions and risks are, and what state each register is in, within three reads and 8,000 tokens?
- **Why:** it measures the thing the first usefulness test could not: whether structure helps orientation.
- **Needs:** Part 1.

### Part 5. Restructure mode as the front of folder feeds (M3)

- **What:** when a documents folder is registered as a feed (D-063), run the inventory, five-role classification and referrer check before intake, as a report. Dead and duplicate files are named, not ingested; the register framework's "organising opportunities" become one-word questions.
- **Why:** real folders are messy, and the Brain has no pre-intake triage.
- **Needs:** the guard (D-048) runs first. Personal material only (D-042).
- **Risks:** it must never move the user's files. Report only.

### Part 6. Three mechanisms to port into existing code (M3 to M5)

- **A negation check on cut quotes.** `brain/quotes.py` grades matches but has no rule for a cut that drops a negation (a search of the file for "negat" finds nothing). ICM's `quotes.py` fails such a cut.
- **A keep-out list.** Phrases that may never appear outside raw sources, checked whole-word everywhere including frontmatter. This extends the intake guard's work terms to generated views and articles.
- **Change-impact cards for components.** "Hits" and "Does not hit" on each `component` record, as `affects` links plus an explicit negative list. This is groundwork for M5 impact analysis.

## 3. Recommendation, in grilling format

**Context.** The Brain decided that spaces own registers and nest (D-039), that knowledge lives in the store (D-034) and that browsable structure is generated (blueprint synthesis, 19 December 2026). What a space looks like when opened, how sub-spaces show, and what an agent reads first are undesigned. icm-architect is a mature, MIT-licensed answer to those three, built on the opposite storage assumption.

**Option A. Ignore it.** Design the generated views from scratch.

**Option B (recommended). Absorb it as the projection and contract format.** Parts 1 to 6: generate an ICM-shaped workspace per space, map space types to forms, write session contracts with one check each, add the walk test, use Restructure as feed triage, port the three mechanisms. Do not install the skill; the store stays canonical. This follows the D-044 precedent (absorb, do not run).

**Option C. Option B, and also install the skill to restructure this repository's `docs/` folder.** A one-off Restructure run on the project's own documents.

**Option D. Adopt ICM as the layout of the store: one folder per space, Markdown files as state.**

**Why B.**
- D is ruled out by accepted decisions, not by effort: it removes stable identity, the single writer, sealed evidence and signed approvals.
- C is reasonable but belongs to the user: the repository rules say not to adopt supplied skills automatically, and moving files in `docs/` is a consequential change.
- A wastes a tested design. ICM's invariants (one home per fact, generated indexes, a routing file that holds nothing) are the same rules the Brain already wants, written down with failure modes.
- B is the most ambitious sound option: it turns an open question and two unbuilt roadmap lines into one generator with a measurable test.

**Decisions B asks of the user**
- How spaces nest: a `part_of` relation from space to space, or a dedicated `parent` field with a validator rule against cycles. Recommended: the field, because quorum and access will later inherit along it.
- Whether the first generated space view replaces the Obsidian export's by-kind folders or sits beside them.
- Whether the Context map pack is the worked example for O-010.

## 4. What to record in the Brain

One line each. Nothing was recorded by this review.

**Research note**
- icm-architect (MIT, read 20 December 2026) is a skill that designs folder workspaces for agents; useful to the Brain as a format for generated space views and agent contracts, not as storage.

**Corrections and clarifications**
- Clarify on D-039 or O-010 that spaces are records with a `space` field on entries, and that no folder structure for spaces has been decided; folders are generated views.

**Questions**
- How do spaces nest in the schema: a `part_of` relation or a `parent` field? (Part of O-010.)
- Should `qst-first-generated-views` be answered with a per-space ICM-shaped workspace?
- Is a `subject` record kind needed now, or when the first second space appears?

**Proposed decisions (for the user)**
- Absorb ICM as the projection and contract format (Option B); do not install the skill.
- Use the Context map form as the worked example of a team space for O-010.

**Roadmap candidates**
- Space workspace generator, unifying `brain/vault.py` and `brain/project.py` (M2, completing with the compiled wiki in M4).
- Session contracts with one named check each, and `check.md` verdicts from the auditor (M2).
- Walk test as an auditor check (M2).
- Folder-feed triage report before intake (M3).
- Negation check for cut quotes in `brain/quotes.py`; keep-out list across generated output (M3).
- Hits and Does-not-hit on component records (M5).

**Lessons**
- A routing file that grows is absorbing content; move the content to a shelf.
- A pattern needs three independent occurrences; one team's complaint is not structure.
- A script can prove a quote is in the source; it cannot prove a paraphrase is fair.

**Risks**
- Generated workspaces edited by hand drift from the store unless a manifest detects it.
- The method's efficiency figures are unverified claims and should not be quoted as measurements.

## Limits of this review

- The ICM paper and three of the four scripts were not read in full.
- The repository has no tests, so "what the tools enforce" rests on docstrings and the reference text.
- Star count and dates were read on 20 December 2026 and will change.
