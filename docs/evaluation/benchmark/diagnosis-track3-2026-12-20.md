# Why the Brain lost where it lost: first diagnosis of track3-2026-12-20

**Superseded in part by the root cause analysis of 22 December 2026 (not published yet).** The losing categories and the give-up behaviour were right. The cause was not the marker-only records or the gap wording: the evidence passage was simply not in the first search results.

21 December 2026. A first, quick diagnosis of the result in [results-track3-2026-12-20.md](results-track3-2026-12-20.md), made before the full root cause analysis (D-073). Aggregates only: no question, answer or key text appears here. The counts were computed in memory from the encrypted run details.

## What was measured

For each question category and arm: the mean Claude-judge score, the number of answers scoring below 6, the number of answers saying "not recorded", "missing", "unknown" or similar, and the mean number of turns.

## Findings

- **Changed assumptions** (18 questions):
  - the Brain arm scored 5.56;
  - 5 of its answers were low and 5 said "not recorded" or "unknown", after about 2.6 turns;
  - plain files scored 10.0 after about 4.2 turns, and never gave up.
- **Why-questions** (16 questions):
  - the Brain arm scored 7.81, with 4 low answers and 4 that said "missing";
  - plain files scored 9.48; they also said "missing" in 5 answers, but kept reading and still scored.
- **Conflicts and dependencies:** the Brain arm won clearly (8.44 against 6.64, and 8.05 against 5.83).

## Likely mechanism

- **The corpus:** assumption-log snapshots stop at week 60 (`LAST_LOG_WEEK` in `brain/bench/world.py`). Later assumption changes exist only in prose. Reasons for client requests and dependency changes sit in prose near the event.
- **The benchmark Brain** is curated only from explicit markers (`brain/bench/loader.py`), unlike the real Brain, which has the scribe. Its records therefore kept the old assumption values, and their rationale is marked missing.
- **The Brain arm's behaviour:** `brain_context` reported missing rationale. Together with the rule never to invent rationale, the arm answered "not recorded" instead of searching its source passages. In short, it treated "my records do not say" as "nobody knows".

## Status

- **A hypothesis, not a proven cause:** the full root cause analysis with Fable, including ablations, is a next step (D-073).
- **Fixes are known and paused by the user's choice:**
  - word gaps as "not in a record; check the source passages";
  - surface newer passages and statements that overtake a record;
  - use the statement layer.
- **The benchmark tests an assumed use case,** project-management questions over a synthetic corpus. It will be re-aimed at the agreed use cases (D-072), without benchmark maximising (D-075).
