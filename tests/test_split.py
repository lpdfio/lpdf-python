"""Split: an existing PDF cut into pieces, each a PDF made for printing, through the engine's ``split`` request."""

import re

import pytest

from lpdf import EngineException, PdfEngine, PdfSource, RenderOptions, SplitOptions

from .test_merge import _signed_pdf

# What the SDK puts before the engine's message in an EngineException.
_PREFIX = "lpdf render error: "


def _pdf(pages: int = 1, output: str = "", options: RenderOptions | None = None) -> bytes:
    """A PDF of ``pages`` pages, rendered by the engine, with an owner password and ``output`` when it has them."""
    sections = "".join(f"<section><layout><text>Page {i}</text></layout></section>" for i in range(1, pages + 1))
    return PdfEngine().render(f'<lpdf version="1"><document>{output}{sections}</document></lpdf>', options)


def _page_count(output: bytes) -> int:
    """How many pages a piece has: its page objects, which the split writes uncompressed."""
    return len(re.findall(r"/Type\s*/Page(?![s\w])", output.decode("latin-1")))


def _message(error: pytest.ExceptionInfo[EngineException]) -> str:
    """The engine's message of an error, as the engine wrote it."""
    return str(error.value).removeprefix(_PREFIX)


def test_returns_a_pdf_for_each_page_scope_in_order_with_the_pages_it_names() -> None:
    pieces = PdfEngine().split(PdfSource(name="five.pdf", pdf=_pdf(5)), ["1", "2-4", "5-last", "odd"])
    assert pieces[0].startswith(b"%PDF-")
    assert [_page_count(piece) for piece in pieces] == [1, 3, 1, 3]


def test_split_every_cuts_a_piece_for_each_so_many_pages_the_last_one_shorter() -> None:
    five = PdfSource(name="five.pdf", pdf=_pdf(5))
    engine = PdfEngine()
    assert [_page_count(piece) for piece in engine.split_every(five, 2)] == [2, 2, 1]
    assert [_page_count(piece) for piece in engine.split_every(five, 1)] == [1, 1, 1, 1, 1]


def test_a_page_the_pdf_does_not_have_is_an_error_that_names_the_file_and_the_piece() -> None:
    with pytest.raises(EngineException) as error:
        PdfEngine().split(PdfSource(name="contract.pdf", pdf=_pdf(5)), ["1-3", "4-9"])
    assert _message(error) == "contract.pdf: piece 2 (4-9): the PDF has no page 9: it has 5 pages"


def test_refuses_a_file_whose_owner_restricts_printing_unless_allow_restricted_is_set() -> None:
    limited = PdfSource(
        name="limited.pdf",
        pdf=_pdf(2, '<output encrypt="aes-256" allow="print"/>', RenderOptions(owner_password="owner")),
    )
    engine = PdfEngine()
    with pytest.raises(EngineException) as error:
        engine.split_every(limited, 1)
    assert _message(error) == (
        "limited.pdf: the owner restricts printing or copying: set the allow-restricted option to split it anyway"
    )
    pieces = engine.split_every(limited, 1, SplitOptions(allow_restricted=True))
    assert [_page_count(piece) for piece in pieces] == [1, 1]
    assert all(b"/Encrypt" not in piece for piece in pieces)


def test_refuses_a_signed_file_unless_allow_signed_is_set() -> None:
    signed = PdfSource(name="signed.pdf", pdf=_signed_pdf())
    engine = PdfEngine()
    with pytest.raises(EngineException) as error:
        engine.split(signed, ["1"])
    assert _message(error).startswith("signed.pdf: the file is signed")
    assert _message(error).endswith("set the allow-signed option to split it without the signature")
    assert [_page_count(piece) for piece in engine.split(signed, ["1"], SplitOptions(allow_signed=True))] == [1]


@pytest.mark.parametrize("pages", [0, -1, 1.5])
def test_a_count_of_pages_that_is_not_whole_and_1_or_more_is_an_error_that_names_the_file(pages: float) -> None:
    with pytest.raises(EngineException) as error:
        PdfEngine().split_every(PdfSource(name="one.pdf", pdf=_pdf()), pages)  # type: ignore[arg-type]  # 1.5 is the test
    assert _message(error) == f"one.pdf: a piece holds a whole number of pages, 1 or more, not {pages}"


def test_no_pieces_is_an_error() -> None:
    with pytest.raises(EngineException) as error:
        PdfEngine().split(PdfSource(name="one.pdf", pdf=_pdf()), [])
    assert _message(error) == "one.pdf: no pieces were given: give split at least one page scope"


def test_a_source_that_is_not_a_name_and_bytes_or_pieces_that_are_one_string_are_a_type_error() -> None:
    engine = PdfEngine()
    with pytest.raises(TypeError, match=r"the source \(a\.pdf\): pdf must be the PDF's bytes"):
        engine.split(PdfSource(name="a.pdf", pdf="bytes"), ["1"])  # type: ignore[arg-type]  # the wrong type is the test
    with pytest.raises(TypeError, match="the source: must be a PdfSource with a name"):
        engine.split_every({"name": "a.pdf", "pdf": _pdf()}, 1)  # type: ignore[arg-type]  # the wrong type is the test
    with pytest.raises(TypeError, match="pieces must be a list of page scopes"):
        engine.split(PdfSource(name="a.pdf", pdf=_pdf()), "1-2")
