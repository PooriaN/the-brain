"""Persistent embedding worker for the CLI shim. Imports nothing from the Brain.

Runs under the extras interpreter (.venv-extras, see brain/extras.py) with `-I`. It
reads one JSON request per line on stdin and writes one JSON reply per line:

- {"cmd": "init", "model": name, "cache_dir": dir}  ->  {"ok": true, "dims": n}
- {"cmd": "embed", "texts": [...], "input_type": "query" | "passage"}  ->  {"ok": true, "vectors": [...]}

The model must already be in the cache: the parent sets HF_HUB_OFFLINE=1, so a
missing model fails instead of downloading. Texts are never logged.
"""

from __future__ import annotations

import json
import os
import sys


def main() -> None:
    out = os.fdopen(os.dup(sys.stdout.fileno()), "w")
    sys.stdout = sys.stderr  # library chatter must not corrupt the reply stream
    model = None
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
            if req.get("cmd") == "init":
                from fastembed import TextEmbedding

                model = TextEmbedding(model_name=req["model"], cache_dir=req.get("cache_dir"))
                reply = {"ok": True, "dims": len(next(iter(model.embed(["dimension probe"]))))}
            elif req.get("cmd") == "embed":
                if model is None:
                    raise RuntimeError("not initialised")
                texts = [str(t) for t in req.get("texts") or []]
                fn = model.query_embed if req.get("input_type") == "query" else model.passage_embed
                reply = {"ok": True, "vectors": [[float(x) for x in v] for v in fn(texts)] if texts else []}
            else:
                reply = {"ok": False, "error": "unknown command"}
        except Exception as exc:  # noqa: BLE001  (reported to the parent, never with the texts)
            reply = {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:300]}"}
        out.write(json.dumps(reply) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
