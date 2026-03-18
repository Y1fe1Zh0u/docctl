"""Read-only document queries: outline, inspect, stats, search."""
from __future__ import annotations

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

from docctl.docx.walker import walk_blocks, _para_text, _cell_id
from docctl.docx.resolver import resolve_node, resolve_cell
from docctl.errors import DocctlError, NODE_NOT_FOUND
from docctl.models.node import Node, Run, Cell


def outline(doc: Document, rev: int) -> list[Node]:
    return walk_blocks(doc, rev)


def _alignment_name(para) -> str:
    try:
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        a = para.alignment
        if a is None:
            return "left"
        return {
            WD_ALIGN_PARAGRAPH.LEFT: "left",
            WD_ALIGN_PARAGRAPH.CENTER: "center",
            WD_ALIGN_PARAGRAPH.RIGHT: "right",
            WD_ALIGN_PARAGRAPH.JUSTIFY: "justify",
        }.get(a, "left")
    except Exception:
        return "left"


def _font_color_hex(run) -> str | None:
    try:
        color = run.font.color.rgb
        return str(color)
    except Exception:
        return None


def inspect_node(doc: Document, node_id_or_cell_id: str, rev: int) -> dict:
    nid = node_id_or_cell_id

    # cell inspect
    if nid.startswith("cell_"):
        cell_el, table_node_id = resolve_cell(doc, nid)
        paragraphs_els = cell_el.findall(f".//{qn('w:p')}")
        full_text = "\n".join(_para_text(p) for p in paragraphs_els)
        # parse row/col from cell_id
        parts = nid.split("_")
        rc = parts[2]
        ri = int(rc.split("c")[0][1:])
        ci = int(rc.split("c")[1])
        return Cell(
            cell_id=nid,
            table_node_id=table_node_id,
            row=ri,
            col=ci,
            text=full_text,
        ).to_dict()

    # paragraph inspect — need full run details
    nodes = walk_blocks(doc, rev)
    node = next((n for n in nodes if n.node_id == nid), None)
    if node is None:
        raise DocctlError(NODE_NOT_FOUND, f"Node '{nid}' not found. Run 'outline' to refresh.")

    if node.type == "table":
        return node.to_dict()

    # build runs
    body = doc.element.body
    para_el = list(body)[node.block_index]
    # get python-docx paragraph object
    from docx.text.paragraph import Paragraph
    para = Paragraph(para_el, doc)
    runs = []
    for i, run in enumerate(para.runs):
        fs = run.font.size
        runs.append(Run(
            run_id=f"run_{i:03d}",
            text=run.text,
            bold=run.bold,
            italic=run.italic,
            font_size=fs.pt if fs else None,
            font_color=_font_color_hex(run),
        ))

    node.alignment = _alignment_name(para)
    node.runs = runs
    return node.to_dict()


def stats(doc: Document) -> dict:
    nodes = walk_blocks(doc, 0)
    para_count = sum(1 for n in nodes if n.type == "paragraph")
    table_count = sum(1 for n in nodes if n.type == "table")
    # word/char count from all text
    all_text = " ".join(n.text or "" for n in nodes if n.type == "paragraph")
    # also include table cell text
    for n in nodes:
        if n.type == "table":
            for c in n.cells:
                all_text += " " + c.text_full
    word_count = len(all_text.split())
    char_count = len(all_text.replace(" ", ""))
    return {
        "paragraph_count": para_count,
        "table_count": table_count,
        "word_count": word_count,
        "char_count": char_count,
    }


def search(doc: Document, keyword: str, rev: int) -> list[dict]:
    nodes = walk_blocks(doc, rev)
    matches = []
    kw = keyword.lower()
    for node in nodes:
        if node.type == "paragraph" and node.text and kw in node.text.lower():
            text = node.text
            idx = text.lower().find(kw)
            start = max(0, idx - 20)
            preview = ("..." if start > 0 else "") + text[start:idx + len(keyword) + 20]
            matches.append({
                "node_id": node.node_id,
                "display": node.display,
                "type": "paragraph",
                "text_preview": preview,
            })
        elif node.type == "table":
            for cell in node.cells:
                cell_text = cell.text_full or cell.text_preview
                if kw in cell_text.lower():
                    idx = cell_text.lower().find(kw)
                    start = max(0, idx - 20)
                    preview = ("..." if start > 0 else "") + cell_text[start:idx + len(keyword) + 20]
                    matches.append({
                        "node_id": node.node_id,
                        "cell_id": cell.cell_id,
                        "display": node.display,
                        "type": "table",
                        "text_preview": preview,
                    })
    return matches
