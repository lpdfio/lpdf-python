from __future__ import annotations

import json

from .canvas.barcode_at_attr import BarcodeAtAttr
from .canvas.barcode_at_node import BarcodeAtNode
from .canvas.img_at_attr import ImgAtAttr
from .canvas.img_at_node import ImgAtNode
from .canvas.text_at_attr import TextAtAttr
from .canvas.text_at_node import TextAtNode
from .canvas.circle_attr import CircleAttr
from .canvas.circle_node import CircleNode
from .canvas.ellipse_attr import EllipseAttr
from .canvas.ellipse_node import EllipseNode
from .canvas.layer_attr import LayerAttr
from .canvas.layer_node import LayerNode
from .canvas.line_attr import LineAttr
from .canvas.line_node import LineNode
from .canvas.path_attr import PathAttr
from .canvas.path_node import PathNode
from .canvas.rect_attr import RectAttr
from .canvas.rect_node import RectNode
from .engine.engine_exception import EngineException
from .engine.engine_options import EngineOptions
from .engine.wasm_runner import WasmRunner
from .kit.document import PdfDocument
from .kit.document_assets import DocumentAssets
from .kit.document_attr import DocumentAttr
from .kit.document_tokens import DocumentTokens
from .kit.layout_attr import LayoutAttr
from .kit.section_attr import SectionAttr
from .kit.section_layout import SectionLayout
from .kit.section_node import SectionNode
from .layout.barcode_attr import BarcodeAttr
from .layout.barcode_node import BarcodeNode
from .layout.bookmark_attr import BookmarkAttr
from .layout.bookmark_node import BookmarkNode
from .layout.chart_attr import ChartAttr
from .layout.chart_category_node import ChartCategoryNode
from .layout.chart_node import ChartNode
from .layout.chart_series_node import ChartSeriesNode
from .layout.column_attr import ColumnAttr
from .layout.container_node import ContainerNode
from .layout.divider_attr import DividerAttr
from .layout.divider_node import DividerNode
from .layout.field_attr import FieldAttr
from .layout.field_node import FieldNode
from .layout.frame_attr import FrameAttr
from .layout.grid_attr import GridAttr
from .layout.img_attr import ImgAttr
from .layout.img_node import ImgNode
from .layout.shape_attr import ShapeAttr
from .layout.shape_node import ShapeNode
from .layout.li_attr import LiAttr
from .layout.link_attr import LinkAttr
from .layout.list_attr import ListAttr
from .layout.region_attr import RegionAttr
from .layout.region_node import RegionNode
from .layout.row_attr import RowAttr
from .layout.code_attr import CodeAttr
from .layout.code_node import CodeNode
from .layout.code_span_attr import CodeSpanAttr
from .layout.code_span_node import CodeSpanNode
from .layout.span_attr import SpanAttr
from .layout.span_node import SpanNode
from .layout.fn_node import FnNode
from .layout.table_attr import TableAttr
from .layout.td_attr import TdAttr
from .layout.text_attr import TextAttr
from .layout.text_node import TextNode
from .layout.thead_attr import TheadAttr
from .layout.tr_attr import TrAttr
from .markdown.markdown_attr import MarkdownAttr
from .markdown.markdown_node import MarkdownNode
from .pdf_engine import PdfEngine, default_wasm_binary
from .shared.attrs_helper import options_to_attrs

NoAttr = None


class L:
    """Flat entry point for building and rendering lpdf documents."""

    # ── Engine ─────────────────────────────────────────────────────────────────

    @staticmethod
    def engine(options: EngineOptions | None = None) -> PdfEngine:
        """Create a new PdfEngine instance."""
        return PdfEngine(options)

    # ── XML conversion ─────────────────────────────────────────────────────────

    @staticmethod
    def to_xml(document: PdfDocument) -> str:
        """Convert a document tree to an lpdf XML string without rendering it."""
        runner = WasmRunner(wasm_binary=default_wasm_binary())
        response = runner.invoke({
            "method": "kit_to_xml",
            "key": "",
            "input": json.dumps(document.to_dict(), ensure_ascii=False),
        })
        if "xml" not in response:
            raise EngineException("Unexpected response from WASI kit_to_xml call.")
        return response["xml"]

    # ── Document / section ─────────────────────────────────────────────────────

    @staticmethod
    def document(
        attrs: DocumentAttr | None = None,
        nodes: list[SectionNode] | None = None,
    ) -> PdfDocument:
        """Build the root document node."""
        doc_attrs: dict = options_to_attrs(attrs, skip=("assets", "tokens", "meta", "output", "attachments"))
        if attrs is not None and attrs.assets is not None:
            doc_attrs["assets"] = attrs.assets.to_dict()
        if attrs is not None and attrs.tokens is not None:
            doc_attrs["tokens"] = attrs.tokens.to_dict()
        if attrs is not None and attrs.meta is not None:
            doc_attrs["meta"] = attrs.meta.to_dict()
        if attrs is not None and attrs.output is not None:
            doc_attrs["output"] = attrs.output.to_dict()
        if attrs is not None and attrs.attachments is not None:
            doc_attrs["attachments"] = [options_to_attrs(file) for file in attrs.attachments]
        return PdfDocument(doc_attrs, nodes or [])

    @staticmethod
    def section(
        attrs: SectionAttr | None = None,
        nodes: list | None = None,
    ) -> SectionNode:
        """Build a section (page) node. Its nodes are a bookmark, then layers, then at most one layout, then
        layers: the layers before the layout paint under it, and the layers after it paint over it."""
        return SectionNode(options_to_attrs(attrs), nodes or [])

    @staticmethod
    def layout(attrs: LayoutAttr | None = None, nodes: list | None = None) -> SectionLayout:
        """Wrap layout nodes into a layout block, which keeps them inside its margin."""
        return SectionLayout(options_to_attrs(attrs), nodes or [])

    @staticmethod
    def markdown(attrs: MarkdownAttr | None = None, nodes: list | None = None) -> MarkdownNode:
        """Build a markdown block, which takes the place of a layout in a section and holds only Markdown: the
        ``LMarkdown.styles`` that say how each part looks, which are optional, and one ``LMarkdown.content`` with the
        text. What Markdown can't say, such as the page, a header, a footer or a cover, stays in the section
        around it: layers paint a header and a footer in the margin it leaves."""
        return MarkdownNode(options_to_attrs(attrs), nodes or [])

    @staticmethod
    def assets(attrs: DocumentAssets) -> DocumentAssets:
        """Create a DocumentAssets instance (convenience factory)."""
        return attrs

    @staticmethod
    def tokens(attrs: DocumentTokens) -> DocumentTokens:
        """Create a DocumentTokens instance (convenience factory)."""
        return attrs

    # ── Layout containers ──────────────────────────────────────────────────────

    @staticmethod
    def column(attrs: ColumnAttr | None = None, nodes: list | None = None) -> ContainerNode:
        return ContainerNode("column", options_to_attrs(attrs), nodes or [])

    @staticmethod
    def row(attrs: RowAttr | None = None, nodes: list | None = None) -> ContainerNode:
        return ContainerNode("row", options_to_attrs(attrs), nodes or [])

    @staticmethod
    def grid(attrs: GridAttr | None = None, nodes: list | None = None) -> ContainerNode:
        return ContainerNode("grid", options_to_attrs(attrs), nodes or [])

    @staticmethod
    def list(attrs: ListAttr | None = None, nodes: list | None = None) -> ContainerNode:
        """Build a list node: a list of items, which are li nodes. A bullet list marks each item with a shape;
        with type "number" the engine numbers them, in the format given, and the numbers follow the items that
        data-source makes."""
        return ContainerNode("list", options_to_attrs(attrs), nodes or [])

    @staticmethod
    def li(attrs: LiAttr | None = None, nodes: list | None = None) -> ContainerNode:
        """Build an li, an item of a list. Its words go in a text; a list inside it is a list under the item."""
        return ContainerNode("li", options_to_attrs(attrs), nodes or [])

    @staticmethod
    def frame(attrs: FrameAttr | None = None, nodes: list | None = None) -> ContainerNode:
        return ContainerNode("frame", options_to_attrs(attrs), nodes or [])

    @staticmethod
    def link(attrs: LinkAttr, nodes: list | None = None) -> ContainerNode:
        return ContainerNode("link", options_to_attrs(attrs), nodes or [])

    # ── Table ──────────────────────────────────────────────────────────────────

    @staticmethod
    def table(attrs: TableAttr, nodes: list | None = None) -> ContainerNode:
        return ContainerNode("table", options_to_attrs(attrs), nodes or [])

    @staticmethod
    def thead(attrs: TheadAttr | None = None, nodes: list | None = None) -> ContainerNode:
        return ContainerNode("thead", options_to_attrs(attrs), nodes or [])

    @staticmethod
    def tr(attrs: TrAttr | None = None, nodes: list | None = None) -> ContainerNode:
        return ContainerNode("tr", options_to_attrs(attrs), nodes or [])

    @staticmethod
    def td(attrs: TdAttr | None = None, nodes: list | None = None) -> ContainerNode:
        return ContainerNode("td", options_to_attrs(attrs), nodes or [])

    # ── Layout leaves ──────────────────────────────────────────────────────────

    @staticmethod
    def text(attrs: TextAttr | None = None, nodes: list | None = None) -> TextNode:
        """Build a text paragraph node. Children must be strings, SpanNode, CodeSpanNode or FnNode instances."""
        return TextNode(options_to_attrs(attrs), nodes or [])

    @staticmethod
    def code(attrs: CodeAttr | None = None, nodes: list | None = None) -> CodeNode:
        """Build a code node: code in a box that fills the width and grows with its lines. The strings are kept
        as they are written: every space, and a new line wherever there is a "\\n". A line longer than the box
        wraps. Children must be strings or SpanNode instances, which color parts of the code."""
        return CodeNode(options_to_attrs(attrs), nodes or [])

    @staticmethod
    def span(attrs: SpanAttr | None = None, nodes: list[str] | None = None) -> SpanNode:
        """Build a span inline node. Children must be plain strings."""
        return SpanNode(options_to_attrs(attrs), nodes or [])

    @staticmethod
    def code_span(attrs: CodeSpanAttr | None = None, nodes: list[str] | None = None) -> CodeSpanNode:
        """Build a code-span inline node: a run of code in a text, in the code font on a tint. Children must be
        plain strings."""
        return CodeSpanNode(options_to_attrs(attrs), nodes or [])

    @staticmethod
    def fn(attrs: None = None, nodes: list | None = None) -> FnNode:
        """Build a footnote, for the nodes of a text. The engine numbers it and puts a small raised number at its
        place in the text; its words go at the bottom of the page where that number lands. It has no attributes:
        pass NoAttr. Its words are strings and SpanNode instances."""
        return FnNode({}, nodes or [])

    @staticmethod
    def divider(attrs: DividerAttr | None = None) -> DividerNode:
        return DividerNode(options_to_attrs(attrs))

    @staticmethod
    def img(attrs: ImgAttr) -> ImgNode:
        return ImgNode(options_to_attrs(attrs))

    @staticmethod
    def shape(attrs: ShapeAttr) -> ShapeNode:
        """Build a shape node: a rect, circle or ellipse that takes its box in the layout, as an image does."""
        return ShapeNode(options_to_attrs(attrs))

    @staticmethod
    def barcode(attrs: BarcodeAttr) -> BarcodeNode:
        return BarcodeNode(options_to_attrs(attrs))

    @staticmethod
    def chart(attrs: ChartAttr, nodes: list[ChartSeriesNode | ChartCategoryNode] | None = None) -> ChartNode:
        """Build a chart drawn from numbers, written like a table: ``LChart.series`` are its columns, each
        ``LChart.category`` a row and each ``LChart.value`` a cell, a value for each series in the series' order. A
        chart with one series needs no series."""
        return ChartNode(options_to_attrs(attrs), list(nodes or []))

    @staticmethod
    def region(attrs: RegionAttr, nodes: list | None = None) -> RegionNode:
        """Build a pinned region node. attrs.pin is required."""
        return RegionNode(options_to_attrs(attrs), nodes or [])

    @staticmethod
    def field(attrs: FieldAttr) -> FieldNode:
        """Build a form field node. attrs.type and attrs.name are required."""
        return FieldNode(options_to_attrs(attrs))

    @staticmethod
    def bookmark(attrs: BookmarkAttr) -> BookmarkNode:
        """Build a bookmark: an entry of the PDF's outline and a target for href="#id" links. It marks the
        node that follows it; in a section's nodes, it marks the section's first page."""
        return BookmarkNode(options_to_attrs(attrs))

    # ── Layers ─────────────────────────────────────────────────────────────────

    @staticmethod
    def layer(attrs: LayerAttr | None = None, nodes: list | None = None) -> LayerNode:
        return LayerNode(options_to_attrs(attrs), nodes or [])

    @staticmethod
    def rect(attrs: RectAttr) -> RectNode:
        return RectNode(options_to_attrs(attrs))

    @staticmethod
    def line(attrs: LineAttr) -> LineNode:
        return LineNode(options_to_attrs(attrs))

    @staticmethod
    def ellipse(attrs: EllipseAttr) -> EllipseNode:
        return EllipseNode(options_to_attrs(attrs))

    @staticmethod
    def circle(attrs: CircleAttr) -> CircleNode:
        return CircleNode(options_to_attrs(attrs))

    @staticmethod
    def path(attrs: PathAttr) -> PathNode:
        return PathNode(options_to_attrs(attrs))

    @staticmethod
    def text_at(attrs: TextAtAttr, nodes: list | None = None) -> TextAtNode:
        """Build a `text-at`, the text of the layout put at a fixed place. Children must be strings, SpanNode or CodeSpanNode instances."""
        return TextAtNode(options_to_attrs(attrs), nodes or [])

    @staticmethod
    def img_at(attrs: ImgAtAttr) -> ImgAtNode:
        """Build an `img-at`, an image at a fixed place. It needs `width` or `height`."""
        return ImgAtNode(options_to_attrs(attrs))

    @staticmethod
    def barcode_at(attrs: BarcodeAtAttr) -> BarcodeAtNode:
        """Build a `barcode-at`, a barcode at a fixed place."""
        return BarcodeAtNode(options_to_attrs(attrs))
