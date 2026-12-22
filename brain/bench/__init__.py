"""Track 3 benchmark: does the Brain beat plain files at a scale where structure should matter?

Everything the benchmark generates (corpus, held-out questions, stores, runs, results)
lives under ~/.brain-benchmark/, outside this repository. The held-out questions are
encrypted at rest and only the runner decrypts them, in memory. See
docs/evaluation/benchmark/README.md.
"""

from pathlib import Path

HOME = Path.home() / ".brain-benchmark"
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
