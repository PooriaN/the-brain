# Results so far

What The Brain has achieved, how the first full exam went, how fair it was, and what we learned. December 2026. For the short version, see the [front page](../README.md#where-it-stands).

## What we have achieved so far

- **A working core.** Every entry cites the exact words behind it, every change passes one gatekeeper, and the history survived crashes forced at each stage of a save. An automated suite of 248 tests covers it.
- **It is strong on tangled questions,** the kind that hurt organisations most. In the first full exam it beat plain files at two things: spotting where sources disagree (8.4 against 6.6 out of 10), and knowing what depends on what (8.1 against 5.8).
- **It is honest about disagreement.** When a conflict was never settled, it usually reported both sides (8.0 against 4.9). Plain files more often gave one figure as if it were agreed.
- **It is level on fully correct answers:** 85 of 100, against 84 and 83 for plain files.
- **We know why it lost points, and a first fix looks promising.** More on that below.

![Average score by type of question, The Brain against plain files. What depends on what: 8.1 against 5.8. Sources that disagree: 8.4 against 6.6. Simple look-ups: 10 each. What replaced what: 9.4 against 9.9. Why questions: 7.8 against 9.5. Changed assumptions: 5.6 against 10.](images/results-by-question-type.svg)

## The first exam, in full

On 20 December 2026 the same AI model answered 100 hidden questions about a made-up organisation: about 520 documents, too many to read at once. Two AI judges marked the answers without knowing which was which. Their average scores out of 10:

- **Plain files with a good search tool:** 8.61 and 8.95.
- **The Brain:** 8.12 and 8.38.
- **A comparable system, NVIDIA Auto Ontology:** 7.75 and 8.18 (provisional, because one preparation step failed).

So on average, plain files came out slightly ahead. We then took the result apart, and found that this exam could not settle the question.

**Plain files had it easy.**
- The made-up documents repeat the same labels word for word, and every file name carries its date. One search therefore shows the whole history in order.
- Real documents are messier. We expect the plain-files score to be close to the best that approach can do, though we have not tested that yet.

**The Brain was not at full strength.**
- Its entries were filled in by a simple script, not by the AI helpers that normally do that work. Only the ones taken from decision memos had a reason recorded.
- Its search results showed no dates, and its newer search engine ranked results worse than the simple one it replaced.

**The measuring needs work too.**
- The same system, run three times on the same 50 questions, moved by up to 0.6 points. That is about the size of the gap between The Brain and plain files.
- The first run did not record which steps the AI took, so our first explanation was partly wrong.

## Why it lost points, and what helps

The Brain lost most of its points for one reason: the right passage was not in the first search results, and the AI did not look further. We checked this on its two weakest question types, over repeated runs: when the passage was in the results, 89 of 91 answers scored 8 or more; when the AI never reached it, all 111 scored low.

So we tried a small change: show the date on each result, and add the newest matches. The Brain's score rose from 7.75 to 8.50 on one half of the questions (plain files: 8.75), and from 8.50 to 8.88 on the other half (plain files: 8.47). That is a prototype on 50 questions at a time, and within the noise, so it is a promising sign and not yet a win. It is not in the code yet.

**Next:** build that fix, repeat every run to measure the noise, use fresh questions, and aim the exam at the [example scenarios](../README.md#what-it-could-be-used-for). Plain files stay in every exam as the simple baseline, and a part that shows no benefit is a candidate for removal. See the [results](evaluation/benchmark/results-track3-2026-12-20.md) and the [method](evaluation/benchmark/README.md).
