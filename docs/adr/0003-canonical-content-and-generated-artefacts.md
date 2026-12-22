---
status: accepted
date: 2026-09-29
---

# Generate human artefacts from canonical agent-friendly content

The user chose agent-friendly structured and narrative representations as authority for Brain-authored work. Excel, Word and PDF are generated human-facing artefacts. This makes requested changes explicit and inspectable before rendering, instead of relying on a model to recreate a whole deliverable correctly.

The trade-off is maintaining schemas, templates, renderers and validation. That work is justified by the ability to verify exactly which semantic fields changed, preserve rationale, regenerate consistently and compare outputs. The selected representation may be JSON, Markdown or another suitable structured format; one universal format is not imposed on every document type.

Imported originals remain evidence and are preserved separately. A rendered preview is labelled as derived. Edits made to a generated artefact require deliberate import/reconciliation and must not create a silent second authority. Renderer correctness, formulas, cross-references, layout and allowed downstream changes need their own tests.
