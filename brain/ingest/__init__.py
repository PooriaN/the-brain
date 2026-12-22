"""M3 ingestion: adapter registry, pipeline and versioned extractions.

- registry: detect a file's type, choose an adapter, extract passages and metadata.
- versions: re-extract a stored source with another adapter as a new extraction version
  of the same source, keeping every earlier passage ID resolvable.
"""

from .registry import adapters, detect, get, run  # noqa: F401
