# How it works

The mechanics, still in plain words. Each step says whether it works today. The letters refer to the characteristics in [the solution](the-solution.md).

## Six layers, one rule

Everything points back down to the original.

![Six layers, from bottom to top: source, passages, statements, records, concepts and views. Every layer points down to the numbered passages of the original.](images/six-layers.svg)

1. **Source.** The original, kept exactly as it arrived, with a fingerprint: a code computed from every byte. If a single letter changes, the code changes.
2. **Passages.** The original cut into numbered pieces, where the document itself breaks: headings, paragraphs, turns in a conversation.
3. **Statements.** Who said what, when, and what replaced it. *Built, but still a draft and not yet used for answers.*
4. **Records.** Decisions, risks, lessons and more, and how they connect.
5. **Concepts.** The vocabulary: kinds of things, terms, teams and topics. *Partly built.*
6. **Views.** What people read. *A simple website and an Obsidian export work today; the self-writing wiki is planned.*

The passages follow the document, not the vocabulary. So when the vocabulary is reorganised, every citation still works.

### The launch date, layer by layer

An illustration:

- **Source:** the team chat of 18 March, kept as it was.
- **Passage:** "fyi launch moves to June, vendor slipped".
- **Statement:** Anna, on 18 March, says the launch is June. This replaces "April" in the plan of 3 March.
- **Record:** a decision, "Launch in June". Reason: the supplier slipped. It cites the passage.
- **Concept:** the topic "client portal", which links this to the promise Sales made.
- **View:** the page Sam reads, with June at the top and April marked as replaced.

## A document's journey

1. **It arrives.** A file or a captured conversation comes in. *Works today; links and automatic feeds are planned.* (c)
2. **It is checked at the door.** In captured conversations, passwords and secrets are blanked out, and anything that does not belong is held for a person. *Works today.* (c)
3. **It is kept.** The original is stored untouched, with its fingerprint. A newer version replaces it, and both are kept. *Works today.* (a, b)
4. **It is locked, if sensitive.** A captured conversation gets its own lock, with the key kept outside the history. *Works today, on macOS.* (h)
5. **It is cut into numbered pieces.** *Works today.* (a)
6. **It is understood.** AI helpers draft decisions, risks, lessons and questions from it, each citing its pieces. *Works today.* (d)
7. **It passes the gatekeeper.** Drafts that break the rules are refused, for example an entry that cites a passage that does not exist. Whatever passes is saved in one step, with a record of who, when, what and why. *Works today.* (e)
8. **A person approves, where it matters.** Routine entries do not wait for anyone; commitments do. *Personal seals are built, but not switched on.* (f)
9. **It is found and used.** Search works by words and by meaning, and answers come with their context and their gaps. *Works today, from one AI assistant.* (a)

## What we chose on purpose

- **One writer.** People, tools and AI helpers can all propose, but only the gatekeeper writes.
- **Plain, open files are the truth.** Everything lives as readable files with a full history. Search indexes, websites and maps are rebuilt from them, so losing one loses no knowledge.
- **AI proposes, people commit.** No tool an AI can call is able to approve anything.
- **Missing is a valid answer.** If nobody recorded the reason, it says so.
- **Complexity must earn its place.** Each part is measured against a simpler version without it. If it does not help, it is a candidate for removal.

## Going deeper

**[Solution design and architecture](architecture.md)** describes the whole design in detail: components, data model, how changes and answers flow, trust, growth to an organisation, and the reasons behind each choice.

The rest are working documents, more technical and less polished.

- [Architecture options](architecture-options.md): what was considered, and why.
- [Knowledge contracts](knowledge-contracts.md): what each kind of entry must contain.
- [Statements](statements.md): who said what, and what replaced it.
- [Register framework](curation/register-framework.md): how the AI helpers keep it tidy.
- [Decision register](decisions.md): each choice, with its date.
- [Research](research/README.md): the systems this learns from.
