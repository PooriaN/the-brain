# The Brain

**One trusted memory for work and learning, where every answer shows its source.**

The Brain captures what you read, watch, discuss and decide, and keeps it current and connected. It gives you and your AI assistants trustworthy answers and a head start on new work, each answer traceable to where it came from. It is built so it can grow into a team's, and then an organisation's, shared memory.

> **Vision and reality.** This page describes where The Brain is going: a memory for a whole organisation. Today it is a research prototype that runs for one person, on one laptop. Every part below says whether it is **built**, **designed** or **planned**.

## The problem: every organisation forgets

A project plan says the launch is in April. In March, Anna, the team lead, moves it to June in a chat message, because the supplier slipped. In May a status report copies "April" from the old plan.

![Three documents about one launch date: the plan says April, a chat message moves it to June, and a later status report still says April. Two of the three are wrong today.](docs/images/knowledge-rots.svg)

- **Sam**, who joined last week, reads the plan and tells a client April.
- **The AI assistant** is asked the same question. It answers "April", confidently, with no source.
- **Anna** is asked to explain, again, why it moved.

Search finds all three documents. It does not say which one is true now. And AI assistants, each with its own memory, repeat the stale answer faster.

**In one sentence:** organisations cannot reliably know what they decided, why, whether it still holds, and where it came from, and AI assistants make that worse, not better.

## The goal

> Anyone can find out what was decided, why, whether it still holds, and where it came from, in seconds and without extra work.

Any good solution to that has to:

- collect knowledge **without extra work**, and say what it missed;
- **show the source** of every answer;
- know **what is current**, and what it replaced;
- **keep the reasons**, and never invent a missing one;
- ask people **only about what matters**;
- leave **approval to people**, provably;
- help **produce work**, not just answers;
- let knowledge **flow between teams**, without leaking.

The full list, with the qualities, ground rules and facts we cannot change, is in [What any good solution must satisfy](docs/what-it-must-do.md).

## The idea in one picture

![Meetings, chat, documents, tasks, spreadsheets, videos and links flow through a careful front door and one gatekeeper into a connected memory, which AI helpers keep tidy. Answers come out to AI assistants, a wiki, maps, trusted numbers and a short list of things to approve.](docs/images/the-idea.svg)

Now ask again: "When is the launch?"

The Brain's answer should be: **June.** Anna moved it on 18 March, because the supplier slipped. This replaced the plan of 3 March. One status report still says April. Each part of that answer links to the exact words behind it.

## Seven promises

1. **Show the source.** Every answer points to the exact words it came from, and who said them. *Built.* It also tracks what replaced what, and where sources disagree. *Partly built.*
2. **Effortless, honest capture.** Conversations and documents flow in, and gaps are shown rather than hidden. *Partly built.* AI helpers turn them into decisions, risks and lessons, and keep those tidy. *Built.*
3. **One set of rules.** Every change, from any person, tool or AI, passes the same gatekeeper and is recorded. *Built.*
4. **People decide.** AI may propose, never approve. Approvals carry a personal seal. *Built, not yet switched on.* Nothing is more visible than the sources it was built from. *Designed.*
5. **Nothing hidden, yet erasable.** History cannot be quietly rewritten, yet sensitive material can still be erased. *Built, with known limits.*
6. **Fits the organisation.** Teams and topics are connected. *Designed.* It works in the tools people already use, and produces numbers, pages and documents from one memory. *Planned.*
7. **Proven, not promised.** It sits a blind exam against simpler approaches, and the results are published, good or bad. *Exam built, improvement loop planned.*

Each promise, with the problem it solves and what it is worth, is in [The solution in plain language](docs/the-solution.md). For the mechanics, read [How it works](docs/how-it-works.md). For the full design, with diagrams, components and the reasoning behind each choice, read [Solution design and architecture](docs/architecture.md).

## What it could be used for

Six example scenarios guide the design. All six are vision, and they are examples, not limits.

- **Winning a large bid.** What did we promise last time, what did it cost, and why did we lose the one before?
- **Delivering a large project.** When a rule changes, everything that depends on it is flagged.
- **Running a consulting engagement.** Every recommendation carries its evidence, and the next engagement starts from what this one learned.
- **Long-running client relationships.** Years of promises and decisions stay checkable, even when the people change.
- **Onboarding a new hire.** Sam finds the latest versions, the reasons behind them, and where things are.
- **Onboarding a new customer.** Everything sales promised reaches the people delivering it.

## Where it stands

December 2026.

- **Works today, for one person:** sources kept exactly as received, entries that cite them, the gatekeeper, a history that survives a crash mid-save, capture of working sessions, search by words and by meaning, and AI helpers that keep it tidy.
- **Not there yet:** teams and permissions, an always-on copy, automatic feeds, tested support for more than one AI assistant, trusted numbers and the self-writing wiki.

### Does it work better than plain files? Not yet.

In the first full exam, on 20 December 2026, the same AI model answered 100 hidden questions about a made-up organisation: about 520 documents, too many to read at once. It did so in three ways, and two AI judges marked the answers without knowing which was which.

- **Plain files with a good search tool:** 8.61 and 8.95 out of 10.
- **The Brain:** 8.12 and 8.38.
- **A comparable pipeline, NVIDIA Auto Ontology:** 7.75 and 8.18 (provisional, because one preparation step failed).

The Brain did better where sources disagree and where one thing depends on another. It did worse on changed assumptions and on "why" questions.

A follow-up analysis found the main cause: when the right passage was missing from the first search results, the assistant did not look further. In a small experiment, showing dates and the newest matches in the results closed most of the gap. That is encouraging, but differences this small are within the noise, and the change is not in the code yet.

So the claim that structure beats plain search is still **an assumption being tested**. Plain files stay in every exam as the simple baseline, and a part that shows no benefit is a candidate for removal. See the [results](docs/evaluation/benchmark/results-track3-2026-12-20.md) and the [method](docs/evaluation/benchmark/README.md).

## The road ahead

From one person, to one team, to an organisation. No dates are promised, and a step counts as done only when it is shown to work.

**Now:** agreeing what a good result looks like for each scenario, and aiming the exam at those. Then come automatic feeds and a control panel, meaning and trusted numbers, reviewed change, an always-on copy, and a first real team. See the [roadmap](ROADMAP.md).

## Tell us what you think

At this stage your view is worth more than code. Open an issue and tell us:

- Where does your team lose knowledge today?
- Which scenario matters most to you, and what would a good result look like?
- What would an answer have to show before you trusted it?
- How much should AI change on its own, before a person must look?
- What should the exam ask?

## About this repository

This is an open research project, not a product, and there is no hosted service. The code is here so the claims can be checked.

- **The story:** [what it must do](docs/what-it-must-do.md), [the solution](docs/the-solution.md), [how it works](docs/how-it-works.md), [solution design and architecture](docs/architecture.md), [roadmap](ROADMAP.md).
- **The thinking behind it:** the [decision register](docs/decisions.md), the [research](docs/research/README.md) and the [glossary](CONTEXT.md).
- **The prototype:** the code is in `brain/` and its tests in `tests/`. [Running the prototype](docs/running-the-prototype.md) is there for the curious; it is not yet meant for everyday use.

It is a cleaned copy of a private working repository. The author's own knowledge store, conversations, presentation and working logs are left out because they are personal. The hidden exam questions are left out to keep the exam honest. Some links in the older documents point to those files and will not open.

## Licence and thanks

Apache License 2.0; see [LICENSE](LICENSE). Third-party material is listed in [NOTICE](NOTICE). See also [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

With thanks to NVIDIA Auto Ontology, BEAM, Unity Catalog, PostgreSQL, pgvector, fastembed and Docling.
