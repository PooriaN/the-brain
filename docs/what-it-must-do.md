# What any good solution must satisfy

Before any solution: the goal, the needs, how good is good enough, the ground rules, and the facts nobody can change. If you disagree with something here, you will rightly disagree with the design, so this is the best place to push back.

**This is a draft.** Much of the core was built from research before its use cases were named, so parts of this list were written afterwards. It is now being checked against six example scenarios (see the [front page](../README.md#what-it-could-be-used-for)).

## The goal

Anyone can find out what was decided, why, whether it still holds, and where it came from, in seconds and without extra work.

## What is in, and what is out

**In:**
- knowledge of work and learning: what people read, watch, discuss and decide;
- decisions and their reasons, open questions, risks, lessons and plans;
- the sources: documents, conversations, spreadsheets and links;
- numbers, with their definitions.

**Out:**
- personal life;
- replacing the chat and document tools people already use;
- anything it is not connected to. It cannot see what it is not given.

## Needs: it must be able to...

- **N1 Collect without effort.** What we say and write is collected without me doing anything extra, and it tells me what it could not capture.
- **N2 Show the source.** Every answer shows me the exact words it came from, and who really said them.
- **N3 Know what is current.** I can tell what is true now, what it replaced, and where sources disagree. Withdrawn material is never served.
- **N4 Keep the reasons.** Decisions keep their reasons. If a reason is unknown it says so, and never guesses. A one-off example never quietly becomes a rule.
- **N5 Ask only what matters.** I am asked only about real commitments, not about every entry.
- **N6 Approve, provably.** Only people approve, and we can prove who approved what. AI may propose, never approve, and nobody approves their own proposal.
- **N7 Help produce work.** It helps produce documents, estimates and numbers built from what we know, not just answers.
- **N8 Work across teams.** Knowledge flows between teams through shared topics, and each person sees only what they may.

## Qualities: how good is good enough?

- **Q1 Can I check it?** Every claim is one click from its source.
- **Q2 Is it still true?** When the words an approval rests on change, the approval lapses and I am told.
- **Q3 Who can see it?** Nothing is more visible than the sources it was built from.
- **Q4 Who changed or approved what?** Every change records who, when, what and why.
- **Q5 What does it cost me in time?** Routine capture is automatic, and I review only commitments.
- **Q6 What if something breaks?** A crash in the middle of a save loses nothing. Independent backup is planned.
- **Q7 Can our vocabulary change?** Reorganising the categories never breaks a citation.
- **Q8 Does it admit what it does not know?** Gaps, guesses and failures are labelled as such.
- **Q9 How do we know it helps?** It is tested blind against simpler approaches, and its cost is measured.

No numeric targets are set yet. They will come from the first real use.

## Ground rules

- **R1** Your originals are never altered.
- **R2** One set of rules for every tool and every AI.
- **R3** Open, readable formats. Nothing locked in.
- **R4** Not tied to one AI vendor.
- **R5** People can withdraw material.

## Facts nobody can change

- AI makes mistakes, so it cannot be trusted blindly.
- People have very little time to review anything.
- Knowledge keeps changing, and old documents do not update themselves.
- Teams use the same words differently.
- A system cannot see conversations it is not connected to.

## What is still open

**The main assumption:** structure beats plain search once there is too much to read. The first exam points that way for some kinds of question, but could not settle it; see [Where it stands](../README.md#where-it-stands).

**Open questions:**
- Where should the always-on copy live?
- How should storage work for many teams?
- Which outside services may see which material?
- How fast must it be, and how quickly must it recover?
- How should team spaces relate to each other?

**Tensions to balance:**
- automation versus control;
- keeping everything versus erasing;
- one shared truth versus each team's own words.

Next: [the solution in plain language](the-solution.md).
