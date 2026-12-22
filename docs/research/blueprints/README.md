# Blueprint research: synthesis

19 December 2026. Aggregate of seven parallel research passes requested by the user: find existing blueprints for the whole Brain concept and its elements (ingestion, ontologies, confidence-based escalation, information architecture, organisational scale), with GitHub as the main hunting ground. Research and proposals only. Nothing here is an accepted decision; [docs/decisions.md](../../decisions.md) stays the authority. No found software was installed or run.

## The seven reports

- [Whole-system blueprints](whole-system-blueprints.md): LLM wikis, agent memory layers, company brains. About 70 repos screened, 17 read at file level.
- [Ontology induction and governance](ontology-induction-and-governance.md): the Databricks lead, LLM-driven ontology learning, versioning and review.
- [Ingestion pipeline](ingestion-pipeline.md): converters per format, fidelity, pipeline shape, fit with the governed writer.
- [Confidence and escalation](confidence-and-escalation.md): Jev and alternatives, calibration, when to ask the human.
- [Information architecture](information-architecture.md): PARA, Johnny.Decimal, Zettelkasten, Diataxis, Wikipedia, records management, agent navigation.
- [Organisational knowledge](organisational-knowledge.md): shared meaning, permissions, derived-content leakage, scaling from one person to a company.
- [GitHub building blocks](github-building-blocks.md): concrete files worth borrowing, per building block.

Each report labels its claims (verified in code or primary source, documented, claim, inference).

## Assessment of the user's requirements

- **Everything enters through an ingestion pipeline, never by dropping files.** Confirmed as the right shape and partly built: `add_source` is already the only way in and out-of-band edits are detected and quarantined. The pipeline belongs in front of `add_source`, not as a second writer.
- **Convert raw documents into LLM-friendly formats.** Confirmed, with one condition every serious system shares: the conversion is a derivative. The original and the location of each passage in it (page, box, cell, timestamp) must survive, or exact citations break.
- **Ontologies defined by the system, not by people.** Feasible for the domain layer, not for the core. The working blueprints (OntoBricks, EDC, OntoGPT, Unity Ontology, OpenMetadata) all let the LLM propose and a human approve structural changes. None lets the model silently rewrite the ontology. Counterevidence exists that heavy formal ontologies do not reliably make agents more accurate, so the ontology should earn its place by measured usefulness.
- **A decision model such as Jev to assign metadata and decide escalation.** Partly confirmed. Jev is worth testing as a cheap first-pass labeller for simple, few-option metadata. Independent evaluations show it should not be the escalation authority: weaker on many-class questions like ontology assignment, easily swayed by documents that argue for their own label, and its confident errors are shared by LLM judges. The guarantee must come from thresholds measured on the Brain's own labelled sample plus random audits, whatever model produces the score.
- **Bother the human as little as possible.** Confirmed as achievable, and mostly by design rather than by a better model: provisional reversible labels, filing under a broader class when unsure, batched review instead of per-document questions, and a short list of decisions a model may never make alone.
- **An information architecture humans can browse, that evolves.** Confirmed with a precise form: identity must be separate from location. Keep the canonical store fixed and generate the folders and hubs humans browse; reorganising then never breaks a citation.

## Cross-cutting learnings

1. **The Brain's core design is ahead of the field, not behind it.** No surveyed system has stable passage IDs, typed reasoning records (arguments, assumptions, estimates, rules), a governed single writer and approval invalidation together. That also means nobody has proven these parts; our own evaluation matters more, not less.
2. **The field is converging on our stance.** mem0 became add-only, Graphiti invalidates rather than deletes, Cognee added a provenance ledger, Microsoft's guidance says "extraction is not authorization", Anthropic reports verbatim-quote pages preserved all facts where a shared summary page lost a quarter.
3. **Rules live in code, not prompts.** Every mature project moved governance into validators after prompt-only rules drifted.
4. **Preserve disagreement.** Showing conflicting facts with their sources beats picking a winner, and provenance must be enforced at runtime, not only displayed.
5. **Confidence is not calibration.** Self-reported or vendor confidence must be recalibrated on our data and thresholded with a statistical method (Learn Then Test or conformal prediction). Hand-picked thresholds broke their promised error rate in roughly half of studied settings.
6. **Review should be triggered by consequence, not by the model's confidence.** What a change touches (accepted records, merges, renames, deletions, permissions) decides review; confidence only decides routine routing.
7. **Derived content is the organisational risk.** Summaries, claims and counts built from restricted sources leak them. The one rule all working systems share: derived content is never more visible than its most restricted input, and widening is a separate privileged act.
8. **Practitioner failure modes are consistent:** deletions that never propagate, index files that break past a few hundred pages, exploding tag counts, and the "file the answer back" step that rarely runs. Each needs a mechanism, not a guideline.
9. **No public benchmark tests what we care about** (supersession, provenance fidelity, correction propagation). Our own trap-test evaluation is the only meaningful measure.

## The Databricks project

The "Unity Catalog ontologies" project is most likely **Unity Ontology** (formerly Genie Ontology), open-sourced on 16 December 2026 on the `ontology` branch of `unitycatalog/unitycatalog`, Apache-2.0. Two Databricks Labs neighbours: **OntoBricks** (the one that actually generates ontologies with an LLM and a human in the loop) and **Ontos** (a business catalog). The Labs projects use the Databricks License, so design ideas only, no code. Unity Ontology's open-source code induces structure with deterministic rules; the "learned automatically" claim refers to the paid managed product. The user should confirm which of the three they saw.

## Proposed refinements to The Brain (not decisions)

Ordered roughly by value and dependency.

1. **Ingestion pipeline in front of `add_source`:** intake, identify, convert, fidelity checks, governed write, LLM interpretation, review routing, rebuild search and site. Deterministic except interpretation. Local default converter Docling (MIT), plus a dedicated spreadsheet adapter giving one citable passage per cell with formula and value. Cloud converters only after O-006.
2. **Versioned extractions:** keep the first extraction's passages frozen; add later extractions as `<sid>:x<k>:p<n>` with a mapping from old to new passages. Needed so a better converter can be applied without breaking citations. Identity decision.
3. **Two-layer ontology:** fixed core (record kinds and relation types in `schema.py`); an induced, versioned domain layer (concepts with IDs, preferred name, aliases, several parents, definition, replaced-by). The LLM proposes through the existing change path using extract, define, canonicalise; it never invents identifiers it cannot ground; unmatched items are kept and flagged, not dropped. Merges, renames and deprecations always reach the user; adding a type is routine.
4. **Escalation policy:** every decision ends as auto-accept, sampled for batch review, or escalated. Thresholds come from calibration on a uniformly random labelled sample of Brain documents; a random audit of auto-accepted labels is mandatory; interruption rate and review time are tracked metrics. Never decided by a model alone: access, deletion, identity merges, overriding accepted decisions, promoting proposals to decisions, ontology structure, policy changes, suspected injection. Jev is tested as one candidate labeller against a cheap recalibrated baseline.
5. **Generated information architecture:** store stays flat by kind and never reorganised; human views (home, index, change log, topic hubs, active work, later functions) are generated from the taxonomy, generalising `brain/project.py`; renamed paths leave redirects; links resolve by ID. Reorganisation is a reviewed change, applied mechanically.
6. **Access fields now, defaulting to private:** principal IDs (with `on_behalf_of` for agents), `owner`, `access`, `sensitivity` on sources, computed `effective_access` on derived records, audited widening. Personal use sees no difference; the organisational phase extends rather than rewrites.
7. **Smaller borrowable upgrades:** graded quote matching (exact, partial, fuzzy) from langextract; a second citation layer that checks the passage supports the claim (MiniCheck style); bitemporal validity on facts (Graphiti); structured machine-readable commit bodies; reciprocal rank fusion for hybrid search; Open Knowledge Format as an export target.
8. **Semantic search:** the standard library can store and compare embeddings but cannot produce them. Choice needed: an embedding API (a processor decision under O-006), a local model (adds a dependency), or an LLM query-expansion step over the existing index first.

## Decisions this raises for the user

- Which Databricks project you saw (Unity Ontology, OntoBricks or Ontos).
- Versioned extractions and the new passage ID form.
- How much taxonomy change may apply without you (proposal: additions automatic, structural changes reviewed).
- Embeddings source for semantic search.
- O-006, which processors may see client material, still gates cloud converters, Jev and embedding APIs.
- Whether to keep readable record IDs (`clm-...`) or move to opaque IDs; the persistent-identifier literature favours opaque ones.

## Limits

- X practitioner coverage is thin: the read-only X CLI pointed at a removed Python 3.14 and later hit rate limits.
- Several papers were read at abstract level and are labelled as claims.
- Star counts and versions were read on 19 December 2026 and will change.
