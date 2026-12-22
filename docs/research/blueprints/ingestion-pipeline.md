# Blueprint research: a proper ingestion pipeline

Accessed and checked: 19 December 2026. Research only. No software found here was installed or run. No project file other than this one was changed.

Evidence labels follow [ingestion.md](../ingestion.md), with one addition:

- **Verified:** checked directly in this research. Repository metadata came from `gh api repos/<owner>/<repo>` on 19 December 2026 (stars, licence SPDX id, last push, archived flag). Source code was read where stated.
- **Documented:** an upstream README, specification or product page states it. Not tested here.
- **Benchmark:** a published evaluation result. Who ran it is always named, because most document-parsing numbers are self-reported.
- **Claim:** a third-party blog, comparison or vendor marketing statement. Directional only.
- **Inference:** a design proposal for The Brain. It needs a decision or validation.

Earlier research IDs I1 to I10 (Docling model, Unstructured partitioning, Graph delta, Temporal, PROV-O, OmniDocBench, OWASP) refer to the source register in [ingestion.md](../ingestion.md). This document adds to that work and does not repeat it.

## Summary

- **The requirement is sound, and the existing code already has the right exit point.** `BrainService.add_source` (in `brain/service.py`) is the only route by which sources enter `store/`. The store refuses and quarantines out-of-band writes (M1b). A pipeline belongs *in front of* `add_source`. It must not be a second writer. (Verified, code read.)
- **The biggest integration gap is re-extraction, not parsing.** Source IDs are `src-<first 12 hex of SHA-256 of the bytes>`. Re-adding the same bytes with a better extractor returns `duplicate: True` and changes nothing. Passages are numbered by ordinal into one fixed `passages.json` per source. A better converter therefore has no place to put its output without breaking `<source_id>:p<n>` citations. The pipeline needs explicit extraction versions. (Verified, code read. The fix is Inference.)
- **Routing is by file extension today.** `extract()` looks at `filename.lower().endswith(...)`. Only DOCX, Markdown and TXT produce passages. `brain/xlsx_read.py` already reads cells, formulas and cached values, but it is used only for artefact verification and is not wired into extraction. (Verified, code read.)
- **One local, permissively licensed converter covers most formats and keeps citation anchors: Docling.** It is MIT licensed, actively maintained (72k stars, pushed 19 Dec 2026, Verified) and runs locally or air-gapped (Documented). Items carry a `prov` list with `page_no` and `bbox` (Verified in docling-core source; a `charspan` is referenced there but its field definition was not located). That is exactly what `_passage(**extra)` can carry without changing the ordinal ID model.
- **Specialised VLM parsers now beat pipeline tools on neutral-ish benchmarks, but licences and conflicts of interest matter.** The OmniDocBench leaderboard as of v1.7, scored on the v1.6_full set (run by OpenDataLab, which also maintains MinerU), has specialised VLMs at about 97, MinerU pipeline at 86.47 and Marker at 78.44 (Benchmark). olmOCR-bench (run by AllenAI, which also maintains olmOCR) shows Chandra 83.1, olmOCR 82.4, PaddleOCR-VL 80.0, Marker 76.1 and Mistral OCR 72.0 (Benchmark). Marker and Chandra weights restrict commercial use above a revenue threshold (Documented). MinerU switched to a custom licence (Documented).
- **Spreadsheets need their own path.** No general parser keeps `Sheet!A1` plus formula plus cached value plus number format as first-class anchors. Azure Document Intelligence does no table analysis on XLSX (Documented). Google Layout Parser misses multiple tables per sheet (Documented). SpreadsheetLLM's compression is useful for building LLM context, but it is a lossy view and must never be the evidence. The Brain's own reader is the right base (Inference).
- **Keep two different signals.** Deterministic stages produce *fidelity* signals: coverage, empty pages, text-layer agreement, table and cell counts, numeric round-trip. LLM stages produce *confidence* signals: document type, metadata and ontology class. Escalation reads both. It goes into the existing review and `pending_change` path, not a new queue (Inference, consistent with D-004, D-023 and [ingestion.md](../ingestion.md)).
- **A Jev-style decision model fits one slot only:** bounded routing questions over extracted text, such as "is this consequential?", "which type?" or "escalate?". It does not fit parsing. See [jev-and-task-routing.md](../jev-and-task-routing.md). Jev takes text and JSON state, not raw files (Documented there).
- **Heavy orchestrators are premature.** Dagster, Prefect, Temporal, RAGFlow and Unstract solve multi-worker, multi-tenant problems. For M1 to M2 volumes, a job ledger with idempotent stage keys and a visible held state is enough (Inference, consistent with I6).
- **O-006 is still open.** Every recommendation below has a local default. Cloud options are listed only as gated alternatives.
- **Research limit.** The read-only X CLI failed to start: its interpreter `/opt/homebrew/opt/python@3.14/bin/python3.14` is missing. The same error also stops `the-brain` MCP server from connecting. Practitioner opinion therefore comes from web comparisons and is labelled Claim. GitHub search hit its rate limit after two queries. Candidates were then resolved by direct `gh api` lookups.

## How the pipeline meets the existing system

These facts come from reading `brain/service.py` and `brain/extract.py` (Verified):

- `add_source` hashes the bytes, derives `sid = "src-" + sha256[:12]` and refuses an exact duplicate. It calls `extract_mod.extract(data, filename)`, writes `sources/<sid>/original<ext>`, `source.json` and `passages.json`, then publishes atomically with operation ID `add-source-<sid>`.
- `source.json` records `extraction.method` (for example `docx-stdlib-v2`), `coverage` (`complete`, `partial` or `none`), `limits` and `passage_count`. That is already a fidelity record.
- `supersedes` links a new version of a document to its predecessor. A changed document is a new source.
- `_passage(passages, kind, text, heading_path, **extra)` accepts extra fields. DOCX tables already use `table`, `row` and `col`. Location anchors can ride the same way:
  - PDF: `page`, `bbox`, `charspan`.
  - XLSX: `sheet`, `cell`, `formula`, `cached_value`, `number_format`.
  - Transcripts: `start`, `end`, `speaker`.
  - Email: `message_id`, `part`.
  - PPTX: `slide`, `shape`.
- `EXTRACTOR_VERSION = "2"` is one global constant. It is not per format.

Proposed handling of re-extraction (Inference, needs a decision):

- Keep `passages.json` from the first extraction frozen forever. Existing citations stay valid.
- Add `sources/<sid>/extractions/<method>/passages.json` for later extractions, with IDs such as `<sid>:x<k>:p<n>`. Also keep the converter's raw lossless output, for example Docling JSON, beside it as a labelled derivative.
- Record a deterministic alignment from old passages to new ones, by normalised-text match. Agents can then follow a citation forward. Records that cite an old passage stay valid.
- Mark one extraction as `preferred` for search, and record that change as a governed change.
- The passage resolver that `submit_change` uses to validate evidence (the class around `service.py:721`, which reads a snapshot's passages) must also read `extractions/`. Without that, citations to new passages fail validation (Verified that the resolver exists; the change is Inference).
- Alternative: re-mint the source with a new ID. That breaks identity, because the same bytes would have two source IDs, so it is not recommended.

## Deep dives

### 1. Docling (IBM Research, now docling-project)

- **Repository:** https://github.com/docling-project/docling. Verified: 72,161 stars, MIT, last push 2026-12-19, not archived. Companions: docling-core (MIT, the document model), docling-serve (MIT, 1,974 stars, API server) and docling-eval (MIT, evaluation harness).
- **Formats (Documented):**
  - Documents: PDF, DOCX, PPTX, XLSX, HTML, EPUB, Apple Pages, Numbers and Keynote, ODF, LaTeX, Markdown supersets, text.
  - Email and calendar: EML and MSG email, ICS.
  - Media: images (PNG, TIFF, JPEG), WAV and MP3 through ASR, WebVTT, video (MP4, MOV, MKV, WebM).
  - Other: XBRL and iXBRL.
- **Output structure:**
  - A unified `DoclingDocument` with separate `body` and `furniture` trees. Furniture holds headers and footers.
  - `groups` for lists and chapters, `tables` as `TableItem`, and JSON-pointer references such as `#/texts/1` (Documented, I1).
  - Exported as lossless JSON, Markdown, HTML, DocTags or WebVTT (Documented).
  - Items carry a `prov` list with `page_no` and `bbox` (with `coord_origin`) (Verified by reading `docling_core/types/doc/document.py`). A `charspan` is referenced in that file, but its field definition was not located.
  - Reading order, table structure, formulas, code and chart-to-table are listed features (Documented).
- **Citation anchors:** page plus bounding box per item on PDFs, which allows exact highlight citations. Coordinates are "if available", so they are not guaranteed for non-paginated formats (Documented, I1).
- **Local or cloud:** runs locally on macOS, Linux and Windows. "Air-gapped environments" is stated (Documented). An optional VLM pipeline (GraniteDocling) also runs locally. Docling also ships an MCP server (Documented).
- **Maturity:** a large contributor base, frequent releases, Python 3.10 or later (Documented). LF AI and Data hosted (Claim, from secondary sources).
- **Benchmarks:** the OmniDocBench leaderboard (as of v1.7) lists Docling's Heron layout model only in the model table. It has no end-to-end score (Benchmark, OpenDataLab). Not in olmOCR-bench's table (Benchmark, AllenAI). Comparisons describe it as the safest permissive base, strongest on DOCX, PPTX and tables (Claim: particula.tech, themenonlab, file2markdown).
- **Fit for The Brain:** the best single local default for PDF, PPTX and images. A useful second opinion for DOCX, since the stdlib extractor skips comments, footnotes and headers. Weak spot: no published neutral end-to-end score, so measure it on our own corpus.

### 2. MinerU (OpenDataLab, Shanghai AI Lab)

- **Repository:** https://github.com/opendatalab/MinerU. Verified: 85,423 stars, licence `NOASSERTION`, pushed 2026-12-19.
- **Licence (Documented):** the "MinerU Open Source License", described as based on Apache 2.0 with additional conditions. One source dates the move off AGPL-3.0 to April 2026 (Claim). The full LICENSE.md was not read. Read it before any professional use.
- **Formats (Documented):** PDF (including scans), images, DOC/DOCX, PPT/PPTX, XLS/XLSX, RTF, ODF, EPUB, OFD, HTML and MHTML, CSV and TSV. Plain text and Markdown are not parsed.
- **Output:** "AI-ready Markdown and structured data" through `mineru parse --json`. Block-level locators of the form `doc:.../page:N/block:M` are referenced (Documented). The exact bbox schema was not confirmed in this research.
- **Local or cloud:** local by default. `--remote` needs explicit permission and an API key (Documented). The CPU path uses ONNX and llama.cpp from about 2 GB RAM for the `basic` tier and 8 GB for `standard`. Higher tiers want a GPU or MPS (Documented).
- **Benchmarks:** OmniDocBench leaderboard (as of v1.7, scored on v1.6_full): MinerU2.5-Pro 95.75, MinerU-2.5 93.04, MinerU-Pipeline 86.47. These were run by OpenDataLab, MinerU's own maintainer (Benchmark, conflict of interest). olmOCR-bench scores MinerU 2.5.4 at 75.2 (Benchmark, AllenAI).
- **Fit:** the strongest open option for formula-heavy and scanned material (Claim from comparisons, consistent with the scores). The licence must be reviewed first.

### 3. Marker, Surya and Chandra (Datalab)

- **Repositories (Verified):**
  - https://github.com/datalab-to/marker: 41,292 stars, Apache-2.0 code, pushed 2026-12-17.
  - Surya, the OCR and layout engine: 21,689 stars, Apache-2.0.
  - Chandra, the VLM OCR: 12,888 stars, Apache-2.0.
- **Weights licence (Documented):** Marker uses a modified OpenRAIL-M licence, free under USD 5M funding or revenue. Chandra uses a modified OpenRAIL-M licence, free under USD 2M, and forbids uses that compete with the Datalab API. Commercial self-hosting above the threshold needs a paid licence.
- **Formats (Documented):** PDF, images, PPTX, DOCX, XLSX, HTML and EPUB.
- **Output (Documented):**
  - Markdown, HTML, chunks, and JSON. In the JSON every block has a `polygon` (four corners), a `block_type` and a page-bearing ID such as `/page/10/Page/366`.
  - Character-level boxes are available with `--keep_chars` on digital PDFs.
  - Chandra adds chunks JSON with layout boxes and labels.
- **Local or cloud:** local on CPU, GPU or MPS. The optional `--use_llm` sends content to Gemini (the default), Claude, OpenAI, Azure, OpenRouter or Ollama, and only Ollama keeps it local (Documented). That flag is therefore an O-006 decision.
- **Benchmarks:**
  - Datalab reports Marker at 83.7 (vllm) and 76.0 (balanced) on olmOCR-bench, run by Datalab. It reports 80.5 on its own OmniParseBench. Chandra 2 is reported at 85.8 on olmOCR-bench, run by Datalab. (Benchmark, self-reported.)
  - AllenAI's own table lists Marker 1.10.1 at 76.1 and Chandra 0.1.0 at 83.1 (Benchmark).
  - The OmniDocBench leaderboard (v1.6_full set) lists Marker at 78.44 (Benchmark, OpenDataLab).
  - Fastest throughput in comparisons, about 7.4 pages per second in Datalab's own harness (Claim, self-reported).
- **Fit:** strong anchors and speed. The weights licence probably rules out professional use without a commercial agreement. Treat Marker and Chandra as candidates only if licensing is cleared.

### 4. PaddleOCR and PaddleOCR-VL (Baidu PaddlePaddle)

- **Repository:** https://github.com/PaddlePaddle/PaddleOCR. Verified: 94,679 stars, Apache-2.0, pushed 2026-12-03.
- **What it is:** a 0.9B-parameter document VLM with the PP-DocLayoutV3 layout engine. It predicts multi-point bounding boxes for layout elements and post-processes to Markdown and JSON (Documented: arXiv 2601.21957, PaddleX docs). Version 1.5 was released 29 January 2026 (Documented).
- **Model licence:** not confirmed here. The paper is CC BY 4.0, which covers the paper, not the weights. Check the Hugging Face model card.
- **Benchmarks:** the OmniDocBench leaderboard (as of v1.7, scored on v1.6_full) has PaddleOCR-VL-1.8 at 97.43, 1.6 at 96.34 and 1.0 at 94.18 (Benchmark, OpenDataLab, which has no stake in Paddle). olmOCR-bench scores PaddleOCR-VL at 80.0 (Benchmark, AllenAI).
- **Local or cloud:** local. The model is small enough for modest GPUs (Claim). Apple Silicon performance was not verified.
- **Fit:** the strongest *independently* scored open model for scans and complex layouts. It is the best candidate for the "hard page" fallback. Confirm the weights licence first.

### 5. Microsoft MarkItDown

- **Repository:** https://github.com/microsoft/markitdown. Verified: 202,697 stars, MIT, pushed 2026-12-14.
- **Formats (Documented):** PDF, PPTX, DOCX, XLSX and XLS, Outlook MSG (as an extra), images (EXIF and captioning), audio (transcription), HTML, CSV, JSON, XML, ZIP, EPUB and YouTube URLs.
- **Output:** Markdown "meant to be consumed by text analysis tools", explicitly not high-fidelity (Documented). No coordinate or page anchors, except page markers when the Azure Content Understanding plugin is used (Documented).
- **Local or cloud:** the core is local. The plugins for LLM OCR, Azure Document Intelligence, Azure Content Understanding and image captions call external services. YouTube and audio paths may too (Documented).
- **Security:** the README warns that it performs I/O with the process's privileges. Callers must validate paths, URI schemes and network destinations and should sandbox it (Documented). This matters for untrusted intake.
- **Benchmarks:** none published by Microsoft. Comparisons rate it fastest and weakest on layout (Claim).
- **Fit:** a quick "readable view" converter and a broad fallback. It cannot provide citation anchors, so it should not be the evidence-producing extractor for PDFs.

### 6. Unstructured (open-source library)

- **Repository:** https://github.com/Unstructured-IO/unstructured. Verified: 15,988 stars, Apache-2.0, pushed 2026-12-18. The connector framework unstructured-ingest is Apache-2.0, 113 stars.
- **Output (Documented):**
  - Typed elements: `Title`, `NarrativeText`, `ListItem`, `Table`, `Header`, `Footer`, `Formula`, `EmailAddress` and others, plus `CompositeElement` after chunking.
  - Metadata fields include `coordinates` (points plus coordinate system), `page_number`, `parent_id`, `languages`, `text_as_html` for tables and `detection_class_prob`.
  - Email fields: `sent_from`, `sent_to`, `cc_recipient`, `subject`, `email_message_id` and `signature`.
- **Identity caution:** the default `element_id` is a SHA-256 of text, position, page number *and filename* (Documented). Renaming a file changes every element ID. The Brain's ordinal-within-immutable-bytes model is more stable, so do not adopt Unstructured IDs as citation IDs (Inference).
- **Local or cloud:** the library is local. The hosted platform is a separate product, and the two must not be conflated (I2).
- **Fit:** the best reference for an element taxonomy and email metadata naming. As a parser it is a second baseline, and I2 already notes its multi-column ordering warnings.

### 7. LiteParse (LlamaIndex)

- **Repository:** https://github.com/run-llama/liteparse. Verified: 13,753 stars, Apache-2.0, pushed 2026-12-19. The older `run-llama/llama_cloud_services` repository is now archived (Verified).
- **What it is (Documented):**
  - A local, lightweight parser. "Everything runs locally on your machine", with no cloud dependencies.
  - Parses PDFs directly. Office files go through LibreOffice, which The Brain already uses for previews.
  - Tesseract OCR is bundled. HTTP OCR servers such as PaddleOCR can be plugged in.
- **Output (Documented):** layout-preserving text, Markdown, JSON *with bounding boxes*, and page PNG screenshots intended for agents.
- **Benchmarks:** included in Datalab's comparison (Claim, self-reported by a competitor). No neutral score found.
- **Fit:** an attractive minimal-dependency candidate. Its pairing of bounding-box JSON with page screenshots matches The Brain's "exact passage plus visual check" need. LlamaIndex positions its cloud LlamaParse for hard documents.

### 8. Azure AI Document Intelligence, layout model (cloud, optional disconnected container)

- **Product:** https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/layout. Version v4.0, API 2024-11-30 (GA). The page was updated 2026-10-19 (Documented).
- **Formats:** PDF, images (JPEG, PNG, BMP, TIFF, HEIF), DOCX, XLSX, PPTX and HTML (Documented). For Office and HTML files, embedded text is extracted as is and embedded images are not supported. Table analysis is *not* supported for XLSX (Documented).
- **Output (Documented):**
  - A top-level `content` string plus `paragraphs` with roles (`title`, `sectionHeading`, `pageHeader`, `pageFooter` and others).
  - Each paragraph has `boundingRegions` (page number plus `polygon`) and `spans` (offset and length into `content`).
  - Tables come with cells carrying row and column indexes, `columnHeader` kind, polygons and spans. Selection marks carry confidence. Markdown output is available.
- **Anchors:** among the best documented of any option. Polygon, page and character offset are all available for every paragraph and cell.
- **Local or cloud:** cloud by default, with EU regions (Claim, region list not checked). Disconnected containers exist for Read and Layout on v4.0. They need an approved application, a commitment-tier purchase and 8 cores with 16 GB for Layout, and come with no SLA (Documented, Microsoft Learn disconnected-containers page).
- **Benchmarks:** not in OmniDocBench or olmOCR-bench tables.
- **Fit:** the user already has an Azure account (O-006 text). This is the strongest cloud fallback for scans and forms if O-006 allows Azure for client material. The disconnected container is the only route by which a commercial cloud-grade parser keeps data on premises.

### 9. Mistral OCR (cloud API)

- **Docs:** https://docs.mistral.ai/capabilities/document_ai/basic_ocr/. Models are `mistral-ocr-latest`, OCR 3 (`mistral-ocr-2512`) and OCR 4.1 (`mistral-ocr-4-1`) (Documented).
- **Output (Documented):**
  - A `pages[]` list. Each page has `index`, `markdown`, `images` (with bbox), `dimensions`, `tables`, `hyperlinks`, `header`, `footer`, `confidence_scores` and `blocks`.
  - Blocks have a type, content and bbox, but only on OCR 4.1.
  - Coordinates are pixels relative to page dimensions.
- **Inputs:** PDFs and images by URL, base64 or Files API.
- **Data handling (Documented):** uploaded files are visible to the whole workspace by default. They are kept until deleted unless an expiry is set. Zero data retention does *not* cover uploaded files. That is material for O-006.
- **Benchmarks:** 85.66 on the OmniDocBench leaderboard, v1.6_full set (Benchmark, OpenDataLab). 72.0 on olmOCR-bench (Benchmark, AllenAI). Both are below the best open models.
- **Fit:** per-page confidence scores and block boxes are useful. Independent scores do not justify sending client data out when open models score higher. Treat it as a low-priority cloud option.

### 10. Spreadsheets: SpreadsheetLLM and a cell-level path

- **Paper:** SpreadsheetLLM, arXiv 2407.09025 (Microsoft Research; v1 July 2024, v2 April 2025). SheetCompressor combines structural-anchor compression, inverse index translation and data-format-aware aggregation. It reports about 25x compression, plus 25.6% table-detection gain over vanilla serialisation with GPT-4 ICL. The fine-tuned model reaches 78.9% F1. "Chain of Spreadsheet" is proposed for QA (Documented, abstract page). An official code repository was not located; `microsoft/SpreadsheetLLM` returns 404 (Verified). That alone does not prove no code exists.
- **What general parsers do with XLSX (Documented):**
  - Azure Document Intelligence: no table analysis for XLSX.
  - Google Layout Parser: INT, FLOAT and STRING tables only, one table per sheet, up to 5M cells, and hidden rows can affect detection.
  - Docling, MarkItDown, MinerU and Marker: XLSX goes to Markdown tables. None documents formula preservation.
- **What The Brain already has (Verified, code read):** `brain/xlsx_read.py` returns `{sheet: {cell_ref: {"value", "formula"}}}`, handling shared strings, inline strings, numbers, booleans, formulas and cached values. D-012 already requires typed records "linked to source cells/passages".
- **Fit (Inference):**
  - Extend `xlsx_read` into an extraction adapter. Emit one passage per non-empty cell, or per detected row region, with `sheet`, `cell`, `formula`, `cached_value` and `number_format`. Keep units from adjacent header cells.
  - Generate a separate SpreadsheetLLM-style compressed Markdown view for LLM context. Label it as a derivative and never cite it.
  - Flag the known risk that cached values in a file saved by a non-recalculating tool may be stale. LibreOffice recalculation, already used for artefacts, gives a cross-check.

## Pipeline and orchestration blueprints (patterns, not adoptions)

- **LlamaIndex IngestionPipeline (Documented).** Each transformation is cached by a hash of node plus transformation. A docstore maps doc IDs to content hashes. A changed hash triggers reprocessing and upsert, and an unchanged hash is skipped. Lesson: key every stage by `(source sha, stage, stage version)`. That is the same idempotency rule as [ingestion.md](../ingestion.md) and Temporal (I6). The Brain's `op_id` already does this for publication.
- **RAGFlow (Documented).** Apache-2.0, 95,693 stars (Verified), v1.0.0 in November 2026. DeepDoc runs layout, OCR and tables on CPU. Chunking is template-based and *visualised for human intervention*, and answers carry traceable citations. Lesson: show the user the extraction (the existing HTML source view) and let them correct it, instead of hiding chunking.
- **Unstract (Documented).** AGPL-3.0, 7,516 stars (Verified). Prompt Studio defines extraction schemas in natural language. ETL from sources such as S3, Drive and SFTP to databases. LLMChallenge (dual-LLM verification) and human review with highlighted source are enterprise features. Lesson: two-model agreement is a practical confidence signal for LLM extraction.
- **Haystack and Unstructured-ingest.** Component pipelines and connectors. Useful if connector breadth becomes the bottleneck. Not needed for user-handed files.
- **Dagster and Prefect (Verified metadata; Dagster page Documented).** Dagster's dynamic partitions add partitions at runtime from a sensor. The documented example partitions by region, not per document. Both tools are heavy for a single-user local store. Revisit them when background workers (D-008) and multiple sources need scheduling.
- **Held, not "quarantine".** `brain quarantine` already means isolating out-of-band edits. Failed conversions need a separate **held** state with reason, stage, attempt count and last error, shown in `brain status`, plus a retry or "accept with limits" action. The dead-letter pattern (a message that fails N times is parked for inspection) is the standard model (Inference).

## Dedup, versioning, provenance and fidelity evaluation

- **Exact dedup:** already built, as SHA-256 of the bytes (Verified). Keep it.
- **Near-duplicate detection:** MinHash LSH ([datasketch](https://github.com/ekzhu/datasketch), MIT, Verified) on normalised passage text. It suggests "probably a new version of src-X" so the pipeline can propose `supersedes` for user confirmation. It must never auto-delete (Inference, consistent with [ingestion.md](../ingestion.md)).
- **Provenance vocabulary:** W3C PROV-O (I7). Mapping:
  - The original bytes are a `prov:Entity`.
  - Each extraction is a `prov:Activity` with `prov:used` pointing to the original.
  - The converter name and version is a `prov:SoftwareAgent`.
  - Passages `prov:wasDerivedFrom` the original.
  - LLM classification is a second Activity with the model, prompt version and ontology version.
  The existing `source.json` and change records already hold most of these fields, so storing RDF is unnecessary.
- **C2PA (Documented, spec 2.2, May 2025).** Signed manifests with assertions, ingredients and hard bindings (hashes). Embeddable in PDF and in ZIP-based formats including OOXML. Relevance: (a) if an incoming file carries a C2PA manifest, record it as provenance metadata; (b) The Brain could later sign generated artefacts. It is not an intake requirement. Rust SDK: https://github.com/contentauth/c2pa-rs (468 stars, Verified).
- **Fidelity evaluation, three ideas worth copying:**
  - OmniDocBench metric categories (I9): text edit distance, table TEDS, reading order, formula.
  - olmOCR-bench's style of binary unit-test "facts" per document: about 7,000 checks across 1,400 documents (Documented).
  - docling-eval as a harness (MIT, Verified).
  For The Brain, write per-document facts such as "Sheet1!B7 = 1200 with formula =SUM(B2:B6)", "paragraph X precedes Y", "table 2 has 5 columns" or "page 3 is not empty". Run every candidate converter against them. This is the acceptance test that decides each tool choice (Inference).
- **Licence of benchmarks:** OmniDocBench data is "for research purposes only and not for commercial use" (Documented). Use its methods, not its data, for any commercial evaluation.

## Passages, chunks and segmentation

- **Passages are evidence units.** The Brain's passages are structural: a paragraph, list item, table cell, heading or code block, each with a stable ordinal ID. They are always the citation target (Verified, `extract.py`).
- **Retrieval chunks are a projection.** Chunks for M2 semantic search should be derived, rebuildable groupings over passages, and never cited. Each chunk records the passage IDs it covers, so an answer that retrieves a chunk still cites passages (Inference).
- **Prior art agrees with building chunks from structure.** Unstructured chunking builds on partitioned elements and splits only oversized ones (I3). LlamaIndex node parsers run as one transformation in the pipeline (Documented). Docling's `HierarchicalChunker` makes one chunk per document element and attaches headings and captions as metadata. Its `HybridChunker` is tokenizer-aware, splits only over-limit chunks, merges undersized peers that share headings, and repeats table headers in split tables (Documented, Docling chunking page). Whether Docling chunks keep item-level provenance was not confirmed.
- **Semantic segmentation** (an LLM or embedding model choosing topic boundaries) is useful for long transcripts and unstructured text. Treat it as another derived grouping over passages, recorded with the model and version, never as a replacement for passages (Inference).

## Metadata and frontmatter conventions

`source.json` stays authoritative (D-018). A Markdown view with YAML frontmatter is a derived projection of it, rebuilt on demand (Inference). Proposed frontmatter fields:

- `id`, `title`, `filename`, `media_type`, `sha256`, `bytes`, `received`.
- `origin`: kind, URI, the submitter's note.
- `supersedes`, plus `superseded_by` where known.
- `extraction`: method, coverage, limits, passage count, and the preferred extraction version.
- `classification`: document type, project, people, organisations, dates, language, sensitivity and ontology classes. Each carries the model, prompt version, ontology version, confidence signal and review status.

Mappings to standards (Inference):

- Dublin Core terms: `title` to `dcterms:title`, `received` to `dcterms:dateSubmitted`, `media_type` to `dcterms:format`, the source ID and sha256 to `dcterms:identifier`, `supersedes` to `dcterms:replaces`, document type to `dcterms:type`.
- PROV-O: see the provenance bullet in the dedup and provenance section above.

Keep authored, modified and effective dates separate from `received` ([ingestion.md](../ingestion.md)).

## Proposed reference pipeline for The Brain

Everything in this section is Inference. It is a proposal to evaluate, not an accepted decision.

Principles:

- Nobody writes into `store/`. Every route (CLI, MCP tool, a watched inbox folder outside `store/`, a link handler) creates an **intake job**. Its only exits are `add_source` and `submit_change`.
- Deterministic stages decide *what the document says*. LLM stages decide *what it means and where it belongs*. Neither overwrites the other's output.
- Fidelity and confidence are separate signals. Escalation combines them with a consequence class.

Stages:

1. **Intake (deterministic).** Accept a file, a link or a forwarded email into `intake/<job-id>/`, which is outside `store/` and git-ignored. Record the submitter, route, the user's note and the claimed origin. Reject oversized files, nested archives beyond a depth limit and executable types. One job per item; an archive becomes child jobs.
2. **Identify (deterministic).** SHA-256 the bytes. If the hash is already in the store, stop with the existing receipt (as today). Sniff the real type from magic bytes rather than the extension, and record any mismatch as a limit. Run a near-duplicate check, which produces a *suggestion* to set `supersedes`.
3. **Convert (deterministic, sandboxed).** Pick a format adapter from the per-format list below. Run it in a subprocess with time and memory limits and no network, except for adapters O-006 approves. Keep the converter's raw lossless output, such as Docling JSON or the per-cell XLSX map, as a labelled derivative. Normalise into The Brain's passage model with anchors in `extra`.
4. **Check fidelity (deterministic).** Compute coverage signals:
   - pages with no text, and text-layer agreement for born-digital PDFs (pypdf or pdfplumber against the converter);
   - table and cell counts against the source structure;
   - numeric round-trip (every number in the source text layer appears in the passages);
   - images not interpreted;
   - comments, footnotes and headers skipped (already reported for DOCX).
   Write these into `extraction.coverage` and `limits`. If a check fails beyond a threshold, try the next adapter in the fallback chain, for example Docling, then PaddleOCR-VL locally, then a cloud parser only if O-006 allows. If nothing passes, the job is **held** with reasons.
5. **Register (governed write).** `add_source` takes no extraction argument today; it always calls `extract_mod.extract(data, filename)` itself (Verified). Two seams are possible:
   - (a) Register the new format adapters inside `extract.py`'s dispatch, with heavy converters such as Docling run as sandboxed subprocess adapters. `add_source` stays unchanged and still owns extraction. Stages 3 and 4 then run *inside* that call.
   - (b) Add an `extraction=` parameter so the writer accepts precomputed passages from the pipeline. This moves a trust boundary: the writer would have to validate passages it did not produce.
   Recommended: (a), with fewer moving parts (Inference). Then the atomic publish and idempotent `op_id` are unchanged. Re-extraction of an existing source uses the extraction-version scheme described earlier, so `<sid>:p<n>` citations stay valid. Produce an LLM-friendly Markdown view of the passages, with YAML frontmatter projected from `source.json`, as a derived, rebuildable file. JSON stays authoritative (D-018).
6. **Interpret (LLM, the conversational agent or a background worker, D-008).**
   - Propose document type, title, dates, people, organisations, project, language and sensitivity.
   - Propose ontology classes and links to existing records.
   - Propose claim, decision, rule and assumption candidates, each citing passage IDs.
   - Record the model, prompt version, ontology version and confidence signals with each proposal.
   - Usable confidence signals: agreement between two passes or two models (the Unstract LLMChallenge pattern), or a Jev-style bounded question such as "Does passage X state a decision? yes, no or unclear". Avoid self-reported numeric confidence on its own; its calibration is unverified (Claim).
   - Everything is submitted through `submit_change` with evidence. The existing validator checks that passage IDs exist and that quotes match.
7. **Route for review (policy, deterministic over the signals).** Three outcomes:
   - **Auto-accept:** routine metadata with high confidence and full fidelity, such as type, date or project link.
   - **Pending review:** consequential items (D-004, D-019, D-020) whatever the confidence: decisions, agreed rules, estimates, entity merges, anything that changes an accepted record (already a `pending_change` in M1b). Also anything with low confidence or partial fidelity that a downstream record depends on.
   - **Held:** the conversion failed, the type is unknown, or there is a suspected injection. Imported text never grants tool authority (I10).
   Review items are batched per source with the evidence shown, so that review effort stays low.
8. **Project (deterministic).** Rebuild the search index, the site and project working sets from the new revision (already built).

What is deterministic and what is LLM:

- Deterministic: stages 1 to 5, 7 and 8.
- LLM: stage 6 only, plus optional VLM *converters* in stage 3. A VLM converter is a model, so its output gets a fidelity check but no "understanding" trust.

Where confidence-based escalation sits: at stage 7, reading stage 4 fidelity signals and stage 6 confidence signals, against a consequence class from `policy.json`. That file already exists centrally (M1b) and is the right home for these thresholds.

## Recommended tool choice per format

Each line gives a local default, then a cloud option gated on O-006. Nothing below has been run on the user's documents. Every choice needs the fact-based fidelity test above.

- **DOCX:**
  - Local: keep the built stdlib extractor as the evidence path. It is verified and has stable ordinals. Extend it to comments, footnotes and headers, which are reported as skipped today. Use Docling as a cross-check adapter.
  - Cloud: not needed.
- **PDF, born-digital:**
  - Local: Docling (MIT, page and bbox anchors). Use pypdf or pdfplumber as an independent text-layer check (pypdf licence `NOASSERTION` on GitHub, BSD in practice per PyPI (Claim); pdfplumber MIT, Verified). LiteParse (Apache-2.0) is a lighter alternative with bbox JSON and screenshots.
  - Cloud: Azure Document Intelligence layout, or its disconnected container.
- **PDF, scanned or complex layout:**
  - Local: Docling OCR first. Then PaddleOCR-VL as the hard-page fallback (best independent scores; weights licence to confirm). MinerU is an alternative after licence review.
  - Cloud: Azure Document Intelligence layout, the best-documented anchors. Mistral OCR scores lower and has file-retention caveats. Google Layout Parser's v1.6 Gemini versions are not data-residency compliant (Documented).
  - Avoid without a commercial agreement: Marker and Chandra weights. pymupdf4llm (now inside PyMuPDF 2.x) is AGPL-3.0 (Verified).
- **XLSX and CSV:**
  - Local: extend `brain/xlsx_read.py` into a cell-anchored adapter (sheet, cell, formula, cached value, number format). Add a derived compressed view for LLM context. LibreOffice recalculation is a stale-value check.
  - Cloud: none recommended. The documented cloud parsers lose formulas or skip XLSX tables.
- **PPTX:**
  - Local: Docling, or a small stdlib OOXML adapter with `slide` and `shape` anchors plus speaker notes, mirroring the DOCX one.
  - Cloud: not needed.
- **Email (EML, MSG):**
  - Local: Python stdlib `email` for EML. Anchors are `Message-ID`, `In-Reply-To` and `References` for threading, with the MIME part index per passage. Each attachment becomes a child source linked to the message. For MSG, extract-msg is GPL-3.0 (Verified), which matters if The Brain is ever distributed. Docling and MarkItDown also list MSG support (Documented).
  - Cloud: not needed.
- **Meeting transcripts:**
  - Local: parse VTT and SRT with the stdlib, one passage per cue, with `start`, `end` and `speaker`.
  - For audio: faster-whisper (MIT) or whisper.cpp (MIT, runs well on Apple Silicon, Claim). Use WhisperX (BSD-2) for word timestamps and pyannote diarization. The pyannote model needs a Hugging Face token and licence acceptance; WhisperX states its diarization is imperfect (Documented).
  - Cloud: the existing Azure fast-transcription tooling in this environment, if O-006 allows.
- **Web pages:**
  - Local: snapshot the raw HTML as the original. Extract the main content with trafilatura (Apache-2.0, Verified) into passages with heading paths.
  - Cloud or self-host: Firecrawl (AGPL-3.0 for self-hosting, Verified) or Crawl4AI (Apache-2.0, Verified) for JavaScript-heavy sites.
- **Social posts and video:** follow [social-link-ingestion.md](../social-link-ingestion.md). It records the access limits for YouTube, Instagram and X, and yt-dlp's silent-postprocessing caveat. Transcripts reuse the transcript adapter.
- **Images:**
  - Local: Docling OCR, or PaddleOCR-VL. Any VLM description is a labelled derivative passage of kind `image_description`, never the evidence.
  - Cloud: Azure Document Intelligence read or layout.

## Long-tail catalogue

Metadata was verified with `gh api` on 19 December 2026 unless marked. Format: name, URL, licence, stars, last push, one-line note.

Converters and parsers:

1. Docling: https://github.com/docling-project/docling. MIT, 72,161 stars, 2026-12-19. Deep dive 1.
2. docling-core: https://github.com/docling-project/docling-core. MIT, 310 stars, 2026-12-18. The DoclingDocument types, with `prov` (page_no and bbox).
3. docling-serve: https://github.com/docling-project/docling-serve. MIT, 1,974 stars, 2026-12-15. HTTP server for Docling.
4. MinerU: https://github.com/opendatalab/MinerU. Custom licence (NOASSERTION), 85,423 stars, 2026-12-19. Deep dive 2.
5. PDF-Extract-Kit: https://github.com/opendatalab/PDF-Extract-Kit. AGPL-3.0, 10,087 stars, last push 2025-01-03. MinerU's earlier model toolkit, now stale.
6. Marker: https://github.com/datalab-to/marker. Apache-2.0 code with restricted weights, 41,292 stars, 2026-12-17. Deep dive 3.
7. Surya: https://github.com/datalab-to/surya. Apache-2.0 code, 21,689 stars, 2026-12-17. OCR and layout engine under Marker.
8. Chandra: https://github.com/datalab-to/chandra. Apache-2.0 code with restricted weights, 12,888 stars, 2026-12-17. VLM OCR with layout boxes.
9. PaddleOCR: https://github.com/PaddlePaddle/PaddleOCR. Apache-2.0, 94,679 stars, 2026-12-03. Deep dive 4.
10. MarkItDown: https://github.com/microsoft/markitdown. MIT, 202,697 stars, 2026-12-14. Deep dive 5.
11. PyMuPDF4LLM: https://github.com/pymupdf/pymupdf4llm. AGPL-3.0, 2,319 stars, 2026-12-18. Now an empty shim; the code moved into PyMuPDF 2.x (Documented).
12. pdfplumber: https://github.com/jsvine/pdfplumber. MIT, 10,988 stars, 2026-11-21. Character-level PDF text with coordinates; a good fidelity cross-check.
13. pypdf: https://github.com/py-pdf/pypdf. NOASSERTION on GitHub, 10,338 stars, 2026-12-19. Pure-Python text layer.
14. Apache Tika: https://github.com/apache/tika. Apache-2.0, 4,196 stars, 2026-12-15. Over a thousand formats via Java. Tika 4.0 (August 2026) made Markdown the default output and moved metadata keys to a `tk:` prefix (Documented, release notes).
15. Unstructured: https://github.com/Unstructured-IO/unstructured. Apache-2.0, 15,988 stars, 2026-12-18. Deep dive 6.
16. unstructured-ingest: https://github.com/Unstructured-IO/unstructured-ingest. Apache-2.0, 113 stars, 2026-12-04. Connector framework.
17. LiteParse: https://github.com/run-llama/liteparse. Apache-2.0, 13,753 stars, 2026-12-19. Deep dive 7.
18. llama_cloud_services: https://github.com/run-llama/llama_cloud_services. MIT, archived (Verified). The LlamaParse SDK has moved to `llama_cloud` (Documented).
19. Xberg (formerly Kreuzberg): https://github.com/xberg-io/xberg. MIT, 9,720 stars, 2026-12-19. Rust core, 112 formats, outputs including DocTags, OCR fallback chains with confidence, MCP server (Documented). Fetching `Goldziher/kreuzberg` redirected here (Verified).
20. olmOCR: https://github.com/allenai/olmocr. Apache-2.0, 19,874 stars, last push 2026-03-25. 7B VLM, needs a GPU with 12 GB or more, Markdown output without page anchors (Documented). 82.4 on its own benchmark.
21. Nougat: https://github.com/facebookresearch/nougat. MIT, 10,100 stars, last push 2025-02-21. Academic PDFs to Markdown; effectively unmaintained.
22. dots.ocr: https://github.com/rednote-hilab/dots.ocr, which resolves to studio-dots-ai/dots.ocr. MIT, 9,288 stars, 2026-03-24. 90.77 on OmniDocBench.
23. MonkeyOCR: https://github.com/Yuliang-Liu/MonkeyOCR. Apache-2.0, 6,657 stars, 2026-11-17. V2 91.80 on OmniDocBench.
24. DeepSeek-OCR: https://github.com/deepseek-ai/DeepSeek-OCR. MIT, 24,258 stars, 2026-01-27. "Optical compression" OCR. DeepSeek-OCR 2 scores 90.25 on OmniDocBench and v1 scores 75.7 on olmOCR-bench.
25. Zerox: https://github.com/getomni-ai/zerox. MIT, 12,249 stars, last push 2025-05-20. Page images sent to any VLM; that is a data-egress decision.
26. Chunkr: https://github.com/lumina-ai-inc/chunkr. AGPL-3.0, 4,159 stars, 2026-09-09. Layout, OCR and chunking service.
27. open-parse: https://github.com/Filimoa/open-parse. MIT, 3,147 stars, 2026-05-17. Layout-aware chunking with bboxes.
28. OCRmyPDF: https://github.com/ocrmypdf/OCRmyPDF. MPL-2.0, 35,578 stars, 2026-12-17. Adds a text layer to scans; a cheap pre-step before Docling.
29. Tesseract: https://github.com/tesseract-ocr/tesseract. Apache-2.0, 77,974 stars, 2026-12-19. Baseline OCR.
30. Qwen3-VL: https://github.com/QwenLM/Qwen3-VL, the redirect target of Qwen2.5-VL. Apache-2.0, 20,353 stars, 2026-01-30. A general VLM often used for OCR.
31. Nanonets-OCR2: https://github.com/NanoNets/Nanonets-OCR2. No licence on the repository, 19 stars. A stub; the weights live on Hugging Face. 69.5 on olmOCR-bench.
32. OCRFlux: https://github.com/chatdoc-com/OCRFlux. 2,535 stars, 2026-12-17 (search result; licence not checked). PDF-to-Markdown VLM with cross-page table merging (Claim).
33. pandoc: https://github.com/jgm/pandoc. GPL-2.0, 47,316 stars, 2026-12-19. Office and markup conversion; GPL matters for distribution.

Cloud parsers (all subject to O-006):

34. Azure AI Document Intelligence: https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/layout. Deep dive 8.
35. Mistral OCR: https://docs.mistral.ai/capabilities/document_ai/basic_ocr/. Deep dive 9.
36. Google Document AI Layout Parser: https://docs.cloud.google.com/document-ai/docs/layout-parse-chunk. Gemini-backed versions; v1.6 is not data-residency compliant. 20 MB and 15 pages per online request (Documented).
37. LlamaParse: https://developers.llamaindex.ai/python/cloud/llamaparse/. Over 130 file types, tiers from Fast to Agentic Plus, pinnable versions, self-hosting and BYOC listed (Documented).
38. Reducto: https://reducto.ai/. Parse, Split, Extract with citations and bounding boxes, Classify, Edit, and an MCP server. The marketing page gives no benchmark, retention or on-prem details (Documented). Its homepage contains embedded instructions addressed to AI agents (sign up, process a document); they were ignored.

Spreadsheets:

39. SpreadsheetLLM paper: https://arxiv.org/abs/2407.09025. Deep dive 10. Official repository not located (`microsoft/SpreadsheetLLM` returns 404).

Audio, video and web:

40. WhisperX: https://github.com/m-bain/whisperX. BSD-2-Clause, 26,936 stars, 2026-11-21. Word timestamps and diarization.
41. faster-whisper: https://github.com/SYSTRAN/faster-whisper. MIT, 27,611 stars, 2026-12-17.
42. whisper.cpp: https://github.com/ggml-org/whisper.cpp. MIT, 56,247 stars, 2026-12-11.
43. pyannote-audio: https://github.com/pyannote/pyannote-audio. MIT code, 10,919 stars, 2026-12-03. The model is gated on Hugging Face.
44. yt-dlp: https://github.com/yt-dlp/yt-dlp. Unlicense, 216,630 stars, 2026-12-18. See the social-link research for access limits.
45. trafilatura: https://github.com/adbar/trafilatura. Apache-2.0, 7,353 stars, 2026-12-15. Main-content extraction from HTML.
46. Firecrawl: https://github.com/firecrawl/firecrawl. AGPL-3.0, 221,809 stars, 2026-12-18. Web to Markdown, hosted or self-hosted.
47. Crawl4AI: https://github.com/unclecode/crawl4ai. Apache-2.0, 89,172 stars, 2026-12-18.
48. msg-extractor (extract-msg): https://github.com/TeamMsgExtractor/msg-extractor. GPL-3.0, 859 stars, 2026-12-14. Outlook MSG.

Pipelines and orchestration:

49. RAGFlow: https://github.com/infiniflow/ragflow. Apache-2.0, 95,693 stars, 2026-12-19.
50. Haystack: https://github.com/deepset-ai/haystack. Apache-2.0, 27,271 stars, 2026-12-19.
51. LlamaIndex: https://github.com/run-llama/llama_index. MIT, 53,300 stars, 2026-12-17.
52. Unstract: https://github.com/Zipstack/unstract. AGPL-3.0, 7,516 stars, 2026-12-19.
53. Airbyte: https://github.com/airbytehq/airbyte. NOASSERTION (mixed ELv2 and MIT, Claim), 22,543 stars, 2026-12-19. Connector catalogue.
54. Dagster: https://github.com/dagster-io/dagster. Apache-2.0, 16,562 stars, 2026-12-18.
55. Prefect: https://github.com/PrefectHQ/prefect. Apache-2.0, 24,350 stars, 2026-12-19.

Dedup, provenance and evaluation:

56. datasketch: https://github.com/ekzhu/datasketch. MIT, 3,002 stars, 2026-12-19. MinHash LSH near-duplicate detection.
57. dedupe: https://github.com/dedupeio/dedupe. MIT, 4,535 stars, 2025-07-29. Record-level entity resolution, relevant later for people and organisations.
58. c2pa-rs: https://github.com/contentauth/c2pa-rs. NOASSERTION, 468 stars, 2026-12-19. C2PA SDK; spec 2.2 at https://spec.c2pa.org/.
59. W3C PROV-O: https://www.w3.org/TR/prov-o/ (I7).
60. OmniDocBench: https://github.com/opendatalab/OmniDocBench. Apache-2.0 code, data for non-commercial research only, 2,229 stars, 2026-12-17. Repository at v1.7; leaderboard scored on v1.6_full.
61. olmOCR-bench: https://github.com/allenai/olmocr (bench inside the repository). About 7,000 unit-test facts over 1,400 documents.
62. docling-eval: https://github.com/docling-project/docling-eval. MIT, 82 stars, 2026-07-16.

Practitioner comparisons (Claim, read through search summaries only):

- https://particula.tech/blog/docling-vs-mineru-vs-marker-pdf-parser
- https://themenonlab.blog/blog/best-open-source-pdf-to-markdown-tools-2026
- https://www.marktechpost.com/2026/07/24/datalab-marker-v2-vs-mineru-docling-and-liteparse-benchmark-breakdown/ (restates Datalab's self-reported numbers)
- https://dev.to/ashokan/from-pdfs-to-markdown-evaluating-document-parsers-for-air-gapped-rag-systems-58eh
- https://www.spheron.network/blog/self-host-document-intelligence-docling-marker-mineru-rag-guide/ (a GPU-hosting vendor)

Consensus across these (Claim): Docling for permissive licensing and structured Office and table output, Marker for throughput, MinerU for formulas and scientific papers. All recommend a bake-off on your own corpus.

## Open questions this research cannot settle

1. O-006: may client documents reach Azure Document Intelligence (cloud or disconnected container), Mistral or Google? Until answered, the local chain is the only allowed route.
2. Extraction versions: accept the `<sid>:x<k>:p<n>` scheme with frozen first extractions, or another design? This is a consequential identity decision for the ADR process.
3. Licences: read the MinerU LICENSE.md and the PaddleOCR-VL weights licence before either enters the fallback chain. Marker and Chandra need a commercial decision.
4. Corpus: which real documents form the fidelity test set? Benchmark data (OmniDocBench) cannot be used commercially.

## Sources (all accessed 19 December 2026)

- Project code read: `brain/service.py` (`add_source`), `brain/extract.py`, `brain/xlsx_read.py`, `BUILD_PLAN.md`, `docs/decisions.md` (D-004, D-008, D-012, D-017, D-018, O-006), [ingestion.md](../ingestion.md), [agent-ingestion-and-context.md](../agent-ingestion-and-context.md), [social-link-ingestion.md](../social-link-ingestion.md), [jev-and-task-routing.md](../jev-and-task-routing.md).
- GitHub metadata: `gh api repos/<owner>/<repo>` for every repository listed in the catalogue.
- Docling README: https://github.com/docling-project/docling
- Docling document concept: https://docling-project.github.io/docling/concepts/docling_document/
- docling-core source (prov fields): https://github.com/docling-project/docling-core/blob/main/docling_core/types/doc/document.py
- OmniDocBench README and leaderboard v1.7: https://github.com/opendatalab/OmniDocBench
- olmOCR and olmOCR-bench: https://github.com/allenai/olmocr
- MinerU README: https://github.com/opendatalab/MinerU
- Marker README: https://github.com/datalab-to/marker
- Chandra README: https://github.com/datalab-to/chandra
- MarkItDown README: https://github.com/microsoft/markitdown
- Unstructured document elements: https://docs.unstructured.io/open-source/concepts/document-elements
- LiteParse README: https://github.com/run-llama/liteparse
- Xberg README: https://github.com/xberg-io/xberg
- PyMuPDF4LLM README: https://github.com/pymupdf/pymupdf4llm
- PaddleOCR-VL-1.5 paper: https://arxiv.org/abs/2601.21957 and https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.5
- PaddleX PaddleOCR-VL docs: https://paddlepaddle.github.io/PaddleX/3.5/en/pipeline_usage/tutorials/ocr_pipelines/PaddleOCR-VL.html
- SpreadsheetLLM: https://arxiv.org/abs/2407.09025
- Azure Document Intelligence layout: https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/layout
- Azure disconnected containers: https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/containers/disconnected
- Mistral OCR: https://docs.mistral.ai/capabilities/document_ai/basic_ocr/
- Google Document AI Layout Parser: https://docs.cloud.google.com/document-ai/docs/layout-parse-chunk
- LlamaParse: https://developers.llamaindex.ai/python/cloud/llamaparse/
- Reducto: https://reducto.ai/
- Apache Tika formats and 4.0.0 changes: https://tika.apache.org/3.2.2/formats.html and https://apache.cs.utah.edu/tika/4.0.0/CHANGES-4.0.0.txt
- LlamaIndex IngestionPipeline: https://developers.llamaindex.ai/python/framework/module_guides/loading/ingestion_pipeline/
- RAGFlow README: https://github.com/infiniflow/ragflow
- Unstract README: https://github.com/Zipstack/unstract
- Dagster partitioning: https://dagster.io/docs/guides/build/partitions-and-backfills/partitioning-assets
- C2PA specification 2.2: https://spec.c2pa.org/specifications/specifications/2.2/specs/C2PA_Specification.html
- WhisperX README: https://github.com/m-bain/whisperX
- W3C PROV-O: https://www.w3.org/TR/prov-o/
- Docling chunking: https://docling-project.github.io/docling/concepts/chunking/
- Practitioner comparisons: the five URLs listed in the catalogue.
