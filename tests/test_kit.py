import pytest

from lpdf import (
    L, NoAttr,
    ColumnAttr, GridAttr, LinkAttr, TextAttr, SpanAttr,
    DividerAttr, SectionAttr, DocumentAttr, DocumentMeta, DocumentTokens, LayoutAttr,
    LayerAttr, RectAttr, CircleAttr, EllipseAttr,
)


# ── Layout container nodes ────────────────────────────────────────────────────

def test_column_empty():
    node = L.column()
    d = node.to_dict()
    assert d == {"type": "column", "attrs": {}, "nodes": []}


def test_column_with_options():
    node = L.column(ColumnAttr(gap="10pt", padding="5pt"))
    d = node.to_dict()
    assert d["attrs"] == {"gap": "10pt", "padding": "5pt"}


def test_snake_to_kebab_conversion():
    node = L.text(TextAttr(font_size="12pt", align="center"), ["hello"])
    d = node.to_dict()
    assert d["attrs"] == {"font-size": "12pt", "align": "center"}


def test_grid_col_width():
    node = L.grid(GridAttr(cols=3, col_width="100pt"))
    d = node.to_dict()
    assert d["attrs"] == {"cols": 3, "col-width": "100pt"}


def test_container_types():
    for method, name in [
        ("column", "column"), ("row", "row"), ("grid", "grid"), ("frame", "frame"),
    ]:
        d = getattr(L, method)().to_dict()
        assert d["type"] == name
    assert L.link(LinkAttr(href="https://lpdf.io")).to_dict()["type"] == "link"


def test_text_with_string_children():
    node = L.text(NoAttr, ["Hello", " world"])
    d = node.to_dict()
    assert d == {"type": "text", "attrs": {}, "nodes": ["Hello", " world"]}


def test_text_with_span_children():
    s = L.span(SpanAttr(bold=True), ["bold text"])
    node = L.text(NoAttr, ["Normal ", s])
    d = node.to_dict()
    assert d["nodes"][0] == "Normal "
    assert d["nodes"][1] == {"type": "span", "attrs": {"bold": True}, "nodes": ["bold text"]}


def test_divider():
    node = L.divider(DividerAttr(color="red", thickness="2pt"))
    d = node.to_dict()
    assert d == {"type": "divider", "attrs": {"color": "red", "thickness": "2pt"}}


# ── L.section / layout / canvas wrappers ────────────────────────────────────

def test_section():
    layout = L.layout(NoAttr, [L.text(NoAttr, ["Hello"])])
    section = L.section(SectionAttr(size="A4", background="#ffffff"), [layout])
    d = section.to_dict()
    assert d["type"] == "section"
    assert d["attrs"] == {"size": "A4", "background": "#ffffff"}
    assert len(d["nodes"]) == 1


def test_layout_wrapper():
    layout = L.layout(NoAttr, [L.text(NoAttr, ["hi"])])
    d = layout.to_dict()
    assert d["type"] == "layout"
    assert d["attrs"] == {}
    assert "nodes" in d


def test_a_layout_needs_no_attributes():
    assert L.layout().to_dict() == {"type": "layout", "attrs": {}, "nodes": []}
    assert L.layout(nodes=[L.text(NoAttr, ["hi"])]).to_dict()["nodes"] == [
        {"type": "text", "attrs": {}, "nodes": ["hi"]},
    ]


def test_layout_margin():
    layout = L.layout(LayoutAttr(margin="20pt 30pt"), [])
    assert layout.to_dict()["attrs"] == {"margin": "20pt 30pt"}


def test_layers_go_directly_in_a_section_before_and_after_its_layout():
    section = L.section(NoAttr, [
        L.layer(LayerAttr(page="first"), [L.rect(RectAttr(width="10pt", height="10pt"))]),
        L.layout(NoAttr, [L.text(NoAttr, ["hi"])]),
        L.layer(LayerAttr(page="last"), [L.rect(RectAttr(width="20pt", height="20pt"))]),
    ])
    d = section.to_dict()
    assert [n["type"] for n in d["nodes"]] == ["layer", "layout", "layer"]
    assert d["nodes"][0]["attrs"] == {"page": "first"}
    assert d["nodes"][2]["attrs"] == {"page": "last"}


def test_there_is_no_canvas():
    assert not hasattr(L, "canvas")


def test_document_includes_version():
    doc = L.document()
    d = doc.to_dict()
    assert d["version"] == 1
    assert d["type"] == "document"


def test_a_document_takes_its_sections_as_nodes():
    section = L.section(NoAttr, [L.layout()])
    by_position = L.document(DocumentAttr(size="A4"), [section]).to_dict()
    by_name = L.document(DocumentAttr(size="A4"), nodes=[section]).to_dict()

    assert by_name == by_position
    assert [n["type"] for n in by_name["nodes"]] == ["section"]


def test_document_with_meta_and_tokens():
    doc = L.document(
        DocumentAttr(
            size="A4",
            meta=DocumentMeta(title="Test", author="Me"),
            tokens=DocumentTokens(colors={"primary": "#000"}),
        ),
    )
    d = doc.to_dict()
    assert d["attrs"]["size"] == "A4"
    assert d["attrs"]["meta"] == {"title": "Test", "author": "Me"}
    assert d["attrs"]["tokens"] == {"colors": {"primary": "#000"}}


def test_a_line_height_row_is_a_token_row_under_its_schema_name():
    row = {"xs": 1, "m": 1.2, "xxl": 2}
    d = L.document(DocumentAttr(tokens=DocumentTokens(line_height=row))).to_dict()
    assert d["attrs"]["tokens"] == {"line-height": row}


def test_aliases_are_a_token_row_of_names_for_slots():
    aliases = {"caption": "xs", "sub-title": "l"}
    d = L.document(DocumentAttr(tokens=DocumentTokens(aliases=aliases))).to_dict()
    assert d["attrs"]["tokens"] == {"aliases": aliases}


def test_a_height_row_is_a_token_row_under_its_schema_name():
    row = {"xs": "10pt", "m": "30pt", "xxl": "60pt"}
    d = L.document(DocumentAttr(tokens=DocumentTokens(height=row))).to_dict()
    assert d["attrs"]["tokens"] == {"height": row}


def test_gradients_are_a_token_row_of_named_gradients():
    gradients = {
        "fade": {"type": "linear", "from": "primary", "to": "#0f3e8a", "angle": 90},
        "sunset": {"type": "radial", "stops": [{"offset": "0%", "color": "#f97316"}, {"offset": "100%", "color": "#8b5cf6"}]},
    }
    d = L.document(DocumentAttr(tokens=DocumentTokens(gradients=gradients))).to_dict()
    assert d["attrs"]["tokens"] == {"gradients": gradients}


def test_rulings_are_a_token_row_of_named_rulings_with_their_lines_by_the_schema_names():
    rulings = {
        "graph": {"origin": "margin", "edges": False, "lines": [{"step": "5mm"}, {"count-x": 12, "step-y": "25mm"}]},
    }
    d = L.document(DocumentAttr(tokens=DocumentTokens(rulings=rulings))).to_dict()
    assert d["attrs"]["tokens"] == {"rulings": rulings}


def test_spots_are_a_token_row_of_named_spot_colors_by_the_schema_names():
    spots = {"brand": {"ink": "PANTONE 1665 C", "value": "cmyk(0, 85, 100, 0)"}, "die": {"ink": "Dieline", "value": "#ff00ff", "overprint": True}}
    d = L.document(DocumentAttr(tokens=DocumentTokens(spots=spots))).to_dict()
    assert d["attrs"]["tokens"] == {"spots": spots}


def test_a_section_names_a_ruling():
    assert L.section(SectionAttr(ruling="graph")).to_dict()["attrs"] == {"ruling": "graph"}


def test_a_text_line_height_is_a_token_or_a_factor_under_its_schema_name():
    assert L.text(TextAttr(line_height="l"), ["A token"]).to_dict()["attrs"] == {"line-height": "l"}
    assert L.text(TextAttr(line_height=1.5), ["A factor"]).to_dict()["attrs"] == {"line-height": 1.5}


def test_a_layer_gives_its_text_a_font_a_size_and_a_color_and_a_box_has_a_color_and_an_opacity():
    layer = L.layer(LayerAttr(font="Courier", font_size="s", color="danger")).to_dict()
    assert layer["attrs"] == {"font": "Courier", "font-size": "s", "color": "danger"}
    column = L.column(ColumnAttr(color="text-muted", opacity=0.5)).to_dict()
    assert column["attrs"] == {"color": "text-muted", "opacity": 0.5}


def test_a_box_and_a_layer_shape_have_a_shadow():
    assert L.column(ColumnAttr(shadow="2pt 3pt #000000 0.2")).to_dict()["attrs"] == {"shadow": "2pt 3pt #000000 0.2"}
    assert L.rect(RectAttr(width="50pt", height="30pt", shadow="2pt 3pt #000000")).to_dict()["attrs"]["shadow"] == "2pt 3pt #000000"
    assert L.circle(CircleAttr(r="5pt", shadow="-2pt -3pt text")).to_dict()["attrs"]["shadow"] == "-2pt -3pt text"
    assert L.ellipse(EllipseAttr(rx="5pt", ry="3pt", shadow="2pt 3pt #000000 0.5")).to_dict()["attrs"]["shadow"] == "2pt 3pt #000000 0.5"


def test_none_options_skipped():
    node = L.text(TextAttr(font="Arial"), ["hi"])
    d = node.to_dict()
    assert d["attrs"] == {"font": "Arial"}
    assert "font-size" not in d["attrs"]


def test_section_uses_section_type_not_page():
    """Regression: serialised type must be 'section', not 'page'."""
    section = L.section()
    assert section.to_dict()["type"] == "section"


def test_nodes_key_not_children():
    """Regression: serialised key must be 'nodes', not 'children'."""
    node = L.column(nodes=[L.text(NoAttr, ["x"])])
    d = node.to_dict()
    assert "nodes" in d
    assert "children" not in d
