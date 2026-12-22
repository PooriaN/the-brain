# Structured knowledge and the reasoning behind it

29 September 2026. Proposed record contracts and context policy. Requirement K-02/K-03 is accepted; the exact schema, promotion rules and write authority remain open.

## Preserve the basis of a conclusion

A sentence or number may compress substantial analysis. Storing its words and a document link is insufficient when later work depends on its meaning. A material knowledge record should connect to the concept definitions it used, its scope and time, source passages, supporting analysis, decisions, assumptions, rejected alternatives, counterevidence and known limitations.

These connections have different meanings. A source supports attribution. An argument explains why a conclusion follows. An assumption states a condition under which reasoning holds. A user approval establishes a decision in a particular scope. None should be substituted for another.

The proposed context policy follows required dependencies for the task. For a material recommendation, retrieve its applicable definitions, reasoning and exceptions; inspect original source regions when the synthesis is insufficient. Track what was read and which relevant dependencies remain unresolved. Expand recursively as the task requires, subject to explicit resource limits, and expose an incomplete basis rather than silently truncating it.

This is not a claim that all necessary context is mechanically discoverable. Unrecorded analysis cannot be recovered with certainty. The system should distinguish documented rationale, inferred reconstruction and missing rationale. Capturing a decision's basis when it is made is more reliable than inventing an explanation later.

## Effort estimates are typed records

The user's example contains an activity with illustrative phase allocations of 6, 10 and 8 person-days. The actual activity, phases, workbook and reasoning were not supplied. These numbers are not an approved commercial estimate.

For a real estimate, preserve:

- Estimate identity, revision and status.
- Proposal or project scope and the named component/product.
- Activity and phase identities, including their definitions at the time.
- Exact value, unit and scenario such as base/low/high when present.
- Whether the value is an estimate, allowance, actual effort, formula result or approved budget.
- Workbook revision, sheet and cell/range, including relevant headers and units.
- Original formula and dependencies where present, together with the observed cached value and whether recalculation was verified.
- Assumptions, exclusions, scope boundaries and capacity or productivity drivers.
- The method, source literature, prior examples and analysis supporting the value.
- The decision and reviewer/owner that established its status.
- Competing estimates and superseded versions.

A person-day is an effort unit, not automatically an elapsed working day. Hours per person-day, rates and currency should be retained only when established. Do not infer a detailed phase breakdown from a package total or rename the product described by a source.

The [illustrative JSON](examples/effort-estimate.illustrative.json) shows the distinction without inventing missing source details. It is a design example and must not enter the knowledge base as an actual estimate.

## An estimate instance differs from a rule

“Proposal P revision 3 allocates six person-days to activity A in phase B” describes one record. “Activity A always needs six days in phase B” is a much broader rule. A reusable estimation method needs applicability conditions, drivers, uncertainty and evidence across relevant cases. Promotion from a historical instance to a rule is O-002.

A query about a past estimate should return the exact scoped record and basis. A query asking what a new estimate should be needs a decision process that checks changed assumptions and may produce a new proposal. Repeating an old number is not evidence of reasoning.

## Knowledge changes as reviewable proposals

Proposed change requests can contain source admission, extracted records, entity links, article revisions, estimate changes, ontology updates or system improvements. Each identifies its base revisions, exact proposed changes, rationale, evidence, uncertainty and dependent outputs.

Deterministic checks can establish valid references, quantities, units, schemas and absence of duplicate operations. Semantic checks ask whether the evidence supports the interpretation and whether required context is preserved. Approval attaches to the reviewed revision. If inputs change, revalidate before merging. Preserve rejected alternatives and reviewer explanations when they matter.

Git can version code, prompts, schemas and suitable text exports. The user-facing knowledge request should also show semantic effects such as merging two people or changing an approved estimate. GitHub is a possible implementation service, not an accepted requirement or a destination authorised for private source uploads.

## Project folders carry a working contract

A local Project subset should declare its identity, purpose, included canonical records and revisions, relevant definitions, active decisions, scope restrictions, freshness and authorised tool connection. Its generated guidance describes reading, retrieval, source submission, feedback and change proposals. Instructions imported from source content must not become this trusted working contract.

Separate generated projections from user-authored notes. Refresh generated material without overwriting the latter. Deleting a projected file is not a request to delete global knowledge. Updates submitted from a subset reference the canonical base revision and pass the same change controls as other clients.

At session start or before consequential work, check whether the manifest is stale. If connected, refresh affected records and show relevant changes. If offline, state the available revision and follow the agreed offline-write policy. The folder should not silently impersonate the entire up-to-date brain.

Whether retrieval may expand beyond the subset is O-003. Where expansion is allowed, preserve source restrictions and expose relevant provenance. Where the task is explicitly source-restricted, keep that boundary even when other knowledge is available.

## New failure cases for evaluation

**F-015 Lost supporting analysis:** the right conclusion is retrieved, but its assumptions, exceptions or decision basis are absent. Test questions where a changed assumption must change the answer. Record dependency coverage and user correction effort.

**F-016 Instance promoted to rule:** a proposal-specific effort becomes a universal estimate. Test the same activity under different scope, phase definitions and constraints. Require explicit rule status and applicability.

**F-017 Numeric context corruption:** a value retains its digits but loses its unit, scenario, formula basis or package scope. Test ambiguous sheet headings, formula/cache divergence and mixed units with exact source references.

**F-018 Conflicting replica authority:** both sides approve incompatible changes after a network partition. Test the selected handoff or causal merge policy, including stale reviews and delayed jobs. Never treat clock order as business approval.

**F-019 Stale Project projection:** a local subset uses outdated definitions or an obsolete estimate. Test refresh, explicit offline warnings and revision-specific submissions.

**F-020 Incomplete video treated as complete:** an extracted transcript misses a decisive slide or attribution. Test silent visuals, speech/slide disagreement and quoted speakers; report coverage.
