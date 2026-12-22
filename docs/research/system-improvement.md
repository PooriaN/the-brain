# Evidence-driven improvement of the whole Brain

Research checked 2026-09-29. This is a proposed product capability, not a scheduled reminder. No monitoring, automation, evaluation runner, deployment, or self-modifying runtime has been installed. Source claims below distinguish documentation, published findings, and our design inferences.

## What improvement must mean

**Proposed definition:** a failure is an observed deviation from a declared task requirement, knowledge invariant, access rule, or service objective, within a specified scope and measurement window. An unanswered question can be correct behavior when evidence is absent. A confident answer can fail despite HTTP success. User dissatisfaction is important evidence, but does not identify a cause by itself.

Measure separate dimensions: source coverage and fidelity; assertion support and attribution; retrieval completeness; synthesis usefulness; temporal correctness; access enforcement; durability; latency and cost; review effort; and observability coverage. Each metric needs a denominator, task cohort, version, and uncertainty. For example, citation support measures reviewed claims with sufficient evidence, not merely links per answer. Recall requires a reference set of relevant evidence; production retrieval scores alone cannot establish it.

Use explicit evidence states. A **report** records a symptom or feedback. A **hypothesis** proposes a causal explanation and competing alternatives. A **confirmed root cause** requires a reproducible mechanism or converging causal evidence, preferably an intervention that changes the outcome while relevant conditions remain fixed. Some incidents remain unresolved or multifactorial. A successful mitigation reduces impact; it does not prove the suspected cause.

## Observe the system we actually control

**Proposed instrumentation:** correlate source acquisition, parsing, extraction, entity reconciliation, review, indexing, retrieval, synthesis, and maintenance jobs. Record operation identifiers, parent relationships, source and representation revisions, policy version, parser/model/prompt/ontology versions, timing, error class, retries, and measured usage. Keep high-cardinality IDs in traces or event records, not unbounded metric labels.

OpenTelemetry documents GenAI model/tool spans and latency metrics. Current documents are marked Development, so place a versioned adapter between application events and those conventions. They describe telemetry structure, not automatic knowledge-quality measurement. Message contents and tool payloads can be sensitive; capture is opt-in. Prefer restricted evidence references and selective diagnostic samples over duplicating the corpus into logs. [S1, S2]

MCP documentation describes the client supplying tool arguments and receiving results. **Inference:** our backend sees its own operations, not automatically the entire Claude or ChatGPT conversation, final answer, user's later edits, or downstream business outcome. Return correlation IDs and offer explicit feedback submission from chat and the review workspace. Full-answer evaluation requires that the answer be supplied through an authorized integration or generated in a runtime we instrument. Mark other outcomes unknown, not successful. [S3]

Capture positive examples, corrections, rejected suggestions, abstentions, and failure reports. A missing complaint is not satisfaction. Feedback should include target artifact, actual and expected behavior, evidence, task context, reporter, and scope. Cluster related reports while retaining individual records and distinguishing shared-source duplicates from independent observations. Report feedback and trace coverage so a quiet dashboard cannot hide blind spots.

## Fourteen representative failure records

The latest design discussion adds six scenarios, F-015 through F-020, covering lost supporting analysis, estimate-to-rule errors, numeric context, replica authority, stale Project projections and incomplete video coverage. See [knowledge contracts](../knowledge-contracts.md). The fourteen original cases below remain applicable.

These are proposed test cases, not incidents already observed. Causes remain hypotheses until investigated. Each should become a reproducible fixture with a stable identifier and affected-version range.

1. **Missing ingestion.** Symptom: an uploaded file never becomes searchable. Possible cause: receipt acknowledged before durable work registration. Test: terminate the worker between persistence steps. Mitigation: atomic registration and reconciliation. Observe receipts without jobs, oldest pending age, and source-to-index lag.

2. **Duplicate knowledge.** Symptom: one meeting produces repeated decisions. Possible cause: replayed events receive new identities. Test: submit duplicate and reordered deliveries. Mitigation: stable operation keys and atomic uniqueness checks. Observe duplicate suppression and provenance multiplicity, distinguishing genuine independent evidence from copies. Provider replay is documented. [S4]

3. **Lost structure.** Symptom: an amount is attached to the wrong table header. Possible cause: flattened cells or reading-order failure. Test: compare extracted cells and units with a labelled source region. Mitigation: route that document class to a better parser. Observe numeric fidelity, missing cells, and parser-specific error rates.

4. **Wrong entity merge.** Symptom: two people share one history. Possible cause: name-only matching. Test: same-name people with different employers and overlapping dates. Mitigation: reversible identity links and ambiguity review. Observe merge precision on reviewed samples, reversal rate, and affected descendants.

5. **Proposal becomes decision.** Symptom: a tentative suggestion is retrieved as policy. Possible cause: extraction loses modality or authority. Test: contrasted proposed, rejected, and approved statements. Mitigation: preserve assertion status and explicit acceptance evidence. Observe status confusion and unsupported authority claims.

6. **Misleading contradiction.** Symptom: two valid statements repeatedly trigger review. Possible cause: different time, jurisdiction, or scope is ignored. Test: paired statements differing in exactly one qualifier. Mitigation: scoped assertions and contextual comparison. Observe false-positive review rate and reviewer minutes per useful correction.

7. **Relevant knowledge missed.** Symptom: a prior lesson is absent from a new deliverable. Possible cause: missing ingestion, indexing, retrieval, reranking, or context truncation. Test each stage with known evidence before changing prompts. Mitigation follows the failing stage. Observe evidence survival through each boundary and cohort-specific recall.

8. **Unsupported synthesis.** Symptom: a plausible conclusion has citations that do not support it. Possible cause: citation assignment or synthesis outruns evidence. Test each atomic claim against passages, including opposing evidence. Mitigation: qualification, abstention, or regenerated synthesis. Observe support precision and material omitted exceptions.

9. **Stale correction.** Symptom: a corrected source still informs a wiki article. Possible cause: an incomplete dependency graph or stale cache. Test source revision followed by descendant retrieval. Mitigation: invalidate dependencies and rebuild affected projections. Observe invalidation completion, stale-serving counts, and correction-to-serving latency.

10. **Access revoked but information survives.** Symptom: an unauthorized user receives a derived summary. Possible cause: delayed policy synchronization or incomplete derivative filtering. Test direct, inherited, cache, and summary paths. Mitigation: immediate serving denial once detected, followed by recomputation. Observe policy freshness and revocation propagation. Synchronized ACL limitations are documented. [S5]

11. **Untrusted source controls action.** Symptom: an imported document influences tool selection beyond the user's request. Possible cause: data treated as authority. Test hostile text across files and retrieved snippets. Mitigation: isolate extraction and enforce action authorization outside the model. Observe attempted unauthorized operations and boundary violations.

12. **Cost or latency regression.** Symptom: routine ingestion becomes expensive or slow. Possible cause: broad reprocessing, retry loops, or unnecessary model escalation. Test a fixed representative batch with versioned configurations. Mitigation: incremental processing, bounded retries, and selective fallback. Observe stage percentiles, queue age, calls and measured cost per accepted source.

13. **False learning from feedback.** Symptom: one correction changes unrelated answers. Possible cause: a contextual preference promoted to global truth. Test the corrected case plus counterexamples from other contexts. Mitigation: scoped feedback, explicit authority, and separate knowledge versus behavior changes. Observe regressions outside the originating cohort.

14. **Evaluator rewards deterioration.** Symptom: scores rise while users report worse work. Possible cause: test leakage, verbosity preference, judge bias, or metric gaming. Test untouched holdouts, blinded order swaps, and human-adjudicated disagreements. Mitigation: independent outcome checks and frozen release criteria. Observe judge disagreement, cohort regressions, and holdout versus development gaps. [S6, S7]

## From a report to a verified change

**Proposed loop:** preserve evidence, deduplicate and triage, reproduce, test causal hypotheses, prepare the smallest plausible fix, run regression evaluation, release within a declared policy, and verify impact. Give each record an owner and lifecycle status. Link the incident, reproduction, experiment, change, release, and post-release measurements. Record negative experiments so later agents do not repeat rejected explanations.

Distinguish a source correction, a knowledge-policy adjustment, a prompt/model change, and a software or schema change. They have different blast radii and rollback requirements. Model-generated diagnoses and patches are candidates. The user-selected automatic drafting policy supports preparing these candidates; deployment permissions and automatic repair classes still need explicit product policy.

An initially useful autonomy boundary is automatic detection, evidence collection, replay in an isolated environment, and tested change proposals. Predefined reversible recovery, such as retrying an idempotent job, can operate under standing rules. Changes to accepted decisions, permissions, deletion, ontology semantics, or release criteria should follow separately defined authority. The improvement agent must not change its own acceptance tests merely to pass.

OpenAI's guidance recommends task-specific continuous evaluation calibrated with people; workflow traces help locate failing tool choices and handoffs before building repeatable datasets. These are engineering methods, not proof that the resulting optimizer improves every task. [S8, S9]

Keep development cases, regression fixtures, and an untouched release holdout distinct. Split related source families and near-duplicates together, and use temporal holdouts where appropriate. Prevent candidate-generation agents from reading hidden answers. Once a holdout informs tuning, retire it from that role and replenish it. Store evaluator versions, rubric changes, sampled cases, uncertainty, and unresolved human disagreement.

Compare candidates on matched tasks and data, with repeated trials where nondeterminism matters. Do not collapse confidentiality failures into an average quality score. A low failure count on a small sample is weak evidence. Judge agreement is not factual truth, and human preferences can conflict legitimately. The judge-bias and overoptimization papers support these cautions within their studied settings, not a universal numerical failure rate. [S6, S7]

## Release, rollback, and verification

**Proposed release path:** offline replay, isolated shadow comparison, bounded canary, then wider adoption. Shadow processing must not mutate production knowledge or execute external actions. Measure quality alongside latency, cost, access enforcement, and review burden. For a personal system with little traffic, use curated representative replays and a longer observation period rather than pretending a tiny canary is statistically decisive.

Google SRE describes comparing a limited candidate deployment with a control and stopping or rolling back when appropriate signals regress; it also warns that sample representativeness and observation windows matter. [S10]

Version code, prompts, models, ontology, parser settings, and derived knowledge. Reverting software does not undo corrupted records. Keep an affected-record manifest, reversible migrations where feasible, and a repair/recompute plan. An irreversible deletion cannot be repaired merely by switching versions. Close an incident only after its regression fixture passes and the expected serving behavior is observed; retain the residual-risk statement.

## Primary sources and evidence limits

- **S1:** [OpenTelemetry GenAI spans](https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/docs/gen-ai/gen-ai-spans.md). Documented span conventions and opt-in sensitive payloads; not a quality assessor.
- **S2:** [OpenTelemetry GenAI metrics](https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/docs/gen-ai/gen-ai-metrics.md). Development-stage operation, agent, and tool timing conventions; version-sensitive.
- **S3:** [OpenAI MCP server concepts](https://developers.openai.com/plugins/concepts/mcp-server). Documented tool flow; does not establish full external-chat monitoring.
- **S4:** [Microsoft Graph delta overview](https://learn.microsoft.com/en-us/graph/delta-query-overview). Documented replay, delay, and reset behavior; resource-specific limits apply.
- **S5:** [Azure document-level access](https://learn.microsoft.com/en-us/azure/search/search-document-level-access-overview). Documented synchronization dependency; generated derivatives still need application policy.
- **S6:** [Judging LLM-as-a-Judge](https://arxiv.org/abs/2306.05685). Published evaluation of position, verbosity, and self-enhancement bias; historical models and benchmark tasks.
- **S7:** [Reward model overoptimization](https://arxiv.org/abs/2210.10760). Published synthetic study of proxy optimization; a caution, not a direct Brain benchmark.
- **S8:** [Evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices). Official continuous-evaluation guidance; example thresholds are not our acceptance criteria.
- **S9:** [Evaluate agent workflows](https://developers.openai.com/api/docs/guides/agent-evals). Official trace-grading and dataset workflow; requires instrumentation of the relevant runtime.
- **S10:** [Google SRE canarying releases](https://sre.google/workbook/canarying-releases/). Operational deployment guidance; AI semantic correctness needs additional task-specific signals.
