from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class SplitOptions:
    """
    What a ``PdfEngine.split`` or ``PdfEngine.split_every`` does beyond its defaults. Each is off by default.
    """

    # Split a file that is signed. A signature covers the bytes of its own file, so it is lost in the pieces, and what
    # it looked like still prints. Without it, a signed file is an error that names the file.
    allow_signed: bool = False
    # Split a file whose owner password restricts printing or copying, which opens without a password. Without it, such
    # a file is an error that names the file.
    allow_restricted: bool = False
