# Intelligent ingestion from social links and video

Research checked 2026-09-29. Proposed capability, not an implemented connector. The user's latest request includes video and supersedes the earlier video exclusion. No supplied social URL was ingested, no account was browsed, no credentials were extracted, and no software was installed.

## The intended experience

The user should be able to share a YouTube, Instagram, or X link with ordinary language. The Brain should identify the content, determine available evidence, choose appropriate processing, connect useful material, and return a concise receipt. It should not require a detailed command naming transcription, OCR, entity extraction, ontology mapping, and article generation.

**Proposed default:** sharing material for the Brain authorizes routine organization and draft knowledge under the selected ingestion policy. It does not imply that every statement is true, that the user endorses it, or that every linked page and entire channel should be collected. Assess relevance, novelty, existing coverage, source quality, context, and cost. Ask a focused question only when uncertain intent, consequential interpretation, access, or an agreed processing limit materially changes the action.

Admission has three separate decisions: may this content be acquired through this route; is it worth retaining; and what epistemic status should its claims receive? An interesting speculative video can be useful without becoming accepted fact.

## YouTube: distinguish three capabilities

**Documented:** YouTube's caption-list endpoint returns track metadata, not caption text, and requires OAuth authorization. Caption download explicitly requires permission to edit the video. Therefore, the official Data API is not a universal transcript service for arbitrary public links. [Caption list](https://developers.google.com/youtube/v3/docs/captions/list), [caption download](https://developers.google.com/youtube/v3/docs/captions/download).

A separate documented route exists: the Gemini API accepts public YouTube URLs for video understanding. Its URL feature is marked Preview; private and unlisted videos are excluded. Static processing defaults to one frame per second, while supported models offer adaptive processing. Fast visual details can be missed. This is a candidate processing route, subject to provider policy and evaluation, not proof of faithful transcript extraction or original-byte preservation. [Google video understanding](https://ai.google.dev/gemini-api/docs/video-understanding).

Archiving video is another capability. YouTube API developer policies restrict downloading and storing audiovisual content without prior written approval. An API integration must evaluate this acquisition route rather than treating public playback as permission to archive everything. A creator-provided original, permitted download, or authorized upload may have a different acquisition basis that must be recorded. [YouTube developer policies](https://developers.google.com/youtube/terms/developer-policies).

The yt-dlp maintainer documentation describes media and subtitle extraction, but metadata availability depends on each extractor. It even documents an ignore-errors mode that can consider a download successful despite postprocessing failure. **Inference:** if evaluated for permitted content, wrap it with explicit artifact validation and version pinning. Tool availability does not settle access or retention rights. No cookie extraction, restriction bypass, or Instagram CLI use is proposed. [yt-dlp documentation](https://github.com/yt-dlp/yt-dlp).

## Instagram: a deliberately bounded capability

Meta's official Postman material describes APIs for professional accounts and distinguishes managed media from broader platform access; the Facebook-login route excludes consumer accounts. This does not establish a general download or transcription API for any Reel URL. [Meta's official Instagram collection](https://www.postman.com/meta/instagram/collection/6yqw8pt/instagram-api), [API documentation](https://www.postman.com/meta/instagram/documentation/6yqw8pt/instagram-api?entity=request-23987686-6fa9ed1d-3310-4844-ad25-f0001ab66f11).

**Evidence limitation:** the official Meta oEmbed and media-reference pages could not be fetched reliably in this research, returning rate-limit/fetch errors. Search surfaced descriptions of embed-only use and restrictions, but those were third-party copies and are not treated as verified policy. The [official oEmbed page](https://developers.facebook.com/docs/instagram-platform/oembed) must be checked before implementing that route. An embed's existence must not be presented as verified permission or technical ability to extract and persist its contents.

Respect the user's established Instagram access preference: use signed-in Arc for an explicitly requested inspection, without exporting its session credentials. This research did not open it. Private, unavailable, age-restricted, disabled-embed, or otherwise inaccessible content should produce an honest access result, not trigger attempts to evade the restriction.

Distinguish a post's written caption from timed speech captions. Reading the former does not mean the Reel was transcribed. If only text and a thumbnail are available, report that coverage. If permitted media cannot be obtained, retain the allowed link/reference and offer an authorized original-file or transcript handoff when useful. The goal remains minimal friction, not a promise that every platform permits complete capture.

## X: expand the right objects

X documents lookup by post ID, author and referenced-post expansions, and edit history. Its data dictionary includes `note_tweet` for long posts, `article`, and media variants. An implementation must request relevant fields and inspect returned coverage rather than assume basic `text` is complete. A quote-post and its quoted author are different sources; a conversation ID does not prove that a complete thread was retrieved. [Post lookup](https://docs.x.com/x-api/posts/lookup/introduction), [data dictionary](https://docs.x.com/x-api/fundamentals/data-dictionary).

The Articles endpoint introduction describes creating and publishing articles. It is not by itself evidence of universal article-body retrieval. Verify the actual lookup response and required access for a reading workflow. [Articles documentation](https://docs.x.com/x-api/articles/introduction).

The previously available read-only X CLI may be a useful adapter, but account access, long-text completeness, media handling, and current behavior require verification on representative links. No account-bound requests were needed for this research. A missing quote, removed post, or inaccessible media attachment should leave an explicit gap; surrounding replies are not a replacement original.

## Video evidence must remain multimodal

The following are **design proposals**, not claims that any selected parser already implements them.

Preserve separate evidence channels: title/description, timed transcript, displayed text, visual observations, and linked source documents. Record whether speech text came from creator captions, automatic captions, translation, or our transcription, including language and transformation version. Keep uncertain speaker labels until names are established. Uploader, speaker, quoted person, and displayed author must not collapse into one identity.

Inspect scene changes, slides, diagrams, demonstrations, and on-screen qualifications. OCR should retain timestamp and image region. A chart reading requires axes, units, legend, and relevant labels; a guessed number from a blurry frame stays uncertain. Preserve conflicts such as speech saying “fifteen” while a slide says “fifty,” instead of silently choosing one.

Use adaptive processing: establish duration and content structure, then inspect relevant segments and uncertain regions more deeply within a declared budget. Record viewed intervals, frame sampling, omitted sections, and audio coverage. A sampled visual pass cannot claim exhaustive visual review. Topic-level synthesis should preserve counterarguments and conditions, not only the most engaging quotation.

Citations should resolve to the platform item, captured revision, timestamp range, evidence channel, and retained artifact or locator. Distinguish exact quotation from paraphrase, visual inference, and generated synthesis. If no media copy is retained, say that playback depends on the external platform; do not advertise an immutable original archive.

## Capability contract and lifecycle

**Proposed states:** `received` means the link is recorded; `processing` means work continues; `complete_for_scope` means declared checks passed; `partial` means useful material exists with coverage gaps; `needs_access` means an authorized connection or supplied artifact is required; `unavailable` means content cannot currently be obtained; `review_required` means consequential ambiguity remains. Acquisition and semantic acceptance should have separate statuses.

Persist canonical platform ID, submitted URL, author evidence, publication and retrieval times, access scope, component hashes where available, processing versions, and exact limitations. Repeated links should reuse stable source identity while preserving changed revisions. Bound redirects, download size, duration, traversal, retries, and model spend. Retry transient failures with backoff; do not repeatedly retry a known access denial as if it were a network error.

Changed or removed sources require visibility and dependency checks. Retained permitted history, current availability, and deletion policy are separate facts. Recompute affected synthesis and permissions without erasing independently supported claims. Reports should be brief but precise, for example: “Text and speech captured; visual analysis incomplete.”

Acceptance testing should include a silent visual clip, slide/speech contradiction, multilingual speech, missing captions, long X text, quoted posts, partial threads, deleted media, duplicate links, and an interrupted job. Until these tests pass, link-only ingestion remains a product requirement with platform-specific feasibility limits.
