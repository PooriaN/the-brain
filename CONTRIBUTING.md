# Contributing

Thank you for your interest. The Brain is a research prototype, so the most useful contributions are careful ones: a failing test, a reproduced benchmark, a design critique with evidence, or a focused fix.

## Before you start

- Open an issue first for anything larger than a small fix, so the design can be discussed before code is written.
- Read [docs/decisions.md](docs/decisions.md) and [CONTEXT.md](CONTEXT.md). Many choices that look odd have a recorded reason.

## Running the tests

```sh
python3 -m unittest discover -s tests
```

The suite takes about 25 minutes. A single module runs faster, for example `python3 -m unittest tests.test_m1a`. Tests that need optional software skip themselves when it is missing; say in your pull request which ones ran.

## Rules the code follows

- **One writer.** Every change to the store goes through the governed writer in `brain/service.py`. Do not add code that writes canonical files directly.
- **Evidence first.** A stored conclusion must cite the passages it rests on. Missing rationale stays marked missing; never invent it.
- **Agents propose, humans accept.** Nothing an agent can call may accept a record.
- **The core stays standard library only.** Optional packages run in a separate environment (see `brain/extras.py`).
- **No private material.** Never commit a knowledge store, real transcripts, keys or personal paths. Use synthetic fixtures, clearly labelled.
- **Writing style.** British English, plain sentences, and no em dashes.

## Licence of contributions

By submitting a contribution you agree that it is licensed under the Apache License 2.0, as stated in section 5 of the licence. Please add a `Signed-off-by` line to your commits (`git commit -s`) to certify the [Developer Certificate of Origin](https://developercertificate.org/).

Ported third-party code must keep its upstream notice and be listed in [NOTICE](NOTICE).
