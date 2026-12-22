# Canonical knowledge and controlled artifact generation

29 September 2026. Research supporting the user's choice of agent-friendly authoritative knowledge with generated Excel, Word and PDF outputs. The control design below is proposed, not implemented. Four primary standards/documentation sources were checked.

## The contract should cover meaning, not just file edits

The desired behavior is concrete: an agent changes the requested canonical records, a controlled renderer regenerates their presentations, and validation rejects unrelated semantic changes. This is stronger than asking an LLM to rewrite a workbook carefully. It is not an unconditional guarantee for arbitrary files or unmodeled features. Confidence depends on explicit supported content, dependency rules and passing checks.

Use structured records for quantities, identities, formulas, decisions, conditions and references. Markdown can author narrative sections with stable section IDs. Each fact needs one authoritative location: a number embedded in prose should reference its structured value or be checked against it, rather than becoming a second independently editable truth. JSON and Markdown are representations, not substitutes for defined meaning, ownership or transactions.

[JSON Schema's object documentation](https://json-schema.org/understanding-json-schema/reference/object), **Properties**, **Required Properties** and **Additional Properties**, supplies structural validation mechanisms. These can constrain fields and reject unexpected additions. They cannot establish that an effort estimate is justified, that its scope matches the request or that its source is reliable.

## A typed change request

An illustrative request might change the person-day value of one identified activity in one phase. Its patch should specify the canonical record ID, base revision, permitted field, expected previous value, new value, unit and reason. Resolve IDs before constructing storage paths; array position and spreadsheet row number should not serve as identity.

[RFC 6902 JSON Patch](https://www.rfc-editor.org/rfc/rfc6902), **4.6 test** and **5 Error Handling**, supports precondition tests and precise update operations. The application must additionally enforce permission, current base revision and atomic persistence. Do not assume an arbitrary patch library rolls back partially applied in-memory mutations. Stage, validate and commit the whole approved change together.

The request also declares allowed derived effects. Changing effort can update phase totals, package totals and cost if established rate rules apply. These are intended consequences, not unrelated changes. A changed total may alter a chart or trigger an existing threshold warning. The impact report should enumerate that chain before publication. It must not infer an unstated rate or remove an exception simply to make totals agree.

## Deterministic renderers and stable templates

Render a specific canonical revision through pinned template and renderer versions. Store inputs, template identity, configuration, fonts and output checksums in an artifact manifest. Fix locale, rounding, ordering, date treatment and calculation rules. Define how volatile metadata is handled if byte reproducibility is required; semantic reproducibility and identical file bytes are different contracts.

The renderer should contain no unconstrained LLM rewrite stage. New prose is first proposed and accepted as canonical content, then rendered. Unchanged narrative sections, product names, exclusions and qualifications remain unchanged. A template update is a separate reviewable change, not a hidden side effect of editing one estimate.

[Microsoft's WordprocessingML structure documentation](https://learn.microsoft.com/en-us/office/open-xml/word/structure-of-a-wordprocessingml-document) describes a package containing document parts, with paragraphs, runs and text. This supports structured generation but also explains why whole-file binary differences poorly describe semantic changes. Headers, footers, notes and relationships require validation as well as main-body text.

For Excel, define whether formulas are executable workbook formulas, precomputed outputs or both. Preserve formula meaning and establish recalculation responsibility. [Microsoft's calculation-chain documentation](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/working-with-the-calculation-chain), **CalculationChain in SpreadsheetML**, explicitly says the chain records calculation order, not the formula-dependency tree. It cannot stand in for our dependency model or prove cached values are fresh.

## Validation before publishing a replacement

First compare canonical before/after records. The semantic diff must equal the requested patch plus enumerated derived consequences. Check protected fields, definitions, units, formula expressions, assumptions, approvals and citations. Any additional change fails the publication gate or becomes a separate proposal.

Then reopen the generated XLSX/DOCX and independently inspect the represented content against canonical expectations. Check mapped IDs, cells, formulas, values, section text, links, notes, warnings and required components. Where practical, compute expected totals independently of renderer code to avoid a shared implementation error passing both generation and verification. Explicitly report unsupported formulas, external links or unverified recalculation.

Finally render the output and inspect layout. For PDF, compare extracted text and quantitative content with the expected semantic content, then inspect pages for clipped text, missing rows, broken citations and misleading page breaks. Pixel comparisons complement semantic checks; they cannot establish that a formula, unit or hidden note is correct. Layout reflow can be acceptable while substantive wording changes are not.

Publish a new artifact revision only after these checks pass, retaining the previous valid output and its provenance. A failed render should not replace a usable artifact or silently roll canonical data back. Show that regeneration is pending or failed and which revision the available artifact represents.

## Imported evidence and edited outputs

An imported original remains versioned evidence even after its content is modeled canonically. Generated outputs are new artifacts derived from canonical records and templates, not overwritten historical sources. Every output should identify its generating revision and preserve passage/cell provenance where applicable.

If someone edits generated Word or Excel, ingest that file as a proposed external revision. Compare it against its known generation baseline, map supported differences to typed changes and review ambiguity. Unsupported edits remain visible. After acceptance, regenerate from the canonical model. Do not silently allow both the edited workbook and JSON to govern the same record.

The first proof should demonstrate a scoped value change, its expected totals, preservation of all unrelated meaning, concurrent base-revision rejection, a failed-generation gate and reconciliation of an externally edited artifact. That evidence can justify a bounded change guarantee for supported artifact classes.
