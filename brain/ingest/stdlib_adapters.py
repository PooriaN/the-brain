"""The M1 stdlib extractors (brain/extract.py) wrapped as default adapters.

Output is identical to extract.extract for the same file, so sources added before M3
and sources ingested through the registry agree.
"""

from __future__ import annotations

from .. import extract as ex
from .registry import Adapter, register


class _Stdlib(Adapter):
    version = ex.EXTRACTOR_VERSION

    def extract(self, data: bytes, filename: str, params: dict) -> dict:
        return self._fn(data)


class DocxStdlib(_Stdlib):
    name = "docx-stdlib"
    media_types = ("docx",)

    def _fn(self, data):
        return ex._docx(data)


class MarkdownStdlib(_Stdlib):
    name = "markdown-stdlib"
    media_types = ("markdown",)

    def _fn(self, data):
        return ex._markdown(data.decode("utf-8"))


class TextStdlib(_Stdlib):
    name = "text-stdlib"
    media_types = ("text",)

    def _fn(self, data):
        return ex._text(data.decode("utf-8"))


register(DocxStdlib())
register(MarkdownStdlib())
register(TextStdlib())
