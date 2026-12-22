# Jev and a task-routing registry for The Brain

Checked: 2026-09-29. Research findings and candidate assignments, not a model selection or deployment. No authenticated API calls, private prompts, installations, or account checks were performed.

## Identity and current availability

The relevant Jev is TypeSafe AI's decision model. TypeSafe announced it on 15 September 2026. Its official documentation identifies Jev as a model that evaluates supplied state against typed questions, returning bounded answers rather than generated prose. The earlier social post is unnecessary to establish that identity. Search results contain several independent Jev-branded guides and services; they should not be mistaken for the vendor. [Official introduction](https://docs.typesafe.ai/introduction), [Launch announcement](https://typesafe.ai/blog/introducing-system-one-models-and-jev)

The direct API documents `POST https://api.typesafe.ai/v1/systemone`. Its request contains state, model, and questions. Vercel AI Gateway also lists Jev, using `typesafe-ai/jev` and its evaluation interface. These verify documented access routes, not working credentials or entitlement for this user. Provider schemas and identifiers are not interchangeable. [Direct API](https://docs.typesafe.ai/api), [Vercel listing](https://vercel.com/ai-gateway/models/jev)

The current vendor model page lists `jev-1.13.0`; `jev-latest` and `jev-preview` currently resolve to it. It advises pinning a version when thresholds depend on that version. I found no downloadable model weights or open-weight licence in the inspected sources. Public website terms distinguish site access from separate product agreements, so they do not establish an unrestricted model deployment licence. [Models](https://docs.typesafe.ai/models), [Terms](https://typesafe.ai/legal/terms)

## What it consumes and produces

Jev accepts text, including structured JSON state, not raw images, audio, or video. A document therefore needs text/structure extraction before Jev evaluates it. The vendor documents 64k tokens across a request and 32k for state plus its longest question. This is a capacity boundary, not evidence of reliable reasoning across that much material. English is the strongest documented language. [Models](https://docs.typesafe.ai/models), [State](https://docs.typesafe.ai/concepts/state)

Choice selects among supplied options and returns their probabilities. Score evaluates an ordered rubric and returns a score and distribution. Both include a confidence field. Noul returns a yes-probability between zero and one without that separate confidence field. Several questions can share one state and be evaluated independently. None of these primitives writes an explanation, invents a new ontology concept, or authors a knowledge article. [Primitives overview](https://docs.typesafe.ai/introduction)

Confidence is computed from the returned distribution. It is not another independent assessor and should not be interpreted automatically as the probability that the complete workflow is correct. Calibration must be measured against the Brain's labels, languages, task distribution, and chosen question formulation. [Confidence](https://docs.typesafe.ai/confidence)

The vendor explicitly documents weaknesses in counting, numerical precision, date comparisons, indirection, irrelevant context, and adversarial content. Its guidance for extraction is to enumerate candidate values using code or a generative model and let Jev select among them. This supports a bounded decision role, not replacing full semantic ingestion. [Known limitations](https://docs.typesafe.ai/model-jaggedness/jev-1.13)

## Cost, speed, and evidence quality

TypeSafe lists $0.042 per million input tokens with free output tokens; Vercel currently displays $0.04 per million. Treat these as route-specific advertised prices to recheck, not a universal budget. Extraction, retrieval, repeated calls, and fallback reasoning still contribute to total task cost. [Vendor pricing](https://docs.typesafe.ai/models), [Gateway pricing](https://vercel.com/ai-gateway/models/jev)

TypeSafe reports 70–500 ms end-to-end responses and much larger workflow speed/cost advantages. Its announcement acknowledges West Coast testing, demonstrations favoring short inputs, internally designed workflows, and reference probabilities derived from other models rather than human ground truth. Its schema-safety claim is not a demonstration of zero semantic errors. These are vendor measurements with disclosed limitations, not latency guarantees from Brussels or independent proof of superior knowledge quality. [Launch methodology](https://typesafe.ai/blog/introducing-system-one-models-and-jev)

A separate September 24 preprint by University of Pennsylvania authors Delip Rao and Chris Callison-Burch compares Jev with three inexpensive LLM judges across nine panels from seven benchmarks. It finds substantial cost and timing advantages under its calling protocol, but most paired accuracy comparisons are inconclusive. Jev performs differently on binary and graded rubrics. Crucially, LLM judges repeat many confident Jev errors; the tested cascades primarily reduce cost rather than reliably correcting those errors. This is independent academic evidence in authorship, but a recent preprint, not a replicated production evaluation of the Brain. [Rubric-judge study](https://arxiv.org/html/2609.29769v1)

## Candidate task portfolio

These assignments are proposals to evaluate, not automatic routing rules.

**Source intake and preservation:** deterministic code for upload integrity, content hashes, duplicate identifiers, permissions, and job state. Use parsers, OCR, or transcription components where required. Jev adds no value to exact byte preservation or arithmetic validation.

**Bounded intake triage:** compare Jev with a small general LLM and a rule-based baseline for known document categories, missing-information flags, and review-queue selection. Include an explicit unknown route. A misclassified document must remain discoverable rather than silently disappearing from ingestion.

**Semantic ingestion and synthesis:** retain the conversational model, or an evaluated generative worker, for new claims, argument reconstruction, qualifications, ontology proposals, and readable articles. Jev may assess a narrow prepared question about that output, but cannot supply the missing explanation or discover every omitted idea.

**Retrieval:** keep lexical search, embeddings, and dedicated rerankers as baselines. Jev is a candidate relevance assessor over an existing shortlist. Test whether filtering removes decisive exceptions or contrary evidence before making it a hard gate.

**Entity alignment and contradiction triage:** try Jev on prepared candidate pairs with explicit descriptions and source snippets. It may prioritize human or generative review. It should not automatically merge knowledge identities or supersede accepted decisions on confidence alone.

**Evaluation:** use code for exact citations, schema, permissions, and numerical invariants. Jev can be a candidate for narrow semantic rubric items. Keep labelled human cases and review high-confidence errors. Adding a differently branded model does not establish independent errors or stronger assurance.

**Model selection itself:** first eliminate ineligible routes deterministically using modality, permissions, region, context, budget, and runtime availability. Then compare rules, Jev, and a small LLM for ambiguous task classification. Do not let a probabilistic router grant itself access to otherwise prohibited data or models.

## Registry and qualification proposal

Record each candidate's vendor, exact model version, access route, supported inputs/outputs, data-processing policy, context limits, task eligibility, known weaknesses, price timestamp, measured latency, and evaluation provenance. Distinguish researched, tested, approved, active, and retired status. A model listed in a vendor catalogue is only researched until access and local task performance are verified.

For each task, retain the rubric and prompt version, test corpus version, false-positive/negative costs, calibration method, abstention threshold, fallback, owner, and rollback target. Pin thresholds to the model, provider adapter, and question type. Re-evaluate on updates and distribution changes.

TypeSafe's privacy policy states it does not train on submitted inputs, but also describes US hosting and retention beyond a zero-retention promise. The model page mentions enterprise ZDR. Determine the applicable service agreement and processing approval before any professional corpus test; this report authorizes none. [Privacy policy](https://typesafe.ai/legal/privacy-policy), [Models](https://docs.typesafe.ai/models)

Recommendation: register Jev as a researched candidate for low-impact triage and narrow evaluation. Begin with public or synthetic labelled cases, measure calibration and high-confidence mistakes, and compare total workflow cost against simple baselines. Keep the conversational agent responsible for the substantive learning-synthesis proof until evidence supports changing that allocation.
