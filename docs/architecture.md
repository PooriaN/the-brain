# Solution design and architecture

This is the design we have in mind, in detail: the whole system as it should become, and how much of it exists today. For the plain-language version, read [the solution](the-solution.md) and [how it works](how-it-works.md) first.

Status marks, as of December 2026:

- **Built:** in the code and tested, running for one person on one laptop.
- **Partly built:** some of it runs.
- **Designed:** the direction is agreed, but there is no code.
- **Planned:** on the roadmap, with the details still to be worked out.

**Contents**

1. [The design in short](#1-the-design-in-short)
2. [The whole system](#2-the-whole-system)
3. [The knowledge model](#3-the-knowledge-model)
4. [Getting knowledge in](#4-getting-knowledge-in)
5. [The gatekeeper](#5-the-gatekeeper-how-anything-changes)
6. [Keeping it current](#6-keeping-it-current-the-ai-helpers)
7. [Getting answers out](#7-getting-answers-out)
8. [Trust: approval, visibility and erasure](#8-trust-approval-visibility-and-erasure)
9. [Growing to an organisation](#9-growing-to-an-organisation)
10. [Numbers and the wiki](#10-numbers-and-the-wiki)
11. [Where it runs](#11-where-it-runs)
12. [Measuring and improving](#12-measuring-and-improving)
13. [The main design choices, and why](#13-the-main-design-choices-and-why)
14. [What is still open](#14-what-is-still-open)

## 1. The design in short

- **Evidence at the bottom.** Originals are kept byte for byte and cut into numbered passages. Everything else cites those passages.
- **Knowledge as typed, linked records.** A decision, a risk or an assumption is a small structured entry with its evidence, its reason, its scope and its links.
- **One gatekeeper.** Everything that changes knowledge goes through one governed writer, which checks it and saves it in one step with a full change record.
- **One truth, many views.** The canonical store is plain files with history. Search indexes, web pages, maps and the wiki are all rebuilt from it.
- **AI proposes, people commit.** AI helpers do the routine work. Commitments need a person, provably.
- **Complexity must earn its place.** Every part is compared with a simpler version without it.

## 2. The whole system

![The whole system from top to bottom: sources, intake, the gatekeeper, the canonical store, everything rebuilt from the store, AI helpers, and people and tools. Proposals and approvals from helpers, people and tools go back through the gatekeeper.](images/architecture.svg)

The shape to notice is that **everything that changes knowledge ends at the gatekeeper**. No AI helper, person or tool writes to the store directly.

## 3. The knowledge model

```mermaid
flowchart BT
  source["Source: the original bytes and their fingerprint"]
  passage["Passage: a numbered piece of one source"]
  statement["Statement: who said what, when"]
  record["Record: a decision, risk, assumption..."]
  concept["Concept: terms, spaces, subjects"]
  view["View: page, map, wiki, answer"]
  passage -- "is part of" --> source
  statement -- "quotes" --> passage
  record -- "cites" --> passage
  record -- "linked to" --> record
  record -- "uses" --> concept
  view -- "is built from" --> record
  view -- "links to" --> passage
```

### Sources and passages

*Built.*

- **A source is identified by its content.** Its name comes from a fingerprint (SHA-256) of its bytes, so the same file always gets the same name, and any change shows.
- **Passages follow the document's own structure:** headings, paragraphs, conversation turns, spreadsheet cells. They do not follow our vocabulary, so changing the vocabulary never breaks a citation.
- **A new version is a new source that replaces the old one.** Both are kept.
- **Reading a file better does not break anything.** If a better converter comes along, it adds a new extraction beside the old one. Every passage number ever issued still works.

### Records

*Built.* There are 19 kinds, in two groups.

- **Knowledge:** claim, argument, definition, assumption, requirement, estimate and rule.
- **Registers,** the lists that keep work on track: decision, question, risk, issue, dependency, lesson, roadmap item, component, conflict, convention, process and space.

Every record carries:

- **Evidence:** the passages it rests on, optionally with the exact quote.
- **Attribution:** whether the source says it, we inferred it, or someone is proposing it.
- **Rationale:** documented, reconstructed or missing. "Missing" is a valid value; an invented reason is not.
- **Scope and qualifications:** where it holds, and where it does not.
- **Status:** draft, needs review, accepted, rejected or superseded.
- **State,** for registers: where the thing itself stands, for example an open risk or an answered question.

The launch-date example as a record, simplified and with made-up names:

```json
{
  "id": "dec-launch-june",
  "kind": "decision",
  "statement": "The client portal launches in June.",
  "state": "accepted",
  "status": "draft",
  "attribution": "source_states",
  "rationale": { "status": "documented", "text": "The supplier slipped." },
  "scope": "Client portal, first release",
  "evidence": [{ "passage": "<team chat, 18 March>:p42",
                 "quote": "launch moves to June, vendor slipped" }],
  "relations": [{ "type": "supersedes", "target": "dec-launch-april" }]
}
```

Here `state` says that the team took the decision, and `status` says that nobody has reviewed this entry yet.

### Links

*Built.* Links are typed, so code can follow them. For example:

- **Reasoning:** supports, contradicts, depends on, assumes, qualifies.
- **Change over time:** supersedes, refines.
- **Steering:** mitigates a risk, resolves a question, blocks a roadmap item, implements a requirement.

This is what lets the system answer "what is affected if this changes?".

### Statements

*Partly built: the layer exists, but its output is draft and not yet used for answers.* A statement is one thing one speaker said in one source, with a verbatim quote. Who said it and when come from the source itself, never from an AI's guess. Statements can replace, contradict or restate each other. Whether this layer earns its cost is an open question; a simpler date-ordered view of a subject may do the job.

### Vocabulary

*Partly built.* Today the vocabulary is the fixed record kinds, a glossary of definitions and spaces. The plan is two layers: a **small fixed core** that every organisation shares, and **domain types learned from its own material**, such as "bid", "contract" or "supplier". A new type is adopted only if it improves answers.

## 4. Getting knowledge in

```mermaid
flowchart LR
  A["Item arrives"] --> B{"Guard"}
  B -- "secret found" --> C["Blank it out, and note it"]
  B -- "does not belong" --> H["Hold for a person"]
  B -- "fine" --> D["Label speakers"]
  C --> D
  D --> E["Seal, if sensitive"]
  E --> F["Cut into passages"]
  F --> G["Gatekeeper saves it as a source"]
  G --> I["AI helpers draft records from it"]
```

- **Conversations** with one AI assistant (Claude Code) are captured automatically when a session ends, and take the whole route above. *Built.*
- **Files** are added by hand. Markdown, text, Word, Excel and CSV work out of the box; PDF, PowerPoint and HTML need an optional converter. They do not yet pass the guard or get sealed automatically. *Built.*
- **Feeds** are registered once, with an account, a scope, a schedule and exclusions. New items then flow in by the same route. *Planned.*
- **Links, videos and social posts** are to be captured as far as each platform allows. *Planned.*

Two rules apply to all of them:

- **Speaker accuracy.** The person's own words, an assistant's reply and a report from another AI agent are labelled differently. A line someone merely quoted does not count as their own.
- **Honest coverage.** If part of an item could not be read, that is recorded with it. A partial capture must never pass for a complete one.

## 5. The gatekeeper: how anything changes

*Built.* This is the heart of the design. A client, whether a person, a tool or an AI helper, submits a **change**: a name for the change, the version of the store it was based on, a summary, and the operations.

```mermaid
sequenceDiagram
  participant C as Client or AI helper
  participant W as Gatekeeper
  participant S as Canonical store
  C->>S: Read at version 41
  C->>W: Submit a change, based on version 41
  W->>W: Is this version still current?
  W->>W: Are the fields complete? Do the passages and links exist?
  W->>W: Is each quote really in its passage?
  W->>W: May this actor do this?
  alt any check fails
    W-->>C: Refused, with the reasons
  else all checks pass
    W->>S: Save the content and change record as version 42
    W-->>C: Receipt
  end
```

What this guarantees:

- **All or nothing.** The content and its change record are saved in one atomic step. Readers see the whole old version or the whole new one. This has been tested by crashing it at each stage.
- **No silent overwrites.** A change based on an old version is refused, and has to be redone against the current one.
- **Safe to repeat.** Sending the same change twice has no further effect.
- **AI cannot accept.** An AI helper can only submit drafts or ask for review. If it changes something a person has accepted, the accepted version stays in force and the change waits beside it as a proposal.
- **"You decided this" needs your words.** A decision can only be attributed to the user if it cites something they actually said, or a source they supplied.
- **No side door.** If someone edits the stored files directly, the gatekeeper notices and stops writing until it is resolved.

What it does **not** guarantee is that a record is true. It checks structure, evidence and authority. Truth is the job of evidence, review and testing.

## 6. Keeping it current: the AI helpers

*Built, for one space: this project itself.*

The helpers are specialised AI sessions. Each has one job, for example turning conversations into entries, keeping the decisions, spotting risks, connecting entries, or auditing the others. They only write proposals. One publisher submits them to the gatekeeper.

The work has five layers:

1. **Framework:** which lists should exist, and why.
2. **Registers:** the lists themselves, each with its own fields and states.
3. **Capture:** noticing that "let's do it", "what if" or "next time" is worth an entry.
4. **Synthesis:** connecting entries, and finding conflicts, replacements, duplicates and gaps.
5. **Loop:** a weekly check-up, with a sample audit that measures the helpers' error rate.

People are asked **by consequence**, not by volume:

- **An observation,** such as a risk or a question, is recorded as a draft. Nobody is bothered.
- **A decision you stated** is recorded as yours, quoting your words.
- **A commitment** waits for a person, in a weekly summary. Examples are changing an accepted decision, accepting a risk, changing priorities or deleting something.

In the vision, every team space gets its own helpers. Models are chosen per job, according to how well they measurably do it.

## 7. Getting answers out

### Finding

*Built.* A search combines two rankings: one by words and one by meaning. The meaning side is optional: it needs a small model that runs locally, so text does not leave the machine for this. Without it, search is by words only. Results mix passages and records.

There are two interchangeable engines: a simple built-in one (SQLite) and a heavier one meant for scale (PostgreSQL with pgvector). Both are caches. Deleting them loses nothing.

### Understanding

*Built.* Finding a record is not enough to use it properly. A second step, called **context**, collects what you need to know around it:

- the definitions, assumptions and dependencies it rests on;
- whatever qualifies, contradicts or replaces it;
- the exact passages behind each;
- **the gaps:** a missing reason, no evidence, or something underneath that has since been rejected or replaced.

### Answering

*Partly built.* AI assistants connect through MCP, an open standard for giving assistants tools. They can search, read passages, get context, see what depends on something, and submit drafts. Today this has been used with Claude Code only.

A good answer has four parts: what holds now, what it replaced, why, and where each part comes from.

The first exam showed a real weakness here. When the right passage was missing from the first results, the assistant did not look further, and treated "my records do not say" as "nobody knows". Three changes are proposed:

- show the date on every result;
- show the newest matching passages beside the best matches;
- treat records as dated pointers to the sources, not as the final answer.

## 8. Trust: approval, visibility and erasure

### Approval

*Built, not yet switched on.*

- **A signature, not a click.** An approval is signed with the person's own passphrase-protected key. AI helpers have no key of their own that counts, and must never be given a person's.
- **It covers exact content.** The signature is bound to a fingerprint of what was approved. If the record or the words it cites change, the approval lapses. If a source gets a new version but the cited words are the same, it stays valid.
- **Rules per space.** Each space can require more than one approver, and nobody approves their own proposal.

*Planned:* approvals that cover the whole chain, so a change in anything the record depends on also makes the approval lapse and says why. An independent checker and a "red team" agent would keep trying to get around the rules. This has to be in place before other people start approving.

### Visibility

*Designed.* The one rule is that **nothing is more visible than the sources it was built from**.

```mermaid
flowchart LR
  L["Leadership minutes: leadership only"] --> S["Summary: why the price changed"]
  W["Product page: everyone"] --> S
  S --> R["Visible to leadership only"]
```

- Everything is private unless shared.
- A right is given on a space and applies to what is inside it: read, propose, approve or manage.
- Anything derived takes the strictest limits of its sources, and that includes search results, summaries and wiki pages.
- When someone loses access to a source, they lose access to what was built from it.

There are no permissions in the code yet. Today's version has a single user, and should not be used to share anything.

### Erasure

*Built, with limits.* A history that cannot be rewritten and the right to erase seem to exclude each other. The design solves this with one key per sensitive source:

- the source is stored encrypted, and its key is kept outside the history;
- destroying the key makes the content unreadable for good, while the history stays intact;
- the search caches are cleaned at the same time.

The limits: only sources sealed on arrival can be erased this way, and a quote already copied into a record survives. Keys are kept in the macOS Keychain, so sealing works only on a Mac for now.

## 9. Growing to an organisation

*Designed; only a single space exists today.* Two ideas carry the structure.

- **Spaces own knowledge, and nest.** The organisation, a department, a team, a bid. Each kind of space keeps the lists it needs: a sales team is not a software project.
- **Subjects connect spaces.** A client, a product, a person or a topic belongs to no single team, and links every space that touches it.

```mermaid
flowchart TB
  O["Organisation"] --> D1["Sales"]
  O --> D2["Delivery"]
  D1 --> T1["Bid: client portal"]
  D2 --> T2["Project: client portal"]
  T1 -.- C(("Subject: the client"))
  T2 -.- C
```

Knowledge then moves in two directions:

- **Up:** when the same lesson turns up in several teams, it becomes a candidate rule for the department.
- **Across:** what Sales promised a client reaches Delivery, through the client they share.

It moves by **links, not copies**, so a fact lives in one place and is seen wherever it matters. When two teams mean different things by the same word, both definitions are kept and the difference is shown.

## 10. Numbers and the wiki

*Planned.*

**Trusted numbers.** Spreadsheets first, and databases later, become sources like any other. A measure becomes a record with its definition, its calculation, the tables it uses and the decision behind it. Asked for a number, the system gives the value, the calculation and the reason. If Sales and Finance count "active customers" differently, that shows up as a visible conflict.

**A wiki that writes itself.** There is a readable page per topic, client, product and team, with every sentence cited. A page is rewritten when something it rests on changes. A section edited by a person is never overwritten. Good answers are saved back as pages, so the next person starts from them.

**Documents and estimates** are generated from the memory in the same way. The Word or Excel file is an output; the memory stays the truth.

## 11. Where it runs

**Today:** on one laptop. The store is a local Git repository, the assistant connects locally, and there is no cloud copy. *Built.*

**The target:** an always-on copy that people and assistants can reach from anywhere, with laptops that keep working offline.

```mermaid
flowchart LR
  subgraph Laptop
    LC["Local copy"]
    DR["Offline drafts"]
  end
  subgraph Hosted["Always-on copy"]
    GW["Front desk: who are you, what may you see?"]
    WR["Gatekeeper"]
    ST[("Canonical store")]
  end
  BK[("Independent backup")]
  AS["AI assistants, apps, control panel"] --> GW
  GW --> WR --> ST
  ST --> LC
  DR -- "checked on reconnect" --> WR
  ST --> BK
```

- **Only one copy holds the pen.** Exactly one writer has authority at any time, and it can be handed over. That avoids two versions of the truth.
- **Offline work becomes drafts.** They are checked when the laptop reconnects, and clashes go to a person.
- **A second copy is not a backup.** A backup has to survive a mistake that has already been copied everywhere.

The offline drafts and the handover exist in the code and are tested locally. The hosted copy, the front desk and the backup are *planned*.

**A control panel** *(planned)* would show and configure everything: feeds, held items, reviews, helpers, engines and, later, members. Its settings go through the gatekeeper like any other change.

## 12. Measuring and improving

*The exam is built; the improvement loop is planned.*

- **A blind exam.** The same AI model answers hidden questions with The Brain, with plain files, and with a comparable system. Two AI judges mark the answers without knowing which is which.
- **A permanent simple baseline.** Plain files stay in every exam.
- **Switching parts off.** Each part is removed in turn, to see what it is worth.
- **No training for the test.** Changes are tuned on one set of questions and reported on another. A change that helps the exam, but has no reason to help real use, is rejected.

What we know so far, from one exam and a follow-up analysis with a lot of noise:

- **Search by meaning** is the addition with the best evidence.
- **Typed links** clearly help with "what depends on what".
- **Records** have shown no clear overall gain on this exam, though they help with some kinds of question.
- **The heavier search engine** ranked results worse than the simple one, and has to match it before it can be trusted.
- **The gatekeeper, sealing and approvals** do not affect answer quality, and were never meant to. They exist for trust, and need their own tests.

The [results](evaluation/benchmark/results-track3-2026-12-20.md) and the [method](evaluation/benchmark/README.md) are published. The follow-up analysis is only summarised here for now.

## 13. The main design choices, and why

Each choice names the simpler alternative.

- **Typed records, rather than only documents.**
  - *Simpler:* keep the files and search them.
  - *Why:* to follow dependencies, see what replaced what, and know who may rely on what.
  - *Evidence:* mixed so far. This is the central bet, and it is still being tested.
- **One governed writer, rather than letting each tool write.**
  - *Simpler:* give the AI access to a folder.
  - *Why:* AI makes mistakes silently, and several writers overwrite each other.
  - *Cost:* it is slower, and loading many documents needs work.
- **Plain files with Git history, rather than a database as the truth.**
  - *Simpler:* this is the simpler option.
  - *Why:* it is readable, portable and tamper-evident, and nothing is locked in.
  - *Limit:* it has no access control per space, and may strain with many writers.
- **Passages that follow the document, rather than ideas picked out by AI.**
  - *Simpler:* cite whole documents.
  - *Why:* a reader can check a paragraph, not a hundred pages, and the citation survives a change of vocabulary.
- **Approval by consequence, rather than approving everything.**
  - *Simpler:* a person checks each entry.
  - *Why:* nobody has the time. Sampling measures the error rate instead.
- **Keep and mark, rather than overwrite.**
  - *Simpler:* store only the latest value.
  - *Why:* "what did we believe in April, and why did it change?" is often the real question.
- **Not tied to one AI vendor.**
  - *Simpler:* use one assistant's built-in memory.
  - *Why:* the knowledge should outlive the tool. Today it has only been used with one, so this still has to be proven.

The full history of choices, with dates, is in the [decision register](decisions.md).

## 14. What is still open

- **Does the structure earn its keep?** On which kinds of question, and at what size?
- **Storage for many teams.** Stay with Git, add a store for large files, or move to an event log in a database behind the same gatekeeper?
- **Where the always-on copy lives,** how fast it must be, and how much could be lost in a failure.
- **Which outside services may process which material.**
- **How a team's lists relate to those of the teams inside it.**
- **How far the vocabulary may change on its own** before a person must agree.
- **How much of a video or post to keep,** and for how long.

If you have solved one of these, or think we are asking the wrong question, please open an issue.
