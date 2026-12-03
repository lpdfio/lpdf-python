from __future__ import annotations

from dataclasses import dataclass, fields as dc_fields


@dataclass(frozen=True, kw_only=True)
class DocumentMeta:
    """The metadata written into the PDF. ``lang`` is the language the document is written in, as a language tag
    such as ``"en-US"``. Every file carries it, tagged or not, and a value that is not a language tag is an error. A
    PDF/UA document needs it."""

    title: str | None = None
    author: str | None = None
    subject: str | None = None
    keywords: str | None = None
    creator: str | None = None
    lang: str | None = None

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in dc_fields(self) if getattr(self, f.name) is not None}
