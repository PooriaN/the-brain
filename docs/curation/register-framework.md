# Register framework (curation layer 0)

19 December 2026. Working definition, built on D-030 to D-038. It says which kinds of knowledge get a register, what each entry must carry, how entries link, and who may change what. The registers themselves live in the Brain store as typed records (D-034); this document is their definition, and `brain/schema.py` enforces it.

## When a kind of knowledge earns a register

A kind of knowledge gets its own register when it passes all five tests:

1. **It recurs.** It keeps coming up, not once.
2. **Losing it costs something:** rework, a wrong decision or relearning.
3. **It has a lifecycle.** It moves through states and needs follow-up.
4. **Someone will ask for all of them.** "What are all our open risks?" is a real question.
5. **It has its own shape.** Its fields and links differ from existing registers.

Three tiers decide what exists for a knowledge space:

- **Universal core**, for every space. From established practice (D-033): decision log, open questions, the RAID log (risks, assumptions, issues, dependencies), lessons learned, sources and the glossary (definitions).
- **Packs** chosen by the kind of space. A software product gets the arc42 sections: requirements, quality goals, constraints, components (building blocks), technical debt (as issues) and the roadmap. Other packs (sales, proposal, research) are defined when a space needs them. What a "space" is in general is open question O-010.
- **Emergent registers.** When at least three items of the same unregistered kind appear, the system proposes a new register with a definition and fields. Creating a register type is a structural change and reaches the user (D-035).

## The registers for The Brain project

Space: `spc-the-brain` (a software product). Universal core plus the arc42 software pack.

Each entry below lists its record kind, ID pattern, required fields and lifecycle `state`. Every entry also carries the common fields: `status` (review status: draft means captured, not user-reviewed), `attribution`, `scope`, `rationale` (documented, reconstructed or explicitly missing), `evidence` (exact passages), `relations` and `space`.

- **Decisions** (`decision`, `dec-`). Fields: `statement`, `state` (proposed, accepted, superseded, reversed), `authority` (user_stated, working_default, agent_proposed), `external_id` (D-018, WD-004), `decided_on`. A decision the user stated in conversation is `user_stated` with the user's words as evidence.
- **Open questions** (`question`, `qst-`). `statement`, `state` (open, answered, dropped), `external_id` (O-006), `raised_on`. Answered by a decision through `resolves`.
- **Assumptions** (`assumption`, `asm-`). `statement`, optional `state` (unverified, verified, disproved), `external_id` (AS-001), plus how it will be tested in `qualifications`.
- **Risks** (`risk`, `rsk-`). `statement`, `likelihood` and `impact` (low, medium, high), `state` (open, mitigating, mitigated, accepted, closed), optional `mitigation`, `external_id` (F-015 for failure-catalogue items). Links: `threatens` a component, requirement or roadmap item; mitigated by whatever `mitigates` it.
- **Issues** (`issue`, `iss-`). A problem that exists now, including technical debt. `statement`, `state` (open, resolved).
- **Dependencies** (`dependency`, `dep-`). Something outside our control we rely on. `statement`, `state` (candidate, active, retired).
- **Lessons** (`lesson`, `les-`). `statement`, `state` (captured, applied: turned into a rule, requirement or practice), `external_id` (L-001).
- **Requirements** (`requirement`, `req-`). `statement`, `scope_status` (in_scope, out_of_scope, to_be_decided), optional `state` (proposed, accepted, met, dropped), `external_id` (K-02).
- **Components** (`component`, `cmp-`). A building block of the system. `statement` (what it does), `capabilities` (list), `state` (planned, building, built, retired), optional `module` (code path). Links: `implements` requirements, `part_of` a parent component.
- **Roadmap items** (`roadmap_item`, `rmp-`). `statement`, `state` (candidate, planned, in_progress, done, dropped), optional `milestone` (M2). Links: `delivers` requirements or components, `part_of` a milestone item, `blocks` from issues or questions.
- **Conflicts** (`conflict`, `cfl-`). Created by synthesis. `statement`, `between` (two or more record IDs), `state` (open, resolved, accepted_tension).
- **Glossary** uses `definition` records (`def-`): `term`, `meaning`. Naming drift (two names for one thing, or one name for two things) is a glossary finding; a rename keeps the old name as an alias.
- **Conventions** (`convention`, `cnv-`). Writing and working conventions (no em dashes, mobile-readable lists, absolute dates). `statement`, `state` (active, retired). Detect: the same correction of form made a second time. Enforced from the moment it is registered: check output against active conventions before delivering.
- **Process map** (`process`, `prc-`). How the work is actually done: one entry per significant stage, with its method, inputs, outputs and friction. `statement`, `state` (recorded, skill_candidate, skill_built, retired). Detect: a stage completes, a workaround or repeated manual step appears; the same kind of work done a second time becomes a `skill_candidate`.

## Source authority tiers (absorbed from the Compounding Engine, D-044)

Every source carries an authority tier that settles conflicts mechanically: T1 primary or authoritative (the user's own words and decisions, original documents), T2 reputable research, T3 quality press, T4 vendor or opinion, T5 generated and verified, T6 generated and unverified, X excluded (listed with the reason). A lower tier never overrides a higher tier on the same fact; equal tiers in conflict become a `conflict` record. Anything generated inherits the tier of its weakest load-bearing source. Convenience copies are never citable. A drift indicator to watch: the share of citations that point at generated (T5, T6) rather than external sources. Today the tier is implied by `origin_kind`; an explicit field is a roadmap item.

## Link vocabulary

`implements`, `delivers`, `verifies`, `mitigates`, `threatens`, `resolves`, `blocks`, `part_of`, `affects`, `raises`, `derived_from`, plus the existing `supports`, `contradicts`, `depends_on`, `assumes`, `uses_definition`, `qualifies`, `refines`, `supersedes`, `related`. Prefer the most specific link; `related` is a last resort.

## Capture rules (layer 2)

Detection cues, by register:

- Decision: a choice is made or confirmed, "let's do", "we will not", "agree" to a recommendation.
- Question: "not sure", "your call", "open", a decision explicitly deferred.
- Assumption: "assume", "presumably", a plan that only works if something is true.
- Risk: "what if", "could break", "the danger is", a failure scenario.
- Issue: something broken or wrong now, a workaround, debt.
- Dependency: a tool, service, person or vendor we rely on.
- Lesson: "next time", a correction of approach, a bug caught in review, a surprise.
- Requirement: "the system must / should", a capability the user insists on.
- Component: a part of the system being described or built.
- Roadmap item: "later", "eventually", "next step", a phase or milestone.

Approval by consequence (D-035): capture is automatic and stored as `status: draft`. The user is asked only for commitments, in a batched digest.

## Synthesis and curation (layers 3 and 4)

Synthesis relates entries: conflicts (a `conflict` record, neither side overwritten), inferences (an `argument` record with premises), supersession, duplicates (merge proposal), gaps (a risk with no mitigation, a requirement nothing implements, a decision with missing rationale, a question open too long) and patterns (a repeated lesson becomes a candidate rule; three unregistered items become a candidate register).

Curation loop: read the relevant entries before work, write back after work, a scheduled sweep for staleness and gaps, and the validator on every write (the governed writer already refuses broken links).

## Loop health and enforcement (absorbed from the Compounding Engine, D-044)

- **Escalation over time.** An assumption still unverified after two weeks becomes an open question. A question open past its usefulness appears in the digest.
- **Decisions trigger realignment.** When a decision contradicts an existing document or record, flag that artefact for realignment in the same step; this is how drift is prevented.
- **Confirm, do not narrate.** When an entry is registered, confirm it in a clause ("logged as dec-..."), then move on.
- **Organising opportunities.** Whenever working in the project folders, look for scratch files, duplicates, version pile-ups, loose or misplaced files, bad names and layouts that no longer fit. Each becomes an open question answerable in one word; open organising questions are raised at the start and end of every session until answered. The moves themselves wait for a yes.
- **Review cadence.** A weekly review (the digest) checks loop health (are entries being captured and applied, or re-learned), compliance (contract and validator) and the gap to the project's goal. Each review leaves a dated line in the review log; a missing line means the loop has stalled. Quarterly, a meta-review asks which standing decisions we would now reverse and what evidence would change our mind.
- **Sweeps.** At milestones a sweep re-reads the recent conversations for unregistered decisions, unproposed lessons, hardened assumptions, unanswered questions, convention candidates, unlogged sources and conflicts, skill candidates and glossary gaps.
- **Four enforcement layers.** A lean always-on contract (CLAUDE.md); deterministic validation (the governed writer); cadence detection (review and sweep); self-correction (every violation becomes a lesson; a violation seen twice becomes a change to the contract or the validator).
- **Not absorbed:** propose-then-write for every entry (replaced by approval by consequence, D-035) and the `00 Operations/` folder layout (registers live in the Brain, D-034).

## Agents (D-037)

Specialists propose, one governed writer commits. Roles: scribe, decision keeper, architect, risk officer, roadmap keeper, researcher, synthesiser, auditor. Agents exchange findings and challenge each other; new specialist roles are proposed when a register or area outgrows its current owner.
