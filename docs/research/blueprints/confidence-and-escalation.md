# Confidence and escalation: assigning metadata and ontology classes without bothering the human

Research checked 19 December 2026. This is research and a proposed policy, not an accepted decision, a model selection or a deployment. No paid API was called, nothing was installed or run, and no Brain data left the machine.

Evidence labels used throughout:

- **[Verified]** read in the primary source on 19 December 2026 (vendor doc, paper abstract, repository file).
- **[Verified, full text via summary]** taken from a full paper or long page through a summarising fetch; the number is very likely right but was not read verbatim.
- **[Vendor claim]** stated by the vendor about its own product.
- **[Claim]** stated by a third party (practitioner post, survey) and not reproduced by us.
- **[Inference]** our reasoning for the Brain; not a finding of any source.

Related project records: D-004 (automatic routine ingestion with targeted review), D-015 and D-024 (reviewable but low-friction change history), D-017 (task/model registry, research Jev), D-023 (knowledge review highly automated, user involved only when needed), O-007 (change authority), O-008 (review burden targets), [jev-and-task-routing.md](../jev-and-task-routing.md), [model-task-registry.json](../../model-task-registry.json) (`model_confidence_is_not_truth: true`).

## Summary

- **The requirement is sound; the instrument is the wrong place to put the trust.** "Bother the human only for critical things" is achievable, but the guarantee must come from a measured threshold on the Brain's own labelled data plus a random audit, not from any model's self-reported confidence. This holds for Jev and for every alternative below. [Inference, supported by the calibration literature below]
- **Jev verdict: worth testing as a cheap first-stage proposer for document type and metadata facets; not suitable as the escalation authority, and not a reason on its own to adopt a vendor.** Its confidence carries real information about its errors on binary and simple questions, but independent studies show weaker error ranking on graded or many-class questions, calibration that is not better than good LLMs or a recalibrated cheap baseline, a first-option bias, poor cross-locale transfer of thresholds, and high vulnerability to documents that argue for their own classification. Details in the verdict section.
- **Calibration is not a Jev-only property.** Temperature, Platt or isotonic recalibration fitted on a few hundred labels, followed by a risk-controlled threshold (Learn Then Test or conformal prediction), works on any score: Jev probabilities, open-model token probabilities, a fine-tuned small classifier, or sampled self-consistency. Picking thresholds "by eye" broke the promised error rate in about half of settings in one study and in 147 of 190 evaluations in another. [Verified]
- **A second LLM is not an independent check.** LLM judges repeated Jev's most confident errors far more often than independence would predict (over 85% in the abstract; 96.0% for Jev per the full text), and Jev-first cascades gained at most 2.7 points of accuracy. Cascades save cost; they do not catch confident errors. Deterministic validators and human random audits are the only independent checks. [Verified; 96.0% is full text via summary]
- **Most of the reduction in human interruptions comes from design, not from a better model.** Provisional reversible labels, backing off to a parent class instead of asking, asynchronous batched review, and routing "none of these fits" to ontology review rather than per-document questions remove most interruptions before any threshold is tuned. [Inference, pattern supported by the TypeSafe SIC cookbook and A2I random-sample design]
- **Some decisions must never be made by a model alone**, whatever its confidence: access and permissions, deletion, identity merges, superseding accepted decisions, promoting a proposal to a decision, creating, renaming or merging ontology classes, and anything flagged as possible prompt injection. [Inference, consistent with D-023, O-007 and the registry policy]
- **Claude, the Brain's conversational model, does not expose token logprobs** in the Messages API reference checked today, so logprob-based confidence is only available from OpenAI-style APIs or local open-weight models. Claude-side confidence must come from sampling consistency or a separate scorer. [Verified by absence in the API reference]
- **Practitioner discussion on X could not be checked this session**: the read-only X CLI fails because its Python 3.14 interpreter is missing (the same cause breaks the `the-brain` MCP server). Practitioner evidence below comes from a Medium benchmark and a GitHub harness only.

## What changed since the 29 September note

- **Versions.** `jev-1.16.0` launched 16 December 2026 as the first "LTSafe" model with a 24-month support guarantee and at least 12 months' retirement notice. `jev-1.14.0` (14 October 2026) added a Box primitive, image input and better multilingual support. `jev-latest` points to 1.14; `jev-preview` points to 1.16. [Verified: docs.typesafe.ai/models.md, changelog.md]
- **Thresholds do not carry across versions.** The 1.16 changelog warns that answers and probabilities can shift and that thresholds tuned on 1.13 or 1.14 must be retested. [Verified]
- **Modalities and context.** Text and images are now accepted (images behind a `TypeSafe-Danger-Zone-Images` header). Default limits stay 64k per request and 32k per question; an opt-in `TypeSafe-Danger-Zone-Long-Context` header raises both to 262k, with the vendor warning that longer requests get slower and may get less accurate. [Verified]
- **Price.** $0.042 per million input tokens, output free; 1.16 is $0.021 until 31 December 2026 (UTC) as a promotion. A US-only endpoint costs 1.1 times the model rate. Default endpoint routes by location and load, so the processing region can vary. [Verified, vendor pricing]
- **Access routes.** Direct API, Vercel AI Gateway (noted earlier), and OpenRouter (`typesafe/jev-1.13` via an alpha decisions endpoint, used in a practitioner benchmark). With OpenRouter, data passes through both OpenRouter and TypeSafe. Relevant to D-026. [Verified for the OpenRouter request shape in the Medium post; route availability today not rechecked]
- **The preprint cited earlier, arXiv 2609.29769, now has three versions** (v3, 13 October 2026), adds Perplexity's Decider as a second decision model, and its conclusion is unchanged: decision models are much cheaper and mostly not significantly less accurate as rubric judges, but err in the same places as LLM judges, so cascades mainly save cost. [Verified]
- **A large body of independent evaluation now exists** (at least 28 arXiv papers in the first nine days after launch according to one audit, and more since). Summarised under the Jev deep dive. [Verified]

## Verdict on Jev for this role

The role under evaluation: for each ingested document, assign metadata (type, project, client, phase, language, sensitivity) and ontology classes, and decide whether a human must look.

**Recommendation: register Jev as a candidate first-stage proposer for closed, flat or shallow facets, to be tested against baselines on the Brain's labelled set. Do not use its confidence as the escalation rule without recalibration and a risk-controlled threshold, and do not use it for ontology evolution or any consequential gate.** [Inference]

Evidence for:

- **Its confidence carries information about its own errors**, at least on binary and short questions. On binary rubric panels, its probability had AUROC 0.80 to 0.86 for correctness with ECE 0.056 to 0.096 [Verified, full text via summary, 2609.29769]. A Brom and Weigang audit reports confidence separates right from wrong answers with AUROC 0.80 to 0.96 (the abstract does not say whether this range covers Jev alone or both models compared) [Verified]. A practitioner found Jev's confidence drops to about 0.66 to 0.69 on its errors, while a cheap LLM's verbalised confidence stayed at 0.82 to 0.85 when wrong [Claim, Medium benchmark].
- **It is better calibrated than most verbalised LLM confidence.** Better than the verbalised confidence of 16 of 19 LLMs on 18 social-science annotation tasks; better than GPT-6 Luna token probabilities in political-science replications [Verified, abstracts; the 18-task paper does not name Jev, it evaluates "the first commercial decision model", presumably Jev (inference)].
- **Lowest Brier score among compared models on clinical triage** (multiclass Brier 0.610 on CARE-Bench, 18.7% better than uniform; 0.299 on a HealthBench referral judgment) [Verified, abstract 2610.24692].
- **Cheap and fast.** Independent measures: 16 to 357 times cheaper than flash-tier LLM judges, 5 to 350 times faster [Verified, 2609.29769 abstract]; median 44 times cheaper in annotation [Verified]; 84 to 139 times cheaper than a frontier model but only about 2 times cheaper than a cheap LLM, and about 5 to 6 times faster rather than 40 to 200 times [Claim, Medium]. Cost scales with the size of the option list because options are input tokens [Claim, Medium; consistent with vendor pricing].
- **Low-confidence-first routing works as a cost saver.** Routing low-confidence items to an LLM matched or beat the LLM alone at a quarter to half of its cost [Verified, 2609.24574]. The vendor's SIC cookbook backs off to the parent division below 0.9 confidence and reports 85% correct overall versus 70% for forced fine-grained answers, on 60 filtered filings [Vendor claim, small sample].
- **Typed output removes a class of integration bugs** (it cannot return an option outside the list). [Verified, vendor docs; the Medium benchmark notes a cheap LLM with JSON mode also never returned an invalid label]

Evidence against, specific to document classification and ontology assignment:

- **Many-class and graded questions are where it is weakest.** It trailed a cheap LLM by 3.4 points on 77-way Banking77 with the worst ECE of three models [Claim, Medium]; on ordinal panels its error-ranking AUROC was only 0.57 to 0.70, and 0.49 on one [Verified, full text via summary]; the decision model (presumed Jev) trailed the best LLM on 14 of 15 annotation tasks by a median 11.6 macro-F1 [Verified, 2609.24574]; fourth of five by macro-F1 on clinical triage [Verified]. Ontology assignment is many-class and hierarchical.
- **Calibration is not reliably better than strong LLMs or a recalibrated cheap baseline.** Three frontier models had lower median calibration error than the decision model (presumed Jev) [Verified, 2609.24574; the abstract prints the pair as "0.157 against 0.066", so the direction here follows its word "lower" and the order of the numbers is unclear]; not consistently better than Qwen3.8-27B token probabilities [Verified]; on spam, a frontier LLM's ECE was 0.006 against Jev's 0.053 [Claim, Medium]. A TF-IDF logistic regression reached ECE 0.018 to 0.071 on four of five datasets, and temperature scaling cut its Banking77 ECE from 0.119 to 0.038 [Verified, jev-calibration-lab README, real baseline numbers]. The vendor's own calibration statement is a training claim (RLCD) with no published calibration numbers, and its internal reference labels come from averaging two frontier models rather than humans [Vendor claim; Verified that no numbers are published on the models page].
- **High confidence is not safe confidence.** On empathy classification the decision model (presumed Jev) reported high confidence while performing near chance [Verified, 2609.24574]. LLM judges repeated 96.0% of Jev's most confident errors, and repeated errors peak in its top confidence band [Verified, full text via summary]. At a 0.8 threshold under attack, 23.5% of executed decisions were wrong [Verified].
- **Thresholds do not transfer.** Calibrated in English, Jev kept a 95% accuracy promise in only 8 of 51 locales (measured on 1.13; the 1.14 multilingual improvement is unverified independently) [Verified]. Ordinary typing noise broke a promise calibrated on clean text [Verified]. Version changes can shift probabilities [Verified, vendor changelog]. If the Brain's corpus includes Dutch or French (plausible for Brussels-based work), English-tuned thresholds are not evidence. [Inference]
- **Documents can argue their way into a class.** A flawed argument with no command flipped 77.2% of correct decisions; adaptive black-box attacks flipped 46.3%, versus 0.17% for identical re-runs [Verified, 2609.31142]. The vendor documents that Jev does not treat state as hostile and can be swayed by text arguing for its own classification [Verified]. Ingested documents are untrusted input.
- **Probabilities are not coherent across question forms.** "X" and "not X" miss summing to one by 0.064 on average; three mutually exclusive single-label probabilities summed to 1.14 [Verified, 2609.33209]. Asking per-class Noul questions and comparing them is therefore unsafe without normalisation and recalibration. [Inference]
- **Option-order bias.** The vendor documents a tendency to favour the first listed choice. [Verified]
- **It can only select.** It cannot propose a new class, so ontology evolution (a stated user goal) needs a generative model plus human approval. [Verified, vendor primitives; Inference for the consequence]
- **Small, vendor-run evidence for hierarchy.** The hierarchical classification cookbook reports 3 of 3 with beam search on three documents; no calibration analysis, no escalation design. [Vendor claim]
- **Data leaves the machine to a US-headquartered vendor**, default region variable, ZDR for enterprise only on request, DPA available. No training on customer data. [Vendor claim, legal page; DPA text not read]
- **Not deterministic.** About 3% of pairs flipped verdict across five passes on one panel [Verified, full text via summary]; 0.17% re-run flips in the adversarial benchmark [Verified].

What would change the verdict: on the Brain's own labelled set (including its real languages and document families), Jev's recalibrated scores give materially higher auto-accept coverage at the same audited error rate than a recalibrated local baseline, with acceptable data-processing terms. Until then it stays at registry status `researched_not_tested_or_approved`.

## Deep dives

Each approach answers five questions: how confidence is produced, calibration evidence, cost and latency, data leaving the machine, and fit for document classification and ontology assignment.

### 1. Jev (TypeSafe decision model)

- **How confidence is produced.** Choice returns a probability per option; `confidence = (p_max - 1/n) / (1 - 1/n)`, a rescaling of the top probability. Score confidence is one minus a normalised mean absolute deviation from the most likely level. Noul returns only a yes-probability; the vendor suggests `|2p - 1|` if a comparable number is needed. The vendor says to threshold the probability of the option you will act on, not confidence, and that confidence "isn't always the right number for your code to act on". Example thresholds in docs (0.67 route to human; 0.93 for high-stakes; Noul 0.7 and 0.3 with a middle band) are explicitly examples to tune. [Verified, docs.typesafe.ai/confidence.md]
- **Calibrated?** Partly. Good error ranking on binary questions, weaker on ordinal and many-class; calibration mixed versus LLMs; poor locale transfer; incoherent across question forms. See verdict. Needs recalibration and a risk-controlled threshold on Brain data like any other score. [Verified, multiple sources]
- **Cost and latency.** $0.042 per million input tokens, output free; vendor-reported 70 to 500 ms; independent sub-500 ms p95 reported from Israel through OpenRouter. Many-option questions cost more because options are input. [Verified vendor price; Claim for latency]
- **Data leaving the machine.** Yes, full document text (or the extracted excerpt) goes to TypeSafe, and to OpenRouter or Vercel if used as a route. US-only endpoint optional. [Verified]
- **Fit.** Good for closed flat facets with few options (document type among 5 to 15 types, language, "contains an estimate: yes/no", sensitivity screening as a first pass). Weak for deep ontology placement unless decomposed into a beam search with parent back-off, and unusable for proposing new classes. Must sit behind deterministic extraction (it cannot read raw files beyond text and images) and in front of human audit. [Inference]

### 2. LLM token log-probabilities

- **How confidence is produced.** Constrain the answer to a label token (or the first token of each label) and read the model's probability over the label set, or score each candidate label's full sequence likelihood. Kadavath et al. found larger pretrained models well calibrated on multiple choice and true/false "when they are provided in the right format", and proposed P(True) self-evaluation. [Verified, arXiv 2207.05221]
- **Calibrated?** Pretrained models can be; RLHF and chat tuning tend to degrade logprob calibration (GPT-4 technical report calibration figure; Tian et al. report RLHF models' conditional probabilities "very poorly calibrated" in some studies) [Verified, arXiv 2305.14975 abstract; GPT-4 report figure from memory, Claim]. First-token readouts can be incoherent: Qwen's first-token probabilities missed negation consistency by 0.293 and rejected both a statement and its negation in 196 of 480 pairs [Verified, 2609.33209]. Multi-token labels need sequence scoring and length normalisation. Recalibration on held-out labels usually fixes the scale but not ranking. [Inference]
- **Cost and latency.** One short call per document (a few output tokens); cheap on small models, near-zero marginal cost on a local model.
- **Data leaving the machine.** None with a local open-weight model (llama.cpp, vLLM, Ollama class); otherwise depends on the provider. **Claude's Messages API exposes no logprobs** (no "logprob" field anywhere in the current create-message reference) [Verified]. OpenAI-style APIs expose `logprobs` [Claim, not rechecked today].
- **Fit.** Strong candidate for a local, private, calibratable classifier on closed label sets, especially for sensitive documents that must not leave the machine. Needs careful label tokenisation and option-order shuffling. [Inference]

### 3. Verbalised confidence ("say how sure you are, 0 to 1")

- **How confidence is produced.** The model writes a number alongside its answer.
- **Calibrated?** Generally overconfident. Xiong et al.: "LLMs, when verbalizing their confidence, tend to be overconfident, potentially imitating human patterns"; failure-prediction AUROC around 0.52 to 0.61 across methods, and all methods struggle on tasks requiring professional knowledge [Verified, arXiv 2306.13063]. Tian et al. found verbalised confidence better calibrated than conditional probabilities for RLHF models on trivia benchmarks, often halving ECE [Verified, 2305.14975]. Frontier models have improved: three frontier models beat the decision model's (presumed Jev) calibration error on annotation tasks [Verified, 2609.24574], and a frontier model reached ECE 0.006 on spam [Claim, Medium]. But cheap LLMs reported 0.82 to 0.85 confidence even when wrong [Claim, Medium], and the 18-task study found verbalised confidence worse than the decision model's (presumed Jev) for 16 of 19 LLMs [Verified, 2609.24574].
- **Cost and latency.** Same as the classification call; negligible extra tokens.
- **Data leaving the machine.** Depends on the model; with Claude, yes to Anthropic.
- **Fit.** Acceptable only as a feature to be recalibrated, never as a raw threshold. Its main practical value is for Claude, where no logprobs exist. Combine with self-consistency (approach 5). [Inference]

### 4. Conformal prediction and risk control (Learn Then Test)

- **How confidence is produced.** Not a model; a wrapper. Take any score, hold out a calibration set of labelled documents, and pick a threshold (or produce a set of plausible labels) with a finite-sample, distribution-free guarantee such as "at most 2% of auto-accepted labels are wrong" or "the true class is in the returned set 95% of the time". Requires exchangeability: future documents must resemble the calibration set. [Verified, Angelopoulos and Bates 2107.07511; Learn Then Test 2110.01052]
- **Calibrated?** Guarantees hold by construction on exchangeable data. Evidence on decision models: naive threshold selection exceeded the target risk in roughly half of settings versus 7.8% for Learn Then Test [Verified, 2610.19811]; a point-estimate threshold broke the promise in 147 of 190 evaluations while Learn Then Test kept it in all [Verified, 2610.36311]. Conformal sets from LLM multiple-choice probabilities correlated tightly with accuracy, but exchangeability weakens for out-of-subject questions [Verified, 2305.18404]. Under drift (new language, new document family, new model version) the guarantee lapses until re-qualified [Verified, 2610.36311 on per-window re-qualification].
- **Cost and latency.** Negligible compute. The real cost is labels: a calibration set of a few hundred per pooled group. With zero errors observed in n audited items, the 95% upper bound on the error rate is about 3/n (rule of three), so roughly 300 clean items are needed to claim at most 1%. [Inference, standard statistics]
- **Data leaving the machine.** None; runs locally on stored scores and labels.
- **Fit.** The recommended mechanism for setting auto-accept thresholds for whichever scorer wins. Prediction sets are natural for ontology assignment: a set of one class auto-accepts, a set of two sibling classes backs off to their parent, a large or empty set escalates or goes to ontology review. [Inference]

### 5. Self-consistency, ensembles and multi-prompt agreement

- **How confidence is produced.** Sample the same question several times (or with shuffled option order, paraphrased instructions, or different models) and use the agreement rate as confidence. Self-consistency was introduced to improve chain-of-thought accuracy by marginalising over sampled reasoning paths [Verified, 2203.11171]; Xiong et al. found consistency across multiple responses mitigates verbalised overconfidence [Verified, 2306.13063]. Kadavath et al. found self-evaluation improves when the model considers many of its own samples [Verified, 2207.05221].
- **Calibrated?** Agreement rates are coarse (k samples give k+1 levels) and need recalibration. Ensembles of similar models share errors: LLM judges agreed more with each other than with human labels on all seven ordinal panels, and higher-tier models repeated the same errors [Verified, 2609.29769]. Option-order shuffling specifically targets the documented first-option bias [Inference]. Jev has vendor cookbooks for self-consistency on choices and nouls (not read in detail).
- **Cost and latency.** k times the base call; parallelisable.
- **Data leaving the machine.** As per the underlying models.
- **Fit.** Best available confidence signal for Claude-based classification (no logprobs), and a cheap robustness check for any scorer via order shuffling. Do not count agreement between different LLMs as independent verification. [Inference]

### 6. Small fine-tuned or few-shot local classifiers (SetFit, embedding plus logistic regression)

- **How confidence is produced.** A trained classification head outputs class probabilities; logistic regression on embeddings or TF-IDF is a classic well-calibrated baseline.
- **Calibrated?** Often well calibrated after simple post-hoc scaling. TF-IDF logistic regression: ECE 0.018 to 0.071 on four of five public datasets, underconfident on Banking77 (0.119) fixed to 0.038 by temperature scaling [Verified, jev-calibration-lab baseline numbers]. Guo et al. showed modern deep networks are often miscalibrated and that temperature scaling is a simple, effective fix [Verified, 1706.04599]. SetFit reaches competitive few-shot accuracy with far fewer parameters, and works multilingually by swapping the sentence-transformer body [Verified, 2209.11055; repository active November 2026, Apache-2.0]. A fine-tuned open decision model needed 250 to 8,000 labels to be non-inferior to Jev in four domains, and did not get there on LIAR2 [Verified, 2610.36311].
- **Cost and latency.** Training in minutes on a laptop; inference milliseconds; zero marginal API cost. Cost is labels and maintenance.
- **Data leaving the machine.** None.
- **Fit.** Strong for stable, frequent facets once a few dozen to a few hundred labels per class exist (document type, client, project). Weak at cold start and for rare or new classes. A natural second phase: bootstrap labels with an LLM plus human review, then train the local classifier, keep the LLM for the tail. [Inference]

### 7. Cascades and routers (FrugalGPT, RouteLLM, Jev-first cascades)

- **How confidence is produced.** A cheap model answers; a scorer or router decides whether to escalate to a stronger model. FrugalGPT learns which model combination to use per query and reports matching the best single model with up to 98% cost reduction on its benchmarks [Verified, 2305.05176]. RouteLLM trains routers from preference data and reports over 2 times cost reduction without quality loss in some cases [Verified, 2406.18665; repository last pushed August 2024].
- **Calibrated?** Routers optimise cost and quality, not calibrated correctness. The key limitation for the Brain: a cascade only helps if the fallback is right where the first stage is wrong. With Jev first, cascades gained at most 2.7 points even with oracle thresholds, and 1.5 points with cross-fitted thresholds, because LLMs repeat Jev's confident errors [Verified, abstract and full text via summary]. A practitioner cascade matched frontier accuracy on spam at one ninth of the escalations, but lost 1.6 points on Banking77 [Claim, Medium].
- **Cost and latency.** Large savings when the fallback is expensive; little or none when it is a cheap LLM [Claim, Medium].
- **Data leaving the machine.** Union of all stages.
- **Fit.** Use for cost, not assurance. A model-to-model escalation never replaces a human or deterministic check for consequential decisions. [Inference]

### 8. Human-in-the-loop review tooling (Argilla, Label Studio)

- **How confidence is produced.** These tools do not produce confidence; they display model suggestions with scores, let reviewers correct them, and collect labels for calibration and retraining.
- **Status.** Argilla 2.x is self-hostable (Docker or Hugging Face Spaces), Apache-2.0, last release v2.8.0 (March 2025); its README now states the original authors have moved on and no new features will be added, only bug fixes [Verified, GitHub]. Label Studio is active (release 1.23.2, September 2026; commits today), Apache-2.0; prediction scores and an ML backend work in the Community edition, but the automated active-learning loop (uncertainty-ordered task sampling with retraining) is documented as Enterprise, with a manual workaround for Community [Verified, docs/source/guide/active_learning.md].
- **Cost and latency.** Free self-hosted; operational overhead of another service.
- **Data leaving the machine.** None if self-hosted locally.
- **Fit.** For a personal system, both are heavier than needed. The Brain already has an HTML review workspace (D-006) and governed writes with receipts. A review queue view in that workspace, with one-click accept, correct and "new class needed", is the smaller design. Label Studio is a reasonable fallback if review volume grows into team use. [Inference]

### 9. Document-AI vendor production patterns (Azure Document Intelligence, Google Document AI, AWS A2I)

- **How confidence is produced.** Per-word, per-field, per-table-cell and per-document-type confidence scores from trained extraction and classification models.
- **Calibration claims.** Azure describes field confidence as "an estimated probability between 0 and 1 that the prediction is correct", recommends using it to auto-accept or flag for human review, warns that OCR confidence and field confidence are separate and both must be checked, and says low document-type confidence indicates the document differs from training data. It gives no universal threshold; training accuracy targets of 80%, or near 100% for financial or medical records [Verified, Microsoft Learn, updated 19 October 2026].
- **Human review services.** Google Document AI Human-in-the-Loop is deprecated since 16 January 2024 [Verified]. Amazon A2I is closed to new customers with no new features planned [Verified]. Its design remains instructive: human loops are triggered either by low confidence or by **random sampling for ongoing audit** [Verified].
- **Data leaving the machine.** Yes, to the cloud vendor.
- **Fit.** Not recommended as services (deprecations, cloud dependency). The patterns transfer directly: composite confidence across pipeline stages (extraction quality and classification separately), document-type confidence as an out-of-distribution signal, and random audit samples alongside low-confidence review. [Inference]

### 10. Selective prediction and abstention (reject option)

- **How confidence is produced.** Any score plus a rule to abstain; evaluated by risk-coverage curves (error rate among accepted items against the share accepted). Geifman and El-Yaniv built selective classifiers for deep networks that reject inputs to guarantee a desired risk level with high probability [Verified, 1705.08500].
- **Calibrated?** Selective prediction only needs good ranking (AUROC, AURC), not good calibration, which is useful because ranking is where Jev and LLM scores are stronger than their absolute calibration. But ranking quality varies by task: Jev's error-ranking AUROC ranged from 0.49 to 0.86 across panels [Verified, full text via summary].
- **Cost and latency.** None beyond the scorer.
- **Data leaving the machine.** As per the scorer.
- **Fit.** The right evaluation frame for the Brain: for each facet, plot audited error against auto-accept coverage for each candidate scorer and pick the one with the most coverage at the target error. "Abstain" in the Brain should mean back off to a parent class or leave the facet provisional, not "ask the user now". [Inference]

## Proposed escalation policy for The Brain

Status: proposal for review under D-023 and O-007. Nothing here is accepted.

### Principles

- **Separate blocking from non-blocking review.** A document is always ingested, preserved and searchable. Labels a model assigns are provisional and reversible, carry their score, model version and threshold version, and can be corrected later without data loss. Only decisions whose error would be costly before correction block and interrupt the user. [Inference, consistent with D-004 and the "misclassified documents stay discoverable" note in jev-and-task-routing.md]
- **Back off before escalating.** Below threshold for a fine class, assign the parent class (or leave the facet unset) and continue. The vendor SIC cookbook shows the effect: division-level answers were right 78% of the time where forced group answers were right 50% [Vendor claim, n=60].
- **Confidence comes from measurement, not from the model.** Every auto-accept threshold is set by Learn Then Test (or a Beta lower bound) on held-out Brain labels, per pooled facet group, per model version, per language group.
- **Treat documents as untrusted.** A classification that the document's own text argues for, or that flips under option shuffling or paraphrase, is not auto-accepted.

### Three outcomes per decision

- **Auto-accept (no human).** The facet is low-consequence and reversible, the recalibrated probability clears the risk-controlled threshold, option-order shuffle agrees, deterministic validators pass, and no injection or anomaly flag is set. The label is applied as provisional-accepted and enters the random audit pool.
- **Sample (no interruption).** A uniform random fraction of auto-accepted decisions, plus all backed-off decisions, go into a non-blocking review queue reviewed in batches when the user chooses. Suggested starting audit rate: 10% until 300 audited items per pooled group, then 2 to 5% (proposal, to be tuned against measured burden).
- **Escalate (interrupt or block).** Only for the never-alone list below, for consequential facets below threshold, for documents flagged as possible injection or out of distribution (new language, new source family, extraction quality low), and for "none of these fits" when the document cannot be filed even at the parent level. "None of these fits" normally goes to an **ontology review queue**, batched, where a generative model proposes a new class with examples and the user approves or rejects it; it is not a per-document question.

### What must never be decided by a model alone

- Access, permissions and sensitivity downgrades (registry: access decisions are deterministic).
- Deletion or exclusion of a source.
- Identity merges (people, clients, projects) and their reversal.
- Superseding an accepted decision, or promoting a proposal or estimate to a decision (failure records 5 and 13 in system-improvement.md).
- Creating, renaming, splitting or merging ontology classes, or changing their definitions.
- Changes to thresholds, audit rates or the policy itself (the improvement loop must not change its own acceptance tests).
- Any decision on a document flagged as possible prompt injection or adversarial content.

### How thresholds are set from measured calibration

- **The target error per facet comes from costs.** Auto-accept a facet when P(wrong) times the cost of acting on a wrong label until it is caught (including affected descendants and any external use) is below the cost of a review (the user's minutes). That inequality sets each facet's target error; Learn Then Test then enforces it.
- **Provisional, reversible labels make a false accept cheap**, so non-blocking facets can run a looser target and blocking facets a strict one. This, more than any model choice, is the lever behind "bother the human less". A false escalation costs user attention and erodes trust in the queue; a false accept on a blocking facet (wrong client, wrong sensitivity) can propagate before it is caught.
- **Calibration and audit labels must be uniformly random.** Labels chosen by uncertainty sampling or active learning are fine for training a classifier, but they are not exchangeable with real traffic, so thresholds fitted on them (Learn Then Test, conformal) would be biased. Keep the calibration set and the audit pool as uniform random samples, separate from any actively selected training labels.

1. **Build a labelled set.** Start with 300 to 500 real Brain documents across the expected families and languages, labelled by the user per facet. Split by source family so near-duplicates do not leak across splits. Keep an untouched holdout (system-improvement.md rules).
2. **Score with each candidate.** At minimum: a recalibrated local baseline (embedding plus logistic regression or SetFit), a local open-weight model's label probabilities, Claude with self-consistency agreement, and Jev if processing terms are approved. Record cost and latency.
3. **Recalibrate** each scorer with temperature, Platt or isotonic scaling using cross-fitting.
4. **Choose thresholds with Learn Then Test** at a target error per facet group, for example at most 2% wrong among auto-accepted document types (proposal). Pool small classes; per-class thresholds are not statistically supportable at personal-system volumes.
5. **Compare on risk-coverage curves**: the winner is the scorer with the most auto-accept coverage at the target error, net of cost and data-processing constraints.
6. **Pin** thresholds to model version, provider route, question wording and language group. Re-qualify on any version change (Jev 1.16 explicitly), new language or source family, extraction pipeline change, or when audited error drifts above target.

### How to measure review burden

- Interruptions (blocking escalations) per 100 ingested documents, the primary "bother the human" metric; target to be set under O-008.
- Non-blocking review items per 100 documents and reviewer minutes per week.
- **Override rate**: share of escalated or sampled items where the user changed the answer. A very low override rate on escalations means thresholds are too conservative; a rising rate on random audit means drift.
- **Audited error rate of auto-accepted labels** with its upper confidence bound (for example 0 errors in 300 means at most about 1% at 95%).
- Auto-accept coverage per facet and back-off rate.
- Ontology review queue size and age, and the share of "none fits" that became new classes.
- Mean time to correct a wrong auto-accepted label once found, and the number of descendants affected (dependency invalidation, failure record 9).

### Why the random audit is mandatory

Reviews of escalated items only cover the low-confidence region. Without a uniform random sample of auto-accepted items, the error rate where it matters most, high-confidence errors, can never be measured, and confident shared errors (the 96% repeat finding) stay invisible. A2I built random sampling in for the same reason. [Inference, supported by Verified sources]

## Open questions for the user

- Which facets are consequential enough to block (for example client and project assignment, sensitivity) versus freely provisional (topic tags)?
- Which languages and document families should the first labelled set cover?
- Is sending document text to a US vendor (TypeSafe, OpenRouter, Anthropic) acceptable for which source classes, or should first-pass classification be local only?
- What weekly review time is acceptable (input to O-008)?

## Sources

All accessed 19 December 2026.

TypeSafe and Jev:

- typesafe-ai plugin skill v0.5.7 (local plugin cache), SKILL.md.
- [Confidence](https://docs.typesafe.ai/confidence.md)
- [Models and pricing](https://docs.typesafe.ai/models.md)
- [Model changelog](https://docs.typesafe.ai/changelog.md)
- [Model jaggedness](https://docs.typesafe.ai/model-jaggedness.md)
- [Hierarchical classification cookbook](https://docs.typesafe.ai/cookbooks/hierarchical_classification.md)
- [Classification using confidence cookbook](https://docs.typesafe.ai/cookbooks/classification_using_confidence.md)
- [Legal](https://docs.typesafe.ai/legal.md), [Data Processing Agreement](https://typesafe.ai/legal/data-processing) (not read), [Privacy policy](https://typesafe.ai/legal/privacy-policy)
- [Documentation index](https://docs.typesafe.ai/llms.txt)

Independent evaluations of Jev:

- Rao and Callison-Burch, [Decision Models vs. LLMs as Rubric Judges](https://arxiv.org/abs/2609.29769), v3 13 October 2026.
- Tang and Zheng, [Typed Decision Models: An Early Evidence Audit and Evaluation Checklist](https://arxiv.org/abs/2609.32160), 26 September 2026.
- Ibrahim and Zaki, [Evaluating Decision Models for Text Annotation in Computational Social Science](https://arxiv.org/abs/2609.24574), v2 23 September 2026.
- Denney and DiGiuseppe, [JEV versus LLMs: Accuracy, Cost and Calibration on Seven Political Science Replications](https://arxiv.org/abs/2610.06625), October 2026.
- You et al., [Native Probability Outputs for Clinical Triage](https://arxiv.org/abs/2610.24692), 17 October 2026.
- Brom and Weigang, [Confidence Is Not a Promise: A Reference Audit of Typed Decision Models](https://arxiv.org/abs/2610.36311), v3 2 December 2026.
- Messoudi and Mansar, [Calibration and Risk-Budgeted Decisions with System One Models](https://arxiv.org/abs/2610.19811), 14 October 2026.
- Li, He and Li, [Beyond Calibration: Do a Typed-Decision Model's Probabilities Obey the Probability Axioms?](https://arxiv.org/abs/2609.33209), 27 September 2026.
- Hu et al., [JevAdvBench](https://arxiv.org/abs/2609.31142), v2 26 October 2026.
- Wang et al., [Hidden Risks of Jev](https://arxiv.org/abs/2610.04985), 4 October 2026.
- Lan et al., [From Detection to Decision: Calibration and Deferral for Prompt-Injection Detection](https://arxiv.org/abs/2610.20907), 14 October 2026 (Jev AUROC 0.871 versus LLM judge 0.897; above 91.8% escalation needed at a 1% false-negative target).
- Ravvich, [TypeSafe's Jev beyond the hype: an Independent Benchmark](https://medium.com/@pravvich/typesafes-jev-beyond-the-hype-an-independent-benchmark-8bdc1c99d000), Medium, 23 September 2026 (practitioner, single run, Jev 1.13).
- [veermshah/jev-calibration-lab](https://github.com/veermshah/jev-calibration-lab), GitHub, updated 11 November 2026. Evaluation harness only: its Jev and Claude numbers are synthetic dry-run outputs; only the logistic regression baseline numbers are real.
- Search also surfaced, not read: [Calibrated Decisions at Scale (crash narratives)](https://arxiv.org/abs/2609.24052), [Narrow Decision Models](https://arxiv.org/abs/2610.25553), [prefactor.tech blog on RLCD](https://prefactor.tech/blog/jev-calibrated-confidence-is-not-correctness).

Calibration, conformal and selective prediction:

- Guo et al., [On Calibration of Modern Neural Networks](https://arxiv.org/abs/1706.04599)
- Kadavath et al., [Language Models (Mostly) Know What They Know](https://arxiv.org/abs/2207.05221)
- Tian et al., [Just Ask for Calibration](https://arxiv.org/abs/2305.14975)
- Xiong et al., [Can LLMs Express Their Uncertainty?](https://arxiv.org/abs/2306.13063)
- Geng et al., [A Survey of Confidence Estimation and Calibration in Large Language Models](https://arxiv.org/abs/2311.08298)
- OpenAI, [GPT-4 Technical Report](https://arxiv.org/abs/2303.08774) (calibration figure, cited from memory)
- Angelopoulos and Bates, [A Gentle Introduction to Conformal Prediction](https://arxiv.org/abs/2107.07511)
- Angelopoulos et al., [Learn then Test](https://arxiv.org/abs/2110.01052)
- Kumar et al., [Conformal Prediction with Large Language Models for Multi-Choice Question Answering](https://arxiv.org/abs/2305.18404)
- Quach et al., [Conformal Language Modeling](https://arxiv.org/abs/2306.10193)
- Geifman and El-Yaniv, [Selective Classification for Deep Neural Networks](https://arxiv.org/abs/1705.08500)
- Wang et al., [Self-Consistency Improves Chain of Thought Reasoning](https://arxiv.org/abs/2203.11171)

Classifiers, cascades and routers:

- Tunstall et al., [SetFit](https://arxiv.org/abs/2209.11055), [huggingface/setfit](https://github.com/huggingface/setfit)
- Chen et al., [FrugalGPT](https://arxiv.org/abs/2305.05176)
- Ong et al., [RouteLLM](https://arxiv.org/abs/2406.18665), [lm-sys/RouteLLM](https://github.com/lm-sys/RouteLLM)

Human review and document-AI vendors:

- [argilla-io/argilla](https://github.com/argilla-io/argilla), [Argilla docs](https://docs.argilla.io/latest/)
- [HumanSignal/label-studio active learning guide](https://github.com/HumanSignal/label-studio/blob/develop/docs/source/guide/active_learning.md)
- Microsoft, [Interpret and improve accuracy and confidence scores](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/concept/accuracy-confidence)
- Google, [Document AI Human-in-the-Loop](https://docs.cloud.google.com/document-ai/docs/hitl) (deprecated)
- AWS, [Using Amazon Augmented AI for Human Review](https://docs.aws.amazon.com/sagemaker/latest/dg/a2i-use-augmented-ai-a2i-human-review-loops.html)

Claude API:

- Anthropic, [Create a Message reference](https://platform.claude.com/docs/en/api/messages/create) (checked for a logprobs parameter; none present)
