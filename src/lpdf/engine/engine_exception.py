def engine_crashed(work: str) -> str:
    """The message of a call that crashes the engine, the same in every SDK of Lpdf: a stamp, a merge or a split names
    itself and asks for its PDFs, and any other call is a render, which asks for the document."""
    what, files = {"stamp": ("stamp", "the PDF"), "split": ("split", "the PDF"), "merge": ("merge", "the PDFs")}.get(
        work, ("render", "the document"))
    return (f"The engine crashed during the {what}. This is a bug in Lpdf, or the {what} ran out of memory before its "
            f"cap stopped it: please report it with {files} at https://github.com/lpdfio/lpdf/issues.")


class EngineException(Exception):
    """Raised when the engine refuses a document, a stamp, an invoice or the file of a merge or a split, saying what to
    change; a render, a stamp, a merge, a split or the reading of an invoice runs past its timeout or its memory cap;
    or the engine crashes."""
