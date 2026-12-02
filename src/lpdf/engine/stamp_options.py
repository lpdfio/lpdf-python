from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class StampOptions:
    """
    What a ``PdfEngine.stamp`` does beyond its defaults. Each is off by default.
    """

    # Stamp a file that is signed. The bytes its signature covers stay as they were, but Acrobat shows the signature as
    # invalid, since the stamp changes a page after signing. Without it, a signed file is an error.
    allow_signed: bool = False
