# EmbeddingGemma 2 or bge-small: decision under D-061

20 December 2026. D-061 delegates this decision to Fable. This document is the decision and its plan. It changes no code, installs nothing and records nothing in the Brain.

## Verdict

**ADOPT AFTER A/B TEST ON THE BENCHMARK.**

EmbeddingGemma 2 is the better model on every published measure that matters to the Brain, and it is the right long-term choice. It is not adopted today for three real reasons, none of them effort:

1. **The Brain's rule is that its own benchmark decides** (D-053, and the blueprint lesson that vendor scores are not proof). No published number compares the two models on the same benchmark version, and none is on the Brain's kind of text.
2. **It cannot be switched on without a download the user has not approved.** llama.cpp is not installed on this Mac, and D-050 says installs are asked for separately.
3. **Today's benchmark run is the bge-small baseline** (D-061). Changing the embedder before that baseline exists would make the weekly scores incomparable.

The test is cheap because the engine already keeps one vector table per backend and model, so both sets can live side by side. The rule below is fixed in advance, and a tie goes to EmbeddingGemma 2.

## The decision rule, fixed before the test

Run benchmark arms A (the Brain) and C (the statement arm) twice on the same corpus, questions, model and judge: once with bge-small, once with EmbeddingGemma 2 at 768 dimensions. Add a third run at 256 dimensions.

**Adopt EmbeddingGemma 2 if both hold:**

- Retrieval: the share of questions whose must-have source passage appears in the top 10 search results is not lower than bge-small's by more than 2 points.
- Answers: the blind-judged total for arm A is not lower by more than the run-to-run noise (measure the noise by running the bge-small arm twice).

**A tie adopts it,** because of what the benchmark cannot measure: non-English material, passages longer than 512 tokens, and images, audio and video in M7.

**Do not adopt if** retrieval falls by more than 2 points, or a full re-index of the real store takes more than 30 minutes on this Mac, or a query embedding takes more than 150 ms at the median.

**Dimensions:** use 256 if it is within 1 point of 768 on both measures; otherwise 768.

One fairness check first: confirm the bge-small arm embeds queries with its own query instruction. `brain/semantic.py` calls one `embed(texts)` for both queries and documents, so it probably does not. Fix that for both models before comparing, or the test flatters whichever model needs prompts less.

## What EmbeddingGemma 2 is

### Verified on this Mac (read from the file headers, not from DigUp's index)

- `~/Library/Application Support/DigUp/Models/embeddinggemma-2-Q8_0.gguf`: 310 MB, architecture `gemma-embedding2`, size label 271M, 24 blocks, output embedding length 768, mean pooling, non-causal attention, tokenizer `gemma4`, licence field `apache-2.0`, languages `multilingual`, 8-bit quantisation.
- `mmproj-embeddinggemma-2-Q8_0.gguf`: 555 MB, size label 473M, a vision encoder (16 blocks, 224-pixel images, 16-pixel patches) and an audio encoder (12 blocks, 128 mel bins), both projecting to 512.
- Not installed here: `llama-server`, `ollama`. Installed: Homebrew, and `fastembed` 0.10.0 with `onnxruntime` in `.venv-extras`.
- The machine: Apple M3, 16 GB.

### From Google's model page (Hugging Face `google/embeddinggemma-2`, read 20 December 2026)

- **Licence:** Apache 2.0, with the line "Deployments must adhere to the Gemma Prohibited Use Policy".
- **Size:** 740M parameters in total: 270M text, 170M vision, 300M audio. Text-only use needs only the text model.
- **Context:** 8,192 tokens.
- **Dimensions:** 768, with Matryoshka truncation to 512, 256 or 128.
- **Scores by dimension** (MTEB multilingual v2, MTEB English v2, MTEB code v1):
  - 768: 61.36, 68.46, 78.68
  - 512: 61.17, 68.41, 77.24
  - 256: 60.41, 67.78, 76.18
  - 128: 57.89, 65.68, 71.41
- **Against EmbeddingGemma 1:** multilingual 61.36 against 61.15; code 78.68 against 68.76. The page gives no English figure for the first model. The paper's summary reports "a modest regression" on English.
- **Modalities:** text, images, video and audio in one vector space. Roughly 29 images, 58 video frames or 327 seconds of audio fit in the context.
- **Prompts** (text only): queries as `task: search result | query: {query}`; documents as `title: {title} | text: {content}`, with `title: none` when there is no title. Other task prefixes exist for question answering, fact checking, code retrieval, classification, clustering and similarity.
- **Precision:** "Do not use float16".
- Quantised scores (Q8, Q4) are not stated.

### From third parties (not verified by this review)

- llama.cpp needs a build that includes the `gemma-embedding2` support merged on 6 October 2026.
- Speed through llama.cpp with Metal: about 14 ms for a 32-token query on an M4 with 16 GB; about 29 documents of 400 tokens per second on an M5. Chunks near 512 tokens give the best throughput; 8,192-token inputs run at about a third of that rate.
- Text vectors from llama.cpp match the reference implementation (cosine 0.99999). Image vectors from llama.cpp differ from the official preprocessing and are not interchangeable with official image vectors.

## What bge-small is

- `BAAI/bge-small-en-v1.5` through fastembed, the default in `brain/semantic.py` (`FastEmbedBackend`).
- From the reviewer's knowledge of its model card, not re-fetched today: about 33M parameters, 384 dimensions, a 512-token input limit, English only, MIT licence, MTEB English (version 1) average about 62 and retrieval about 52.
- It recommends a query instruction for retrieval, which the Brain's code does not appear to apply.

## The comparison

**Quality**

- Published scores favour EmbeddingGemma 2, but the two models' numbers come from different benchmark versions, so the size of the gap is unverified. Treat "clearly better on English retrieval" as a likely claim, not a fact.
- At 256 dimensions it loses under 1 point on English, and its vectors are then smaller than bge-small's 384.

**Things bge-small cannot do at all**

- **Languages.** bge-small is English only. Any Dutch or French material entering through M3 feeds is poorly served today.
- **Long passages.** bge-small sees the first 512 tokens. A long transcript turn or document section is embedded on its opening only. EmbeddingGemma 2 takes 8,192.
- **Other modalities.** M7 (YouTube, Instagram, X) needs images, audio and video. One model that puts them in the same space as text means a screenshot, a spoken passage and a note can be searched together. The projector for this is already on disk.
- **Code.** A large gain on code retrieval, useful for a project that curates its own repository.

**Speed and size**

- The text model is about eight times larger than bge-small. Indexing will be slower, and still small: an estimate from the third-party figures is single-digit minutes for the benchmark corpus (about 1.2 million tokens) on this M3. This is an estimate to be replaced by the measured figure.
- Memory: about 0.4 GB for the text model at 8-bit. Fine beside Postgres on 16 GB.
- The SQLite fallback compares vectors in pure Python; 768 dimensions doubles that cost against 384. The Postgres engine (D-053) is unaffected. Another reason to prefer 256 if it holds.

**Operations**

- bge-small runs in a subprocess through the extras interpreter, with no server.
- EmbeddingGemma 2 through llama.cpp is one more local server to keep running. The Brain already runs its own Postgres on port 5433, so this is a known pattern.

## How the Brain would run it

**Recommended: llama.cpp's `llama-server`, from Homebrew, as the Brain's own local server.**

- DigUp already proves this model and this runtime on this Mac.
- One binary, Metal acceleration, an OpenAI-compatible `/v1/embeddings` endpoint, no Python dependency.
- The Brain's code stays standard-library only; it talks HTTP, as `OllamaBackend` already does.

**Alternatives weighed**

- sentence-transformers in `.venv-extras`: the officially documented path, but it pulls in PyTorch (gigabytes) and a larger download than the model itself.
- fastembed: no evidence it ships this model.
- Ollama: not installed; a heavier service for one model.
- DigUp's own server or index: excluded. Its index covers other folders that may hold work material (D-042). Only the model file is of interest, and the Brain should use its own copy.

## Licence, and what an open-source Brain may ship

- The model is Apache 2.0 per the model page and the file's own metadata, with the Gemma Prohibited Use Policy applying to deployments. This review did not read the licence or policy text itself; read both before release.
- Earlier Gemma-family models, including the first EmbeddingGemma, were under the Gemma Terms of Use. Do not assume those terms; do not assume they are gone for every variant either.
- **May:** name the model as the recommended embedder, ship the backend code, publish benchmark results, and redistribute the weights under Apache 2.0 with the licence and notices.
- **Should not:** bundle the weights in the repository. They are 310 MB, the local file is a third-party 8-bit conversion of unknown origin, and a pinned name and hash with a download instruction is cleaner. Point users to Google's own release.
- **Must:** state the Prohibited Use Policy in the documentation next to the model name, and keep the embedder optional so the Brain still runs with bge-small or with no embedder.
- Vectors produced by the model carry no stated restriction.
- bge-small is MIT; llama.cpp is MIT. Neither constrains the Brain's own licence.
- Data: the model runs locally. It is not a new processor under O-006, and no material leaves the machine.

## Implementation plan

Needed for the test, and it is the adoption plan if the rule passes.

**Step 1. Approvals (the user)**

- Approve `brew install llama.cpp`. Check that the installed build is later than 6 October 2026.
- Approve a 310 MB model file for the Brain: either a copy of the DigUp file, or a fresh download of Google's release. Recommended: a fresh download from the official source, so the provenance is known.

**Step 2. Model and server**

- Put the model at `~/.brain-models/embeddinggemma-2-Q8_0.gguf` and record its SHA-256. Leave the projector out until M7.
- Start the server on loopback only, on its own port, for example:

```bash
llama-server -m ~/.brain-models/embeddinggemma-2-Q8_0.gguf --embedding --host 127.0.0.1 --port 8089 -c 8192 -b 8192 -ub 8192 -ngl 99
```

- Confirm the flag names with `llama-server --help` on the installed build. Pooling is read from the file (mean).
- Add a `.claude/launch.json` entry or a `brain embeddings serve` command so the server starts with the Brain.

**Step 3. `brain/semantic.py`**

- Give `EmbeddingBackend.embed` a second argument, `kind`, with values `"document"` and `"query"`. `VectorIndex.update` and `PgEngine.semantic_index` pass `"document"`; `VectorIndex.search` and `PgEngine.vector_search` pass `"query"`. Existing backends ignore it, except that `FastEmbedBackend` should apply bge's query instruction.
- Add `LlamaServerBackend`:
  - `name = "llama-server"`, default model `embeddinggemma-2-Q8_0`, host from `BRAIN_LLAMA_HOST`, default `http://127.0.0.1:8089`.
  - `available()` calls `/health` with a short timeout and returns a message naming the start command when the server is down.
  - `embed()` posts to `/v1/embeddings` and returns the vectors in input order.
  - Prefixes: `task: search result | query: ` for queries; `title: {title} | text: ` for documents, with `none` when there is no title.
  - Dimension from `BRAIN_EMBED_DIM` (768 or 256): truncate, then let the existing `_unit` renormalise.
  - Cap each text at about 24,000 characters as a guard for the 8,192-token limit, and count how many were cut in the result.
  - The backend `id` includes model, dimension and a prompt version, for example `llama-server:embeddinggemma-2-Q8_0@256-p1`, so vector sets never mix.
- `collect_items` already builds heading and text; carry the heading as a separate `title` so the document prefix can use it.
- Register the backend in `BACKENDS`. Lower the batch size to 16 for this backend.

**Step 4. `brain/extras.py`**

- Add detection for the `llama-server` binary (`shutil.which`) and a not-installed message in the existing style: what is missing, the Homebrew command, "Nothing was downloaded".
- No change to the extras worker; this backend does not use the extras interpreter.

**Step 5. `brain/engine.py`**

- No schema change. `_vector_table` already creates one table per backend with the right width and an HNSW index; 768 and 256 are both within pgvector's index limit.

**Step 6. Tests**

- A fake HTTP server test for `LlamaServerBackend`: order, prefixes by kind, truncation, renormalised length, the down-server message.
- A test that two backend ids give two vector sets.

**Step 7. The A/B run**

- Build both vector sets on the benchmark store.
- Run arms A and C with `BRAIN_EMBEDDINGS=fastembed` (twice, for noise) and `BRAIN_EMBEDDINGS=llama-server` at 768 and 256, through the existing overnight runner.
- Record index time, median query time, retrieval hit rate and judged scores. Apply the rule above.

**Step 8. If the rule passes**

- Make `llama-server` the default backend for the real store and rebuild its vectors.
- Keep the bge-small vector set for one week as a rollback, then drop it.
- The decision-keeper records the outcome under D-061 and answers `qst-embedding-source`.
- At M7, add the projector and an image and audio path, and decide then whether image vectors need the reference implementation.

## Risks

- **A quantised third-party file.** Scores for 8-bit weights are not published. The A/B measures the file actually used.
- **A server that is down.** `hybrid_search` already falls back to full-text search and says so.
- **English regression.** Reported against the first EmbeddingGemma, not against bge-small; the A/B settles it.
- **llama.cpp version drift.** Pin the Homebrew version used for the test in the benchmark record.
- **Coupling to DigUp.** Avoided by the Brain keeping its own model copy and its own server.
- **Image vectors at M7.** llama.cpp's differ from the official ones; revisit then.

## What to record in the Brain

One line each. Nothing was recorded by this review.

- Decision (under D-061): adopt EmbeddingGemma 2 after an A/B test on the benchmark, with the rule above fixed in advance and ties going to EmbeddingGemma 2.
- Question for the user: approve `brew install llama.cpp` and a 310 MB model file for the Brain.
- Question: does any personal material arrive in a language other than English?
- Issue: queries and documents are embedded with the same call, so no model's query instruction is applied.
- Issue: bge-small embeds only the first 512 tokens of a passage.
- Roadmap candidate: `LlamaServerBackend` and the `kind` argument (M3).
- Roadmap candidate: multimodal embeddings with the projector (M7).
- Dependency candidates: llama.cpp (MIT); EmbeddingGemma 2 (Apache 2.0, Gemma Prohibited Use Policy).
- Risk: published embedding scores are on different benchmark versions and on full-precision weights.
- Research note: EmbeddingGemma 2 facts as read on 20 December 2026 (this file).

## Sources

- [google/embeddinggemma-2 on Hugging Face](https://huggingface.co/google/embeddinggemma-2)
- [EmbeddingGemma 2 model card](https://ai.google.dev/gemma/docs/embeddinggemma/model_card_2)
- [EmbeddingGemma 2: Unified and Efficient Multimodal Representations (arXiv 2610.37364)](https://arxiv.org/abs/2610.37364)
- [EmbeddingGemma 2: The Developer Guide](https://developers.googleblog.com/embeddinggemma-2-the-developer-guide/)
- [Google's announcement](https://blog.google/innovation-and-ai/technology/developers-tools/embeddinggemma-2/)
- [ANEEmbed (speed figures, M4)](https://github.com/junmo-kim/ANEEmbed)
- [gemma-embed-swift (llama.cpp parity and speed)](https://github.com/maralski/gemma-embed-swift)
- [fused-render pull request 1485 (llama.cpp build requirement)](https://github.com/fusedio/fused-render/pull/1485)
- [EmbeddingGemma (first model) paper, arXiv 2509.20354](https://arxiv.org/abs/2509.20354)

## Limits of this decision

- No embedding was computed. Every speed and quality figure is published or third-party.
- bge-small's figures are from memory of its model card and were not re-fetched.
- The licence and policy texts were not read; only the model page's statement of them.
- The release date is unclear across sources (6 October, 27 October and 17 November 2026 all appear); it does not affect the decision.
- Nothing under `~/.brain-benchmark/` was read, so the rule assumes the benchmark can report which passages an answer needed. If it cannot, use the judged score and source-document hit rate alone.
