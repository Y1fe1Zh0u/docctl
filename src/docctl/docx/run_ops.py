"""Run formatting operations."""
from __future__ import annotations

from docx import Document
from docx.shared import Pt, RGBColor
from docx.text.paragraph import Paragraph

from docctl.docx.resolver import resolve_node
from docctl.docx.walker import walk_blocks


def format_runs(
    doc: Document,
    node_id: str,
    rev: int,
    bold: bool | None = None,
    italic: bool | None = None,
    font_size: float | None = None,
    font_color: str | None = None,
) -> dict:
    el, block_index = resolve_node(doc, node_id, rev)
    para = Paragraph(el, doc)
    for run in para.runs:
        if bold is not None:
            run.bold = bold
        if italic is not None:
            run.italic = italic
        if font_size is not None:
            run.font.size = Pt(font_size)
        if font_color is not None:
            hex_color = font_color.lstrip("#")
            if len(hex_color) != 6:
                from docctl.errors import DocctlError
                raise DocctlError("invalid_color", f"Invalid font_color '{font_color}'. Must be 6-char hex, e.g. FF0000")
            try:
                r_val = int(hex_color[0:2], 16)
                g_val = int(hex_color[2:4], 16)
                b_val = int(hex_color[4:6], 16)
            except ValueError:
                from docctl.errors import DocctlError
                raise DocctlError("invalid_color", f"Invalid font_color '{font_color}'. Must be valid hex, e.g. FF0000")
            run.font.color.rgb = RGBColor(r_val, g_val, b_val)
    nodes = walk_blocks(doc, rev)
    node = next((n for n in nodes if n.block_index == block_index), None)
    return node.to_dict() if node else {}
