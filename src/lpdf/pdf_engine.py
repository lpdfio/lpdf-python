from __future__ import annotations

import base64
import contextlib
import json
import secrets
import time
import xml.etree.ElementTree as ElementTree
from collections.abc import Sequence
from pathlib import Path

from .engine.engine_exception import EngineException
from .engine.engine_options import EngineOptions
from .engine.merge_options import MergeOptions
from .engine.pdf_source import PdfSource
from .engine.render_options import RenderOptions
from .engine.split_options import SplitOptions
from .engine.stamp_attr import StampAttr
from .engine.stamp_options import StampOptions
from .engine.wasm_runner import WasmRunner
from .kit.document import PdfDocument


def _tree_asset_srcs(attrs: dict, kind: str) -> dict[str, str]:
    """The ``ref or name -> src`` pairs of the fonts, images or color profiles a document tree declares in ``assets``."""
    declared = (attrs.get("assets") or {}).get(kind) or []
    return {item.get("ref") or item["name"]: item["src"] for item in declared if item.get("src")}


_ENTROPY_BYTES = 32


def _source_json(source: PdfSource, which: str) -> dict[str, str]:
    """``source`` as a request carries it: its name and its bytes as base64. ``which`` is the source as an error
    names it, such as ``source 2`` or ``the source``.

    :raises TypeError: when it is not a ``PdfSource`` with a name and the PDF's bytes.
    """
    if not isinstance(source, PdfSource) or not isinstance(source.name, str):
        raise TypeError(f"{which}: must be a PdfSource with a name, a string, and the PDF's bytes in pdf")
    if not isinstance(source.pdf, (bytes, bytearray, memoryview)):
        raise TypeError(f"{which} ({source.name}): pdf must be the PDF's bytes")
    return {"name": source.name, "pdf": base64.b64encode(source.pdf).decode()}


def _encryption_payload(options: RenderOptions | None) -> dict:
    """The passwords and ``skip_encryption`` of a render request, as given. With a password, AES-256 needs random
    bytes, which the engine does not make: they come from the operating system's secure generator, fresh for each
    render."""
    if options is None:
        return {}
    payload: dict = {}
    if options.user_password is not None:
        payload["user_password"] = options.user_password
    if options.owner_password is not None:
        payload["owner_password"] = options.owner_password
    if payload:
        payload["entropy"] = base64.b64encode(secrets.token_bytes(_ENTROPY_BYTES)).decode()
    if options.skip_encryption:
        payload["skip_encryption"] = True
    return payload


def _load_declared(srcs: dict[str, str], loaded: dict[str, bytes]) -> None:
    """Read each declared file that is not already loaded on the engine; one that cannot be read is skipped."""
    for key, src in srcs.items():
        if key not in loaded:
            with contextlib.suppress(OSError):
                loaded[key] = Path(src).read_bytes()


def _parse_xml(xml: str) -> ElementTree.Element | None:
    """An XML document read with an XML parser, as the engine reads it, for the ``src`` of the files it names:
    entities decoded, and what is in a comment or CDATA left out. XML that doesn't parse is ``None`` and names no file
    here; the engine says what is wrong with it."""
    try:
        return ElementTree.fromstring(xml)
    except ElementTree.ParseError:
        return None


def _xml_srcs(root: ElementTree.Element | None, path: str) -> dict[str, str]:
    """The ``ref or name -> src`` pairs of the elements ``path`` finds in a document: ``.//assets/font``,
    ``.//assets/image``, ``.//assets/profile`` or ``.//attachments/file``."""
    srcs = {}
    for element in root.iterfind(path) if root is not None else []:
        key = element.get("ref") or element.get("name")
        src = element.get("src")
        if key and src:
            srcs[key] = src
    return srcs


def _tree_file_srcs(attrs: dict) -> dict[str, str]:
    """The ``ref or name -> src`` pairs of the files a document tree carries in ``attachments``."""
    return {item.get("ref") or item["name"]: item["src"] for item in attrs.get("attachments") or [] if item.get("src")}


def _load_files(srcs: dict[str, str], loaded: dict[str, bytes]) -> None:
    """Read each file the document carries that is not already loaded on the engine. A ``src`` that cannot be read
    is an error that names the file, rather than the engine's "no bytes"."""
    for key, src in srcs.items():
        if key in loaded:
            continue
        try:
            loaded[key] = Path(src).read_bytes()
        except OSError as e:
            raise EngineException(f"file '{key}' of <attachments>: cannot read its src '{src}': {e.strerror or e}") from e


def _load_profiles(srcs: dict[str, str], loaded: dict[str, bytes]) -> None:
    """Read each color profile the document declares that is not already loaded on the engine. A ``src`` that cannot
    be read is an error that names the profile, as for a file the document carries."""
    for key, src in srcs.items():
        if key in loaded:
            continue
        try:
            loaded[key] = Path(src).read_bytes()
        except OSError as e:
            raise EngineException(f"profile '{key}' of <assets>: cannot read its src '{src}': {e.strerror or e}") from e


def _xml_markdown_styles_srcs(root: ElementTree.Element | None) -> list[str]:
    """The ``src`` of the ``<markdown-styles>`` of each ``<markdown>`` of a document."""
    if root is None:
        return []
    return [src for styles in root.iterfind(".//markdown/markdown-styles") if (src := styles.get("src"))]


def _tree_markdown_styles_srcs(document: dict) -> list[str]:
    """The ``src`` of each ``markdown-styles`` in the markdown of any section of a document tree."""
    srcs = []
    for section in document.get("nodes") or []:
        for child in section.get("nodes") or []:
            if child.get("type") != "markdown":
                continue
            for part in child.get("nodes") or []:
                src = (part.get("attrs") or {}).get("src")
                if part.get("type") == "markdown-styles" and src:
                    srcs.append(src)
    return srcs


def default_wasm_binary() -> str:
    """The path of the WASI binary the SDK ships."""
    return str(Path(__file__).resolve().parent.parent / "resources" / "lpdf-wasi.wasm")


class PdfEngine:
    def __init__(self, options: EngineOptions | None = None):
        self._license_key: str = ""
        self._options = options or EngineOptions()
        self._fonts: dict[str, bytes] = {}
        self._images: dict[str, bytes] = {}
        self._files: dict[str, bytes] = {}
        self._profiles: dict[str, bytes] = {}
        self._markdown_styles: dict[str, str] = {}

    def set_license_key(self, key: str) -> PdfEngine:
        self._license_key = key
        return self

    def check_license_key(self, key: str | None = None) -> dict:
        """Ask the engine what a license key is.

        Returns the engine's report: ``status`` always — one of ``licensed``, ``no_key``,
        ``expired``, ``released_after_term``, ``version_mismatch``, ``wrong_product``,
        ``unknown_key``, ``bad_signature`` or ``malformed`` — plus ``product``, ``tier``,
        ``license`` and ``key`` once the signature verified. A Community key adds ``expires``,
        when it stops validating; a paid key adds ``covers``, the end of its term: it works on
        every build of the engine released by then, and reads ``released_after_term`` on a
        later one.

        This is the engine's own verdict, from the same code a render runs, so ``licensed``
        means PDFs come out without the attribution line here. A key the portal considers
        perfectly good still reads ``unknown_key`` in a build that does not trust the key it
        was signed with, which is the answer worth having.

        :param key: The key to check. Defaults to the one set on this engine.
        """
        return self._runner().invoke({
            "method": "check_license",
            "key": key if key is not None else self._license_key,
            "now": int(time.time()),
        })

    def load_font(self, name: str, data: bytes) -> PdfEngine:
        self._fonts[name] = data
        return self

    def load_image(self, name: str, data: bytes) -> PdfEngine:
        self._images[name] = data
        return self

    def load_file(self, name: str, data: bytes) -> PdfEngine:
        """Register the bytes of a file the document carries, for the ``<file>`` of its ``<attachments>`` whose
        ``ref``, or with no ref whose name, is ``name``. The PDF carries them as they are."""
        self._files[name] = data
        return self

    def load_profile(self, name: str, data: bytes) -> PdfEngine:
        """Register the bytes of an ICC color profile, for the ``<profile>`` of the document's ``<assets>`` whose
        ``ref``, or with no ref whose name, is ``name``: the press profile a PDF/X document names in its output."""
        self._profiles[name] = data
        return self

    def load_markdown_styles(self, src: str, text: str) -> PdfEngine:
        """Register the text of a file of Markdown rules, the root of which is a ``<markdown-styles>``, for the
        ``src`` that names it in ``<markdown-styles src="…">``."""
        self._markdown_styles[src] = text
        return self

    def render(
        self,
        input: str | PdfDocument,
        options: RenderOptions | None = None,
    ) -> bytes:
        return self._render(input, options)

    def _render(
        self,
        input: str | PdfDocument,
        options: RenderOptions | None = None,
        *,
        created_on: str | None = None,
        data: dict | None = None,
        invoice: dict | None = None,
    ) -> bytes:
        """A render, and for ``LCrossIndustryInvoice.generate_pdf`` one with an ``invoice``: its XML as base64, and for
        a template the map and the values read from the XML, which make the file a Factur-X invoice."""
        if invoice is not None:
            options = RenderOptions(created_on=created_on, data=data)
        if isinstance(input, PdfDocument):
            method = "render_tree_pdf"
            input_dict = input.to_dict()
            input_str = json.dumps(input_dict, ensure_ascii=False)
        else:
            method = "render_pdf"
            input_str = input
            input_dict = None

        # An XML document is parsed once, for the src of every file it names.
        root = _parse_xml(input_str) if input_dict is None else None

        # Use load_font() fonts as base; auto-load from src= paths if not already provided.
        merged_fonts: dict[str, bytes] = dict(self._fonts)

        if input_dict is not None:
            font_srcs = _tree_asset_srcs(input_dict.get("attrs") or {}, "fonts")
        else:
            font_srcs = _xml_srcs(root, ".//assets/font")
        _load_declared(font_srcs, merged_fonts)

        payload: dict = {
            "method": method,
            "key": self._license_key,
            "input": input_str,
            # The engine is WebAssembly and has no clock of its own: without this it cannot check
            # the key's expiry, and an expired key renders as though it were current.
            "now": int(time.time()),
        }

        if merged_fonts:
            payload["fonts"] = {
                name: base64.b64encode(data).decode() for name, data in merged_fonts.items()
            }

        # Images: load_image() + auto-load from src=
        merged_images: dict[str, bytes] = dict(self._images)

        if input_dict is not None:
            image_srcs = _tree_asset_srcs(input_dict.get("attrs") or {}, "images")
        else:
            image_srcs = _xml_srcs(root, ".//assets/image")
        _load_declared(image_srcs, merged_images)

        if merged_images:
            payload["images"] = {
                name: base64.b64encode(data).decode() for name, data in merged_images.items()
            }

        # The files the document carries: load_file() + the ones read from src=
        merged_files: dict[str, bytes] = dict(self._files)
        if input_dict is not None:
            file_srcs = _tree_file_srcs(input_dict.get("attrs") or {})
        else:
            file_srcs = _xml_srcs(root, ".//attachments/file")
        _load_files(file_srcs, merged_files)
        if merged_files:
            payload["files"] = {name: base64.b64encode(data).decode() for name, data in merged_files.items()}

        # The color profiles the document declares: load_profile() + the ones read from src=
        merged_profiles: dict[str, bytes] = dict(self._profiles)
        if input_dict is not None:
            profile_srcs = _tree_asset_srcs(input_dict.get("attrs") or {}, "profiles")
        else:
            profile_srcs = _xml_srcs(root, ".//assets/profile")
        _load_profiles(profile_srcs, merged_profiles)
        if merged_profiles:
            payload["profiles"] = {name: base64.b64encode(data).decode() for name, data in merged_profiles.items()}

        # The files of Markdown rules a document names with a src: the ones loaded here, and the ones read from
        # the path. A file that cannot be read is left for the engine to report, naming the src.
        merged_styles: dict[str, str] = dict(self._markdown_styles)
        style_srcs = (
            _tree_markdown_styles_srcs(input_dict) if input_dict is not None else _xml_markdown_styles_srcs(root)
        )
        for src in style_srcs:
            if src not in merged_styles:
                with contextlib.suppress(OSError):
                    merged_styles[src] = Path(src).read_text(encoding="utf-8")
        if merged_styles:
            payload["markdown_styles"] = merged_styles

        if options is not None and options.created_on is not None:
            payload["created_on"] = options.created_on

        payload.update(_encryption_payload(options))

        if options is not None and options.data is not None and method == "render_pdf":
            payload["data"] = options.data

        if invoice is not None:
            payload["invoice"] = invoice

        response = self._runner().invoke(payload)

        if "pdf" not in response:
            raise EngineException("Unexpected response from the engine.")

        return base64.b64decode(response["pdf"])

    def stamp(self, pdf: bytes, stamps: Sequence[StampAttr], options: StampOptions | None = None) -> bytes:
        """Draw PNG images over the pages of an existing PDF, and return the PDF with them. Nothing is laid out: each
        image is drawn in its stamp's box, over the pages its ``page`` names, in the order of ``stamps``.

        The output is the input, byte for byte, with an incremental update after it, so an owner password and its
        permissions stay. A signed file is an error unless ``allow_signed`` is set: the bytes its signature covers
        stay, but Acrobat shows the signature as invalid, since the stamp changes a page after signing. A PDF/A file
        stays PDF/A. Without a license key each stamped page gets the attribution line in its top-right corner. A stamp
        covers what is under it and does not remove it: the text under an image can still be selected and found, so a
        stamp is not a redaction.

        :raises EngineException: when the input is not a PDF, needs a password to open, is signed without
            ``allow_signed``, or doesn't have a page a stamp names; when an image is not a PNG or a stamp's options are
            wrong; or when the stamp runs past the timeout or needs more than ``max_memory_mb``, or the engine crashes.
        :raises TypeError: when a stamp's ``image`` is not the PNG's bytes.
        """
        images: dict[str, str] = {}
        names: dict[int, str] = {}
        request_stamps = []
        for i, stamp in enumerate(stamps, start=1):
            if not isinstance(stamp.image, (bytes, bytearray, memoryview)):
                raise TypeError(f"stamp {i}: image must be the PNG's bytes")
            # The same bytes object, given to several stamps, goes to the engine once.
            name = names.get(id(stamp.image))
            if name is None:
                name = names[id(stamp.image)] = f"stamp-{len(names)}"
                images[name] = base64.b64encode(stamp.image).decode()
            fields = {
                "page": stamp.page, "x": stamp.x, "y": stamp.y, "anchor": stamp.anchor, "width": stamp.width,
                "height": stamp.height, "align": stamp.align, "justify": stamp.justify, "scale": stamp.scale,
                "max-grow": stamp.max_grow,
            }
            request_stamps.append({"image": name, **{k: v for k, v in fields.items() if v is not None}})

        options = options or StampOptions()
        response = self._runner().invoke({
            "method": "stamp",
            "key": self._license_key,
            # See render: without the clock the engine cannot check the key's expiry.
            "now": int(time.time()),
            "pdf": base64.b64encode(pdf).decode(),
            "images": images,
            "stamps": request_stamps,
            "options": {"allow-signed": options.allow_signed},
        })
        if "pdf" not in response:
            raise EngineException("Unexpected response from the engine.")
        return base64.b64decode(response["pdf"])

    def merge(self, sources: Sequence[PdfSource], options: MergeOptions | None = None) -> bytes:
        """Merge existing PDFs into one PDF made for printing, and return it. Nothing is laid out: each source page is
        drawn on a page of the size it has as a viewer shows it, in the order of ``sources``, with the annotations that
        print flattened from their stored appearances, so forms, links and bookmarks are gone and what prints is what
        the page looked like. Layers cross over, each on or off by default as it prints in its source. The output is
        made for printing, not for reading on screen, and its version is the highest among the sources'.

        Each source opens without a password. A file that needs one, a file whose owner password restricts printing or
        copying (unless ``allow_restricted``), a signed file (unless ``allow_signed``), a form field that has a value
        and no stored appearance, which would print blank, or a value in a form that asks a viewer to redraw its fields
        (NeedAppearances), which may print out of date, and a file that can't be read are each an error that names the
        file. ``double_sided`` adds a blank side after a document with an odd number of pages. Without a license
        key each merged page gets the attribution line in its top-right corner, with no link.

        The merge blocks until it is done, with the engine's ``timeout`` and ``max_memory_mb``, as a render does.

        :raises EngineException: for any of the errors above, when ``sources`` is empty, or when the merge runs past
            the timeout or needs more than ``max_memory_mb``, or the engine crashes.
        :raises TypeError: when a source is not a ``PdfSource`` with a name and the PDF's bytes.
        """
        request_sources = [_source_json(source, f"source {i}") for i, source in enumerate(sources, start=1)]

        options = options or MergeOptions()
        response = self._runner().invoke({
            "method": "merge",
            "key": self._license_key,
            # See render: without the clock the engine cannot check the key's expiry.
            "now": int(time.time()),
            "sources": request_sources,
            "options": {
                "allow-signed": options.allow_signed,
                "allow-restricted": options.allow_restricted,
                "double-sided": options.double_sided,
            },
        })
        if "pdf" not in response:
            raise EngineException("Unexpected response from the engine.")
        return base64.b64decode(response["pdf"])

    def split(self, source: PdfSource, pieces: Sequence[str], options: SplitOptions | None = None) -> list[bytes]:
        """Split an existing PDF into a PDF for each page scope of ``pieces``, and return them in order. A scope is
        written as a stamp's ``page`` is: ``3``, ``2-4``, ``1,3,5-last``, ``last``, ``odd``, ``even`` or ``each``. A
        piece holds its scope's pages in the file's order, each once, and pieces may share pages.

        Each piece is made as ``merge`` makes its pages: each page drawn as it looked, with the annotations that print
        flattened, so forms, links and bookmarks are gone. A piece holds only what its pages use, so one page of a long
        file comes out small. The file is refused as ``merge`` refuses one, and every error names it, and the piece and
        its scope when it is about one: ``contract.pdf: piece 2 (4-9): the PDF has no page 9: it has 5 pages``. A split
        makes 10,000 pieces at most. Without a license key each page of each piece gets the attribution line.

        The split blocks until it is done, with the engine's ``timeout`` and ``max_memory_mb``, as a render does.

        :raises EngineException: when no piece is given, or more than 10,000; when a scope can't be read or names a page
            the file doesn't have, or none; when the file is not a PDF, can't be read, needs a password to open, or is
            signed or restricted without the option that allows it; when a form field on a piece's page has a value and
            no stored appearance, which would print blank, or a value in a form that asks a viewer to redraw its fields
            (NeedAppearances), which may print out of date; or when the split runs past the timeout or needs more than
            ``max_memory_mb``, or the engine crashes.
        :raises TypeError: when the source is not a ``PdfSource`` with a name and the PDF's bytes, or ``pieces`` is one
            string rather than a list of them.
        """
        if isinstance(pieces, str):
            raise TypeError("pieces must be a list of page scopes, such as ['1', '2-4'], not one string")
        return self._split(source, {"pieces": list(pieces)}, options)

    def split_every(self, source: PdfSource, pages: int, options: SplitOptions | None = None) -> list[bytes]:
        """Split an existing PDF into pieces of ``pages`` pages each, the last one shorter when they don't divide, and
        return them in order: ``split_every(source, 1)`` is a PDF for each page. It makes and refuses pieces as
        ``split`` does.

        :raises EngineException: when ``pages`` is not a whole number, 1 or more, or makes more than 10,000 pieces;
            when the file is refused as ``split`` refuses it; or when the split runs past the timeout or needs more than
            ``max_memory_mb``, or the engine crashes. A refusal's message names the file.
        :raises TypeError: when the source is not a ``PdfSource`` with a name and the PDF's bytes.
        """
        return self._split(source, {"every": pages}, options)

    def _split(self, source: PdfSource, cut: dict, options: SplitOptions | None) -> list[bytes]:
        """The engine's ``split`` of ``source``, cut by ``cut``, its ``pieces`` or its ``every``."""
        request_source = _source_json(source, "the source")
        options = options or SplitOptions()
        response = self._runner().invoke({
            "method": "split",
            "key": self._license_key,
            # See render: without the clock the engine cannot check the key's expiry.
            "now": int(time.time()),
            "source": request_source,
            **cut,
            "options": {"allow-signed": options.allow_signed, "allow-restricted": options.allow_restricted},
        })
        if not isinstance(response.get("pdfs"), list):
            raise EngineException("Unexpected response from the engine.")
        return [base64.b64decode(piece) for piece in response["pdfs"]]

    def _runner(self) -> WasmRunner:
        return WasmRunner(
            wasm_binary=self._options.wasm_binary or self._default_binary(),
            timeout=self._options.timeout,
            max_memory_mb=self._options.max_memory_mb,
        )

    @staticmethod
    def _default_binary() -> str:
        return default_wasm_binary()
