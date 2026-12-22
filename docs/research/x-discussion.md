# X discussion: primary accounts and practical signals

Research date: 28 September 2026. Status: research evidence, not an architecture decision.

## Method and limits

Verified the existing account-bound `x-readonly` CLI with a successful live identity check, then used read-only public search. The initial sandboxed check failed; the network-enabled check succeeded. No browser credential extraction, posting, account changes, or private-message access occurred.

Four focused searches were preserved as reduced public-post records under `/tmp/the-brain-research/`: Karpathy on wiki; LLM Wiki/Open Brain failure modes; Open Brain usage; graph/ontology evidence. Two initial exploratory searches also informed query refinement. Quoted posts can appear alongside matched posts. This is a targeted qualitative sample, not a representative survey or an exhaustive search of X. The user's bookmarks and private content were not researched.

The installed xAI Research skill is another available route for public X research. It was inspected but did not need to be called because the dedicated account-bound reader worked.

## Findings

| Source | Date | What it supports | Evidence boundary |
| --- | --- | --- | --- |
| [Karpathy: original LLM Knowledge Bases post](https://x.com/karpathy/status/2039805659525644595) | 2 April 2026 | Incrementally maintained wiki pages with raw inputs, navigation, synthesis, and durable outputs; he reports useful navigation at his own modest corpus size. | First-person experience, not a retrieval benchmark or organisation-scale test. |
| [Karpathy: source authority clarification](https://x.com/karpathy/status/2039832199399350722) | 2 April 2026 | Curated raw inputs remain authoritative; the derived wiki stays separate and links back. | Evidence of intended design, not proof that an implementation enforces it. |
| [Karpathy: ingestion clarification](https://x.com/karpathy/status/2039812403962253744) | 2 April 2026 | His initial workflow admits sources individually with human involvement, becoming easier as the pattern stabilises. | Does not demonstrate unattended connector ingestion. |
| [Karpathy: portability and inspection](https://x.com/karpathy/status/2040572272944324650) | 4 April 2026 | Explicit navigable memory, user-controlled data, interoperable files, and the ability to use different AI tools. | Design preference; these properties can inform other storage architectures. |
| [Karpathy: reading and judgement](https://x.com/karpathy/status/2041162213160091996) | 6 April 2026 | Automated writing still requires human reading and judgement; he reviews summaries and how new material fits. | Does not establish a universal required review cadence. |
| [Farza: Farzapedia](https://x.com/FarzaTV/status/2040563939797504467) | 4 April 2026 | Reports using a linked personal wiki to supply context to creative work, including synthesis across different source types. | Self-reported comparison with an earlier RAG system. No controlled evaluation. His personal-life corpus is outside our agreed first scope. |
| [Mehmet Goekce: maintained wiki experience](https://x.com/mehmetgoekce/status/2103770215473389704) | 26 September 2026 | Reports maintaining a Logseq wiki since April; identifies schema ownership and ongoing bookkeeping as work that remains. | Practitioner anecdote; underlying corpus and gains were not independently assessed. |
| [Open Brain user: shared MCP access](https://x.com/thebytorsnowdog/status/2103571160726192507) | 25 September 2026 | Reports multiple AI clients reading and updating one memory service. | Confirms a reported user journey, not correctness, isolation, or guaranteed compatibility. |
| [Practitioner account of memory-tool overhead](https://x.com/chakhan22/status/2077792440686182911) | 16 July 2026 | Reports low-value memory generation and excessive background work in a tool trial. Useful lead for testing utility and resource limits. | Unverified incident with insufficient reproduction detail. Do not generalise its counts or accuse a project of a confirmed defect. |

## Implications for this project

These are our inferences from the sample, not claims made by every source:

1. Preserve an inspectable knowledge layer that people can read, correct, export, and use across AI clients.
2. Separate original evidence from generated interpretation. Reusing a generated synthesis must not make it independent evidence for itself.
3. Treat ingestion as a stateful lifecycle: admission, extraction, draft knowledge, review where needed, publication, update, and withdrawal.
4. Measure useful reuse and improved outputs, not numbers of pages, memories, entities, or graph edges.
5. Bound background processing. Unbounded self-reflection and regeneration can add cost and duplicate information without improving knowledge.
6. Keep the user's agreed professional scope. Public examples based on diaries and private messages do not establish a requirement to ingest those sources.

## Excluded from technical evidence

Search results contained generic tool lists, product promotion, unverified volume/cost claims, unrelated uses of ontology, and posts linking to articles without substantive text. Those were discovery leads only. In particular, suggestions to stack several memory products together are not evidence that their data models, provenance, or deletion semantics compose correctly.
