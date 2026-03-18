"""Style and alignment operations."""
from __future__ import annotations

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.text.paragraph import Paragraph

from docctl.docx.resolver import resolve_node
from docctl.docx.walker import walk_blocks

_ALIGNMENT_MAP = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
    "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
}


def set_style(doc: Document, node_id: str, rev: int, style_name: str) -> dict:
    from docctl.errors import DocctlError
    el, block_index = resolve_node(doc, node_id, rev)
    para = Paragraph(el, doc)
    try:
        para.style = doc.styles[style_name]
    except KeyError:
        available = [s.name for s in doc.styles if s.name]
        raise DocctlError("invalid_style", f"Style '{style_name}' not found. Available: {', '.join(available[:10])}")
    nodes = walk_blocks(doc, rev)
    node = next((n for n in nodes if n.block_index == block_index), None)
    return node.to_dict() if node else {}


def set_alignment(doc: Document, node_id: str, rev: int, alignment: str) -> dict:
    from docctl.errors import DocctlError
    el, block_index = resolve_node(doc, node_id, rev)
    para = Paragraph(el, doc)
    align_val = _ALIGNMENT_MAP.get(alignment.lower())
    if align_val is None:
        raise DocctlError("invalid_alignment", f"Invalid alignment '{alignment}'. Must be one of: left, center, right, justify")
    para.paragraph_format.alignment = align_val
    nodes = walk_blocks(doc, rev)
    node = next((n for n in nodes if n.block_index == block_index), None)
    return node.to_dict() if node else {}
